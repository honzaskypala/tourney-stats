"""Links between the dashboards ("other dashboards" drop-down beside the game's name).

Every dashboard folder holds `about.json` (name, start, end of the dashboard) and `dashboards.js` (the list of the
OTHER dashboards for the drop-down). Locally the list is made by scanning dashboards/*/about.json (relative links,
they work from file://), on the web hosting it is made from dashboards.json (the public URLs, see publish.py) – the
same folder is thus uploaded with different links than it has locally. A game that has more than one dashboard
(counting the current one) gets the period in its label.

dashboards.js also carries the optional extra footer line (window.TOURNEY_FOOTER, {lang: text}) from dashboards.json:
the dashboard's own "footer", else the global one, else none. The optional "description" ({lang: text}, chosen the same
way) goes into index.html as <meta name="description">: "content" in English (else the first language given), every
language also as data-<lang>, which i18n.js puts into "content" for the dashboard's language. "[game]" in it is the
game's name, "[sources]" the dashboard's sources ("A, B, or C" / "A, B nebo C", like the footer in app.js).
index.html also gets the game's name in <title> (for crawlers and link previews that do not run JavaScript; app.js
sets the title in the page's language), Open Graph tags (og:title, og:description = the English description) and –
for a dashboard with a "url" in dashboards.json – <link rel="canonical"> and og:url.
"""
import hashlib
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DASHBOARDS = os.path.join(HERE, "dashboards")
FILE = "dashboards.js"
ABOUT = "about.json"
LANDING = "landing"   # folder of the landing page (landing.py), without about.json: not a game's dashboard
CONFIG = os.path.join(HERE, "dashboards.json")


