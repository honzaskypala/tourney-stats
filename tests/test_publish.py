"""Upload to the web hosting (publish.py): shared files beside the dashboard's directory, links in index.html."""
import json
import os
import tempfile

import publish

PAGE = ('<link rel="stylesheet" href="style.css?v=1"><link rel="icon" href="favicon.ico?v=2">'
        '<script src="echarts.min.js?v=3"></script><script src="world.js?v=4"></script>'
        '<script src="data.js?v=5"></script>')


def test_web_index_points_to_shared_files():
    page = publish.web_index(PAGE)
    assert 'href="../favicon.ico?v=2"' in page and 'src="../common/echarts.min.js?v=3"' in page
    assert 'src="../common/world.js?v=4"' in page
    assert 'href="style.css?v=1"' in page and 'src="data.js?v=5"' in page
    assert publish.web_index('<script src="world.js"></script>') == '<script src="../common/world.js"></script>'


def test_split_remote():
    assert publish.split_remote("/www/underworlds") == ("/www", "underworlds")
    assert publish.split_remote("/www/underworlds/") == ("/www", "underworlds")
    assert publish.split_remote("/40k") == ("/", "40k")
    try:
        publish.split_remote("/")
        assert False
    except publish.PublishError:
        pass


class _Run:
    """Stands in for subprocess.run: remembers the lftp scripts."""
    def __init__(self):
        self.scripts = []

    def __call__(self, cmd, **_):
        with open(cmd[-1], encoding="utf-8") as fh:
            self.scripts.append(fh.read())

        class R:
            returncode = 0
            stdout = ""
        return R()


def _dashboard(root, slug):
    folder = os.path.join(root, slug)
    os.makedirs(folder)
    for f, text in (("index.html", PAGE), ("data.js", slug), ("echarts.min.js", "lib"), ("world.js", "geo"),
                    ("favicon.ico", "ico")):
        with open(os.path.join(folder, f), "w", encoding="utf-8") as fh:
            fh.write(text)
    return folder


def _puts(script):
    return [line.split(" -o ")[1].strip('"') for line in script.split("\n") if line.startswith("put ")]


def test_publish_uploads_shared_files_once_and_again_on_new_host():
    saved = publish.HOSTING, publish.STATE_DIR, publish.subprocess.run
    with tempfile.TemporaryDirectory() as root:
        try:
            publish.HOSTING = os.path.join(root, "hosting.json")
            publish.STATE_DIR = os.path.join(root, "published")
            publish.subprocess.run = run = _Run()
            with open(publish.HOSTING, "w") as fh:
                json.dump({"host": "ftp.one", "user": "u", "password": "p"}, fh)
            a, b = _dashboard(root, "a"), _dashboard(root, "b")
            publish.publish("a", a, "/www/a")
            script = run.scripts[-1]
            assert 'cd "/www"' in script
            assert _puts(script) == ["common/echarts.min.js", "common/world.js", "favicon.ico", "a/data.js",
                                     "a/index.html"]
            # the other dashboard: only its own files, the shared ones are already there
            publish.publish("b", b, "/www/b")
            assert _puts(run.scripts[-1]) == ["b/data.js", "b/index.html"]
            publish.publish("a", a, "/www/a")
            assert len(run.scripts) == 2                      # nothing changed: no upload
            # another host: everything again
            with open(publish.HOSTING, "w") as fh:
                json.dump({"host": "ftp.two", "user": "u", "password": "p"}, fh)
            publish.publish("a", a, "/www/a")
            assert len(_puts(run.scripts[-1])) == 5
        finally:
            publish.HOSTING, publish.STATE_DIR, publish.subprocess.run = saved


def test_publish_puts_robots_and_sitemap_into_the_root_only_when_changed():
    saved = publish.HOSTING, publish.STATE_DIR, publish.subprocess.run
    with tempfile.TemporaryDirectory() as root:
        try:
            publish.HOSTING = os.path.join(root, "hosting.json")
            publish.STATE_DIR = os.path.join(root, "published")
            publish.subprocess.run = run = _Run()
            with open(publish.HOSTING, "w") as fh:
                json.dump({"host": "ftp.one", "user": "u", "password": "p"}, fh)
            a, b = _dashboard(root, "a"), _dashboard(root, "b")
            files = {"robots.txt": b"robots", "sitemap.xml": b"<urlset/>"}
            publish.publish("a", a, "/www/a", overrides=files)
            assert {"robots.txt", "sitemap.xml"} <= set(_puts(run.scripts[-1]))   # beside favicon.ico, not in a/
            publish.publish("b", b, "/www/b", overrides=files)
            assert _puts(run.scripts[-1]) == ["b/data.js", "b/index.html"]      # the same: not again
            publish.publish("a", a, "/www/a", overrides=dict(files, **{"sitemap.xml": b"<urlset>new</urlset>"}))
            assert _puts(run.scripts[-1]) == ["sitemap.xml"]
            assert not os.path.exists(os.path.join(a, "robots.txt"))           # the local folder stays as it was
        finally:
            publish.HOSTING, publish.STATE_DIR, publish.subprocess.run = saved
