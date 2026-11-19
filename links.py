"""Links between the dashboards ("other dashboards" drop-down beside the game's name).

Every dashboard folder holds `about.json` (name, start, end of the dashboard) and `dashboards.js` (the list of the
OTHER dashboards for the drop-down). Locally the list is made by scanning dashboards/*/about.json (relative links,
they work from file://), on the web hosting it is made from dashboards.json (the public URLs, see publish.py) – the
same folder is thus uploaded with different links than it has locally. A game that has more than one dashboard
(counting the current one) gets the period in its label.

dashboards.js also carries the optional extra footer line (window.TOURNEY_FOOTER, {lang: text}) from dashboards.json:
the dashboard's own "footer", else the global one, else none.
"""
import hashlib
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DASHBOARDS = os.path.join(HERE, "dashboards")
FILE = "dashboards.js"
ABOUT = "about.json"
CONFIG = os.path.join(HERE, "dashboards.json")


def load_config(path=CONFIG, required=True):
    """dashboards.json as {"footer": {lang: text} or None, "dashboards": [entry, ...]}. The older form – a bare list of
    the entries – is read too. A missing file is an error when `required`, otherwise an empty config."""
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except OSError:
        if required:
            raise
        data = []
    if isinstance(data, list):
        data = {"dashboards": data}
    return {"footer": data.get("footer"), "dashboards": data.get("dashboards", [])}


def footer_for(config, slug):
    """The extra footer line of dashboard `slug`: its own "footer", else the global one, else None."""
    entry = next((d for d in config["dashboards"] if d.get("slug") == slug), {})
    return entry["footer"] if "footer" in entry else config.get("footer")


def label_all(entries):
    """Add "label" to every entry: the game's name, with the period when the game has several dashboards."""
    count = {}
    for e in entries:
        count[e["name"]] = count.get(e["name"], 0) + 1
    for e in entries:
        period = "%s – %s" % (e["start"], e["end"] or "")
        e["label"] = e["name"] if count[e["name"]] == 1 else ("%s %s" % (e["name"], period)).rstrip()
    return entries


def content(entries, own=None, footer=None):
    """Text of dashboards.js: every entry except `own` (its "key"), sorted by name and start, and the `footer`."""
    label_all(entries)
    rest = sorted((e for e in entries if e["key"] != own), key=lambda e: (e["name"].lower(), e["start"], e["key"]))
    items = [{"label": e["label"], "href": e["href"]} for e in rest]
    text = "window.TOURNEY_LINKS = " + json.dumps(items, ensure_ascii=False) + ";\n"
    if footer:
        text += "window.TOURNEY_FOOTER = " + json.dumps(footer, ensure_ascii=False) + ";\n"
    return text


def scan(root=DASHBOARDS, current=None):
    """Entries of the dashboards in `root` (those with about.json and index.html; older ones are skipped). The folder
    `current` (the one being generated) counts without index.html too: daily.py empties it before generate.py writes
    its index.html."""
    entries = []
    for key in sorted(os.listdir(root)) if os.path.isdir(root) else []:
        try:
            with open(os.path.join(root, key, ABOUT), encoding="utf-8") as fh:
                about = json.load(fh)
        except (OSError, ValueError):
            continue
        if key == current or os.path.isfile(os.path.join(root, key, "index.html")):
            entries.append({"key": key, "name": about["name"], "start": about["start"], "end": about["end"],
                            "href": "../%s/index.html" % key})
    return entries


def web_entries(dashboards, root=DASHBOARDS):
    """Entries of the public dashboards (the "dashboards" of dashboards.json). The name: "name" of the entry, else the one in its
    about.json, else its "game"; only the start is known, the period is shown only when a game has several."""
    entries = []
    for d in dashboards:
        name = d.get("name")
        if not name:
            try:
                with open(os.path.join(root, d["slug"], ABOUT), encoding="utf-8") as fh:
                    name = json.load(fh)["name"]
            except (OSError, ValueError, KeyError):
                name = d["game"]
        entries.append({"key": d["slug"], "name": name, "start": d["start"], "end": None, "href": d["url"]})
    return entries


def set_version(page, js):
    """index.html `page` with ?v=<hash of dashboards.js `js`> on the script (cache busting, see generate.write_index)."""
    return re.sub(r'src="dashboards\.js(\?v=\w+)?"', 'src="dashboards.js?v=%s"' % hashlib.sha1(js).hexdigest()[:10], page)


def write(folder, text):
    """Write dashboards.js into `folder` and bring the version in its index.html (when there is one) up to date."""
    js = text.encode("utf-8")
    with open(os.path.join(folder, FILE), "wb") as fh:
        fh.write(js)
    index = os.path.join(folder, "index.html")
    if os.path.isfile(index):
        with open(index, encoding="utf-8") as fh:
            page = fh.read()
        with open(index, "w", encoding="utf-8") as fh:
            fh.write(set_version(page, js))


def write_about(folder, name, start, end):
    with open(os.path.join(folder, ABOUT), "w", encoding="utf-8") as fh:
        json.dump({"name": name, "start": start, "end": end}, fh, ensure_ascii=False)


def write_local(out, root=DASHBOARDS):
    """dashboards.js into `out` and – when `out` is in `root` – refresh the lists of the other dashboards there. The
    footer comes from dashboards.json beside `root` (when there is one), a folder's name being the dashboard's slug."""
    config = load_config(os.path.join(os.path.dirname(os.path.abspath(root)), "dashboards.json"), required=False)
    key = os.path.basename(os.path.abspath(out))
    if os.path.dirname(os.path.abspath(out)) != os.path.abspath(root):
        write(out, content([], footer=footer_for(config, key)))
        return
    entries = scan(root, key)
    for e in entries:
        write(os.path.join(root, e["key"]), content(entries, e["key"], footer_for(config, e["key"])))


def web_overrides(slug, folder, config, root=DASHBOARDS):
    """{file: bytes} that replace the local files of dashboard `slug` (in `folder`) when it is uploaded to the web
    hosting: dashboards.js with the public URLs of the other dashboards of dashboards.json (`config`, see load_config)
    and the dashboard's footer, and the index.html that points to it (its ?v=). Empty when the folder has no
    index.html."""
    index = os.path.join(folder, "index.html")
    if not os.path.isfile(index):
        return {}
    js = content(web_entries(config["dashboards"], root), slug, footer_for(config, slug)).encode("utf-8")
    with open(index, encoding="utf-8") as fh:
        page = set_version(fh.read(), js)
    return {FILE: js, "index.html": page.encode("utf-8")}