def load_config(path=CONFIG, required=True):
    """dashboards.json as {"footer": {lang: text} or None, "description": {lang: text} or None,
    "dashboards": [entry, ...]}. The older form – a bare list of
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
    config = {"footer": data.get("footer"), "description": data.get("description"), "banner": data.get("banner"),
            "analytics": data.get("analytics"), "owner": data.get("owner"),
            "sitemap_extra": data.get("sitemap_extra") or [], "dashboards": data.get("dashboards", [])}
    if data.get("home"):   # the landing page in the web root
        config["home"] = data["home"]
    return config


def _own_or_global(config, slug, key):
    entry = next((d for d in config["dashboards"] if d.get("slug") == slug), {})
    return entry[key] if key in entry else config.get(key)


def footer_for(config, slug):
    """The extra footer line of dashboard `slug` ({lang: text}): its own "footer", else the global one, else None.
    "[owner]" in it is the dashboard's "owner" (else the global one), "[marks]" its "marks" (the trademarked names of
    the game; else "[game]", the game's name, which the dashboard fills in) – the owner of the game's trademarks
    differs between publishers, so one template serves all dashboards."""
    footer = _own_or_global(config, slug, "footer")
    if not footer:
        return footer
    owner = _own_or_global(config, slug, "owner")
    marks = _own_or_global(config, slug, "marks")
    text = " ".join(footer.values())
    if "[owner]" in text and not owner:
        print("WARNING: footer of %s uses [owner] but dashboards.json has no \"owner\" for it" % slug, file=sys.stderr)
    if "[marks]" in text and not marks:
        print("WARNING: footer of %s uses [marks] but its entry has no \"marks\" – using [game]" % slug, file=sys.stderr)
    return {lang: line.replace("[owner]", owner or "").replace("[marks]", marks or "[game]")
            for lang, line in footer.items()}


def analytics_for(config, slug):
    """The Google Analytics 4 measurement ID ("G-…") of dashboard `slug`: its own "analytics", else the global one,
    else None (null in an entry: none for that dashboard)."""
    return _own_or_global(config, slug, "analytics")


def set_analytics(page, measurement_id):
    """index.html `page` with the Google Analytics 4 tag (gtag.js) before </head> – only in the uploaded copy: the
    local dashboard sends nothing."""
    if not measurement_id:
        return page
    if not re.match(r"G-[A-Z0-9]+$", measurement_id):   # a typo in dashboards.json must not stop the upload
        print("WARNING: analytics %r is not a GA4 measurement ID (G-…) – no tag" % measurement_id, file=sys.stderr)
        return page
    tag = ('<script async src="https://www.googletagmanager.com/gtag/js?id=%s"></script>\n'
           "<script>window.dataLayer = window.dataLayer || []; function gtag() { dataLayer.push(arguments); }\n"
           "gtag('js', new Date()); gtag('config', '%s');</script>\n" % (measurement_id, measurement_id))
    return page.replace("</head>", tag + "</head>", 1)


def banner_for(config, slug):
    """The promo strip of dashboard `slug` ({"text": {lang: text}, "url", "until"}): its own "banner", else the global
    one, else None."""
    return _own_or_global(config, slug, "banner")


def description_for(config, slug):
    """The meta description of dashboard `slug`: its own "description", else the global one, else None."""
    return _own_or_global(config, slug, "description")


def url_for(config, slug):
    """The public URL ("url") of dashboard `slug` in dashboards.json, None when it has none."""
    return next((d.get("url") for d in config["dashboards"] if d.get("slug") == slug), None)


def or_list(items, lang):
    """"A, B, or C" (English) / "A, B nebo C" (Czech) – what Intl.ListFormat(lang, disjunction) gives in app.js."""
    items = list(items)
    if len(items) < 2:
        return "".join(items)
    if lang == "cs":
        return "%s nebo %s" % (", ".join(items[:-1]), items[-1])
    return "%s or %s" % (items[0], items[1]) if len(items) == 2 else "%s, or %s" % (", ".join(items[:-1]), items[-1])


def fill(text, lang, game, srcs):
    """`text` with "[game]" and "[sources]" replaced."""
    return text.replace("[game]", game).replace("[sources]", or_list(srcs, lang))


HEAD = re.compile(r'<meta name="description"[^>]*>\n?|<meta property="og:[^>]*>\n?|<link rel="canonical"[^>]*>\n?')
TITLE = "%s – tournament stats"   # i18n.js "pageTitle" in English


def set_description(page, desc, about, url=None, title=None):
    """index.html `page` with the meta description `desc` ({lang: text} or None – then without one) of the dashboard
    described by `about` (its about.json: "name", "sources"), the game's name in <title>, the Open Graph tags and –
    with the dashboard's public `url` – the canonical link."""
    page = HEAD.sub("", page)
    name = about.get("name")
    content = None
    if desc:
        texts = [(lang, fill(text, lang, name or "", about.get("sources") or [])) for lang, text in sorted(desc.items())]
        content = dict(texts).get("en", texts[0][1])
        attrs = "".join(' data-%s="%s"' % (lang, html.escape(text)) for lang, text in texts)
        tag = '<meta name="description" content="%s"%s>\n' % (html.escape(content), attrs)
        page = re.sub(r'(<meta name="viewport"[^>]*>\n)', lambda m: m.group(1) + tag, page, count=1)
    tags = []
    if name:
        title = html.escape(title or TITLE % name)
        page = re.sub(r"<title>[^<]*</title>", lambda m: "<title>%s</title>" % title, page, count=1)
        tags += ['<meta property="og:type" content="website">', '<meta property="og:title" content="%s">' % title]
        if content:
            tags.append('<meta property="og:description" content="%s">' % html.escape(content))
        if url:
            tags.append('<meta property="og:url" content="%s">' % html.escape(url))
    if url:
        tags.append('<link rel="canonical" href="%s">' % html.escape(url))
    if tags:
        page = re.sub(r"(</title>\n)", lambda m: m.group(1) + "".join(t + "\n" for t in tags), page, count=1)
    return page


def label_all(entries):
    """Add "label" to every entry: the game's name, with the period when the game has several dashboards."""
    count = {}
    for e in entries:
        count[e["name"]] = count.get(e["name"], 0) + 1
    for e in entries:
        period = "%s – %s" % (e["start"], e["end"] or "")
        e["label"] = e["name"] if count[e["name"]] == 1 else ("%s %s" % (e["name"], period)).rstrip()
    return entries


