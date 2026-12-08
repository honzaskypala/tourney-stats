#!/usr/bin/env python3
"""The landing page "Warhammer Statistics": a comparison of the games of the generated dashboards.

    python3 landing.py [--out dashboards/landing]

Reads data.js of the dashboards listed in dashboards.json (without the file: of every folder in dashboards/), so
the data rules are the ones of the dashboards. Only whole calendar months are counted: the data ends with the last
day of the previous month."""
import argparse
import collections
import datetime as dt
import hashlib
import json
import os
import re
import shutil

import generate
import links

TITLE = "Warhammer Statistics"
OUT = os.path.join(links.DASHBOARDS, links.LANDING)
FILES = ("landing.js", "i18n.js", "style.css", "echarts.min.js", "world.js", "favicon.ico")


def data_end(today):
    """Last day of the month before `today`."""
    return today.replace(day=1) - dt.timedelta(days=1)


def read_data(path):
    """window.TOURNEY_DATA of a dashboard's data.js."""
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    return json.loads(text[text.index("{"):text.rindex("}") + 1])


def dashboard_slugs(config, root):
    """The dashboards to compare: those of dashboards.json, else every dashboard folder."""
    return [d["slug"] for d in config["dashboards"]] or [e["key"] for e in links.scan(root)]


def collect(dashboards, end):
    """The page's data from `dashboards` – (slug, name, TOURNEY_DATA) – up to the day `end` (ISO date).
    Every count is [events, players, events with a known number of players]; "src" has the events of each source
    (in the order of "sources") per month."""
    games, countries, continents, sources, first = [], {}, {}, {}, end
    for slug, name, data in dashboards:
        events = data["events"]
        months = collections.defaultdict(lambda: [0, 0, 0])
        geo = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0, 0]))   # month -> country
        by_source = collections.defaultdict(collections.Counter)   # month -> source name
        for date, country, players, src in zip(events["date"], events["country"], events["players"], events["src"]):
            if date > end:
                continue
            first = min(first, date)
            by_source[date[:7]][data["sources"][src]] += 1
            for count in (months[date[:7]], geo[date[:7]][country]):
                count[0] += 1
                if players:
                    count[1] += players
                    count[2] += 1
        games.append({"key": slug, "name": name, "months": dict(months), "geo": geo, "src": by_source})
        countries.update(data["countries"])
        continents.update(data["continents"])
        for long, short in zip(data["sources"], data.get("sourcesShort") or data["sources"]):
            sources[long] = short
    names = sorted(sources)
    for game in games:
        game["src"] = {month: [counts[n] for n in names] for month, counts in game["src"].items()}
    return {"meta": {"start": first, "end": end}, "sources": names, "sourcesShort": [sources[n] for n in names],
            "countries": countries, "continents": continents, "games": games}


def footer(config, slugs):
    """The footer line of dashboards.json for the landing page: "[marks]" are the marks of all the compared games."""
    marks = []
    for d in config["dashboards"]:
        if d.get("slug") in slugs:
            # "Warhammer 40,000" has a comma of its own, so the list is split only at a comma followed by a space
            for mark in (d.get("marks") or "").split(", "):
                if mark and mark not in marks:
                    marks.append(mark)
    entry = {"slug": links.LANDING, "marks": ", ".join(marks)}
    return links.footer_for(dict(config, dashboards=[entry]), links.LANDING)


def write_index(out, data):
    """index.html with the dates and sources, the English texts and ?v=<content hash> (see generate.write_index)."""
    def versioned(m):
        with open(os.path.join(out, m.group(2)), "rb") as fh:
            return '%s="%s?v=%s"' % (m.group(1), m.group(2), hashlib.sha1(fh.read()).hexdigest()[:10])
    with open(os.path.join(generate.TEMPLATE, "landing.html"), encoding="utf-8") as fh:
        page = re.sub(r'\b(src|href)="([\w.-]+\.(?:js|css|ico))"', versioned, fh.read())
    page = page.replace('<div class="subtitle" id="subtitle"></div>',
                        '<div class="subtitle" id="subtitle" title="%s">%s – %s<span class="sep"> · </span>'
                        '<span class="srcs">%s</span></div>'
                        % (" + ".join(data["sources"]), data["meta"]["start"], data["meta"]["end"],
                           "+".join(data["sourcesShort"])), 1)
    page = generate.fill_texts(page, generate.english_texts(), "Faction")
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(page)


def build(out=OUT, root=links.DASHBOARDS, today=None):
    config = links.local_config(root)
    dashboards = []
    for slug in dashboard_slugs(config, root):
        folder = os.path.join(root, slug)
        path = os.path.join(folder, "data.js")
        if not os.path.isfile(path):
            print("WARNING: %s has no data.js – left out" % slug)
            continue
        entry = next((d for d in config["dashboards"] if d.get("slug") == slug), {})
        data = read_data(path)
        name = entry.get("name") or links.read_about(folder).get("name") or data["meta"]["game"]
        dashboards.append((slug, name, data))
    if not dashboards:
        raise SystemExit("no generated dashboard in %s – run generate.py first" % root)

    data = collect(dashboards, data_end(today or dt.date.today()).isoformat())
    data["meta"]["generated"] = generate.generated_at()
    os.makedirs(out, exist_ok=True)
    for f in FILES:
        shutil.copy(os.path.join(generate.TEMPLATE, f), out)
    with open(os.path.join(out, "data.js"), "w", encoding="utf-8") as fh:
        fh.write("window.LANDING_DATA = ")
        json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write(";\n")
    slugs = [slug for slug, _, _ in dashboards]
    entries = [e for e in links.scan(root) if e["key"] in slugs]
    with open(os.path.join(out, links.FILE), "w", encoding="utf-8") as fh:
        fh.write(links.content(entries, footer=footer(config, slugs), keys=True))
    write_index(out, data)
    if os.path.dirname(os.path.abspath(out)) == os.path.abspath(root):
        links.refresh(root)      # the dashboards' drop-down gets the landing page
    print("Landing page: %s  |  %d games  |  %s – %s"
          % (os.path.join(out, "index.html"), len(slugs), data["meta"]["start"], data["meta"]["end"]))


def web_overrides(folder, config, root=links.DASHBOARDS):
    """{file: bytes} that replace the local files of the landing page (in `folder`) on the web hosting: dashboards.js
    with the public URLs, the index.html with the description ("home" in dashboards.json) and the Google Analytics
    tag, and robots.txt + sitemap.xml."""
    home = config["home"]
    with open(os.path.join(folder, "data.js"), encoding="utf-8") as fh:
        data = json.loads(fh.read().partition("=")[2].strip().rstrip(";"))
    js = links.content(links.web_entries(config["dashboards"], root), footer=footer(config, [g["key"] for g in data["games"]]),
                       keys=True).encode("utf-8")
    with open(os.path.join(folder, "index.html"), encoding="utf-8") as fh:
        page = links.set_description(links.set_version(fh.read(), js), home.get("description"),
                                     {"name": TITLE, "sources": data["sources"]}, home.get("url"), TITLE)
    page = links.set_analytics(page, config.get("analytics"))
    out = {links.FILE: js, "index.html": page.encode("utf-8")}
    out.update(links.web_root_files(links.LANDING, config, root))
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", default=OUT, help="output folder (default: dashboards/landing)")
    build(parser.parse_args().out)


if __name__ == "__main__":
    main()
