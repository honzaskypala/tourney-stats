"""Warhammer Underworlds: the newest change of the game, which decides the rolling periods offered.

Games Workshop updates Underworlds less often than 40K or AoS, so the "last 1 / 3 / 6 months" periods are offered
only when something new came out shortly before the newest event (agreed with the user; `template/app.js`,
`meta.newsDate`): last month when news is less than 3 months old, last 3 months under 6, last 6 months under 12.

News is
  1. a new version of the Core Rules, Rules Update or Organised Play: Format Rules (`last_updated` on
     https://www.warhammer-community.com/en-gb/downloads/warhammer-underworlds/);
  2. warband rules published there (`created_at` of the "warband-rules" downloads);
  3. a warband or Nemesis deck first played in the data after its first NEW_DATA_BEFORE_DAYS days and played at least
     NEW_MIN_ENTRIES times (new boxes are not on the downloads page).
"""
import datetime as dt
import json
import os
import re

import common

DOWNLOADS_API = "https://www.warhammer-community.com/api/search/downloads/"
CACHE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "wu_news.json")
# the documents whose new version is news, by their letters
DOCUMENTS = {"corerules", "rulesupdate", "organisedplayformatrules"}
# a warband / deck first played later is new when it is played at least this often (fewer: a typo or a test)
NEW_MIN_ENTRIES = 10
# … and when the data has this many days before it (otherwise everything is "new" at the start of the data)
NEW_DATA_BEFORE_DAYS = 90


def _letters(s):
    return re.sub(r"[^a-z]", "", (s or "").lower())


def _date(s):
    """'20/11/2026' → '2026-11-20'."""
    d, m, y = s.split("/")
    return f"{y}-{m}-{d}"


def load(client=None):
    """{"documents": [{title, updated}], "warbands": [{title, created}], "checked": date} from the downloads
    page, otherwise from the cache (None without a cache)."""
    try:
        hits = (client or common.Client()).request(DOWNLOADS_API, body={
            "index": "downloads_v2", "searchTerm": "", "gameSystem": "warhammer-underworlds", "language": "english"})["hits"]
        documents = sorted(({"title": h["title"], "updated": _date(h["id"]["last_updated"])}
                            for h in hits if _letters(h.get("title")) in DOCUMENTS), key=lambda d: d["title"])
        if not documents:
            raise RuntimeError("no Core Rules / Rules Update / Format Rules on the downloads page")
        warbands = sorted(({"title": h["title"], "created": _date(h["id"]["created_at"])}
                           for h in hits if "warband-rules" in (h.get("download_categories") or [])),
                          key=lambda w: w["title"])
        info = {"documents": documents, "warbands": warbands, "checked": dt.date.today().isoformat()}
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with open(CACHE, "w", encoding="utf-8") as fh:
            json.dump(info, fh, ensure_ascii=False, indent=1)
        return info
    except Exception as e:  # noqa: BLE001 – the dashboard is still useful without it
        if os.path.exists(CACHE):
            with open(CACHE, encoding="utf-8") as fh:
                info = json.load(fh)
            print(f"  ! Underworlds downloads unavailable ({e}); using the ones from {info['checked']}")
            return info
        print(f"  ! Underworlds downloads unavailable ({e}); all rolling periods offered")
        return None


def news(info, first_seen, entries, data_start, data_end):
    """[(date, what)] of every piece of news up to `data_end` (the end of the dashboard's period), oldest first. `first_seen` / `entries`: per warband
    and deck name, the date of its first event in the data and how many results it has."""
    out = [(d["updated"], d["title"]) for d in (info or {}).get("documents", [])]
    out += [(w["created"], "warband rules: " + w["title"]) for w in (info or {}).get("warbands", [])]
    new_after = (common.parse_date(data_start) + dt.timedelta(days=NEW_DATA_BEFORE_DAYS)).isoformat()
    out += [(d, "first played: " + n) for n, d in first_seen.items()
            if d > new_after and entries.get(n, 0) >= NEW_MIN_ENTRIES]
    return sorted(x for x in out if x[0] <= data_end)