def content(entries, own=None, footer=None, banner=None, home=None, keys=False):
    """Text of dashboards.js: every entry except `own` (its "key"), sorted by name and start, the `footer` and the
    `banner`. With `home` (the landing page's address) it comes first; `keys` adds every entry's "key" (the landing
    page links the games' names)."""
    label_all(entries)
    rest = sorted((e for e in entries if e["key"] != own), key=lambda e: (e["name"].lower(), e["start"], e["key"]))
    items = [dict({"label": e["label"], "href": e["href"]}, **({"key": e["key"]} if keys else {})) for e in rest]
    if home:   # the dashboard translates the label ("home": true)
        items.insert(0, {"label": "Warhammer Statistics", "href": home, "home": True})
    text = "window.TOURNEY_LINKS = " + json.dumps(items, ensure_ascii=False) + ";\n"
    if footer:
        text += "window.TOURNEY_FOOTER = " + json.dumps(footer, ensure_ascii=False) + ";\n"
    if banner:
        text += "window.TOURNEY_BANNER = " + json.dumps(banner, ensure_ascii=False) + ";\n"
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


def read_about(folder):
    try:
        with open(os.path.join(folder, ABOUT), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def write(folder, text, desc=None, url=None):
    """Write dashboards.js into `folder` and bring the version, the meta description `desc` and the canonical `url` in
    its index.html (when there is one) up to date."""
    js = text.encode("utf-8")
    with open(os.path.join(folder, FILE), "wb") as fh:
        fh.write(js)
    index = os.path.join(folder, "index.html")
    if os.path.isfile(index):
        with open(index, encoding="utf-8") as fh:
            page = fh.read()
        with open(index, "w", encoding="utf-8") as fh:
            fh.write(set_description(set_version(page, js), desc, read_about(folder), url))


def write_about(folder, name, start, end, sources=()):
    with open(os.path.join(folder, ABOUT), "w", encoding="utf-8") as fh:
        json.dump({"name": name, "start": start, "end": end, "sources": list(sources)}, fh, ensure_ascii=False)


def local_config(root):
    """dashboards.json beside the dashboards folder `root`, an empty config when there is none."""
    return load_config(os.path.join(os.path.dirname(os.path.abspath(root)), "dashboards.json"), required=False)


def write_local(out, root=DASHBOARDS):
    """dashboards.js into `out` and – when `out` is in `root` – refresh the lists of the other dashboards there. The
    footer and the description come from dashboards.json beside `root` (when there is one), a folder's name being the dashboard's slug."""
    config = local_config(root)
    key = os.path.basename(os.path.abspath(out))
    if os.path.dirname(os.path.abspath(out)) != os.path.abspath(root):
        write(out, content([], footer=footer_for(config, key), banner=banner_for(config, key)),
              description_for(config, key), url_for(config, key))
        return
    refresh(root, key)


def refresh(root=DASHBOARDS, current=None):
    """dashboards.js of every dashboard in `root` (see scan), with the landing page first when it is there."""
    config = local_config(root)
    entries = scan(root, current)
    home = "../%s/index.html" % LANDING if os.path.isfile(os.path.join(root, LANDING, "index.html")) else None
    for e in entries:
        write(os.path.join(root, e["key"]),
              content(entries, e["key"], footer_for(config, e["key"]), banner_for(config, e["key"]), home),
              description_for(config, e["key"]), url_for(config, e["key"]))


def write_description(out, root=DASHBOARDS):
    """Put the meta description and the URL from dashboards.json beside `root` (see write_local) into the index.html in
    `out`."""
    config = local_config(root)
    slug = os.path.basename(os.path.abspath(out))
    index = os.path.join(out, "index.html")
    with open(index, encoding="utf-8") as fh:
        page = fh.read()
    with open(index, "w", encoding="utf-8") as fh:
        fh.write(set_description(page, description_for(config, slug), read_about(out), url_for(config, slug)))


def web_overrides(slug, folder, config, root=DASHBOARDS):
    """{file: bytes} that replace the local files of dashboard `slug` (in `folder`) when it is uploaded to the web
    hosting: dashboards.js with the public URLs of the other dashboards of dashboards.json (`config`, see load_config)
    and the dashboard's footer, the index.html that points to it (its ?v=) with the dashboard's description and its
    Google Analytics tag (set_analytics), and robots.txt + sitemap.xml for the web root (web_root_files). Empty when the folder has no index.html."""
    index = os.path.join(folder, "index.html")
    if not os.path.isfile(index):
        return {}
    js = content(web_entries(config["dashboards"], root), slug, footer_for(config, slug),
                 banner_for(config, slug), (config.get("home") or {}).get("url")).encode("utf-8")
    with open(index, encoding="utf-8") as fh:
        page = set_description(set_version(fh.read(), js), description_for(config, slug), read_about(folder),
                               url_for(config, slug))
    page = set_analytics(page, analytics_for(config, slug))
    out = {FILE: js, "index.html": page.encode("utf-8")}
    out.update(web_root_files(slug, config, root))
    return out


def _parent(remote):
    """'/www/underworlds' → '/www': the hosting directory the dashboard's own directory is in."""
    return remote.rstrip("/").rpartition("/")[0] or "/"


def _landing_day(root):
    """The day the local landing page was last computed (meta "generated" of its data.js); None without it."""
    try:
        with open(os.path.join(root, LANDING, "data.js"), encoding="utf-8") as fh:
            m = re.search(r'"generated": ?"(\d{4}-\d\d-\d\d)', fh.read())
    except OSError:
        return None
    return m and m.group(1)


def web_root_files(slug, config, root=DASHBOARDS):
    """{file: bytes} for the web root – the directory the dashboard `slug` is in on the hosting (its "remote"'s parent,
    where publish.py puts favicon.ico): robots.txt (every crawler allowed, the sitemap) and sitemap.xml with the "url"
    of every dashboard of dashboards.json in that directory, <lastmod> = the "end" of its local about.json (the day it
    was generated; left out without a local copy), then the pages of "sitemap_extra" on the same site that are not listed
yet (no <lastmod>; pages outside Tourney-stats that must stay in the sitemap). Empty when the dashboard has no "url"."""
    home = config.get("home") or {}
    if slug == LANDING:   # its "remote" is the web root itself
        entry, parent = home, (home.get("remote") or "").rstrip("/") or "/"
    else:
        entry = next((d for d in config["dashboards"] if d.get("slug") == slug), {})
        parent = _parent(entry.get("remote") or "")
    if not entry.get("url") or not entry.get("remote"):
        return {}
    site = re.match(r"[a-z]+://[^/]+", entry["url"]).group(0)
    urls = []
    if home.get("url") and (home.get("remote") or "").rstrip("/") == parent.rstrip("/"):
        day = _landing_day(root)
        lastmod = "<lastmod>%s</lastmod>" % day if day else ""
        urls.append("  <url><loc>%s</loc>%s</url>\n" % (html.escape(home["url"]), lastmod))
    for d in config["dashboards"]:
        if d.get("url") and d.get("remote") and _parent(d["remote"]) == parent:
            end = read_about(os.path.join(root, d["slug"])).get("end") or ""
            lastmod = "<lastmod>%s</lastmod>" % end if re.match(r"\d{4}-\d\d-\d\d$", end) else ""
            urls.append("  <url><loc>%s</loc>%s</url>\n" % (html.escape(d["url"]), lastmod))
    listed = {d.get("url") for d in config["dashboards"]} | {home.get("url")}
    for url in config.get("sitemap_extra") or []:
        if url not in listed and url.startswith(site + "/"):
            listed.add(url)
            urls.append("  <url><loc>%s</loc></url>\n" % html.escape(url))
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
               + "".join(urls) + "</urlset>\n")
    robots = "User-agent: *\nAllow: /\n\nSitemap: %s/sitemap.xml\n" % site
    return {"robots.txt": robots.encode("utf-8"), "sitemap.xml": sitemap.encode("utf-8")}
