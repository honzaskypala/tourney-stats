#!/usr/bin/env python3
"""Upload a generated dashboard to the web hosting over FTP – only the files that changed.

The hosting runs no scripts, so the dashboard folder is copied as it is. What was uploaded last time is
remembered in data/published/<slug>.json (SHA-256 of every file, the host and the remote directory – a change of
either uploads everything): unchanged files are skipped, new and changed ones uploaded (index.html last), files that
no longer exist deleted. Uses lftp; the connection is encrypted with explicit TLS when the server offers it
(certificates from SSL_CERT_FILE when set).

The files shared by all dashboards (SHARED) go beside the dashboard's "remote" directory, into its parent: the
libraries to common/, favicon.ico, robots.txt and sitemap.xml (links.web_root_files) to the parent itself (the root
of the domain). The uploaded index.html points to
them by relative paths (../common/echarts.min.js). They are remembered in data/published/_shared.json and uploaded
only when they changed – once for all dashboards. The local folder stays a complete offline dashboard.

The landing page (landing.py) is published as the slug "landing" into the web root itself – the "remote" of "home" in
dashboards.json.

The hosting login is in secrets/hosting.json (never printed):
    {"host": "ftp.example.com", "port": 21, "user": "name", "password": "secret",
     "tls_fingerprint": "AB:CD:…"}
"tls_fingerprint" (SHA-1, optional) accepts the server's self-signed certificate – only that one.

Example:
    python3 publish.py warhammer-underworlds            # dashboards/<slug> → its "remote" from dashboards.json
    python3 publish.py warhammer-underworlds --all      # upload everything again
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

import landing
import links

HERE = os.path.dirname(os.path.abspath(__file__))
HOSTING = os.path.join(HERE, "secrets", "hosting.json")
STATE_DIR = os.path.join(HERE, "data", "published")
# file of the dashboard folder → its path relative to the parent of the dashboard's remote directory
# (robots.txt and sitemap.xml are not in the local folder: they come in `overrides`, see links.web_root_files)
SHARED = {"echarts.min.js": "common/echarts.min.js", "world.js": "common/world.js", "favicon.ico": "favicon.ico",
          "robots.txt": "robots.txt", "sitemap.xml": "sitemap.xml"}
SHARED_STATE = "_shared"


class PublishError(Exception):
    pass


def _hashes(folder):
    out = {}
    for root, _, files in os.walk(folder):
        for name in files:
            path = os.path.join(root, name)
            with open(path, "rb") as fh:
                out[os.path.relpath(path, folder).replace(os.sep, "/")] = hashlib.sha256(fh.read()).hexdigest()
    return out


def _q(s):
    """Quote for an lftp command."""
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def web_index(page, up="../"):
    """index.html `page` with the links to the SHARED files changed to their place on the hosting
    (src="echarts.min.js?v=…" → src="../common/echarts.min.js?v=…"; `up` is "" for the page in the web root)."""
    for f, target in SHARED.items():
        page = re.sub(r'((?:src|href)=")%s(\?v=\w+)?"' % re.escape(f),
                      lambda m, t=target: m.group(1) + up + t + (m.group(2) or "") + '"', page)
    return page


def _read_state(name):
    try:
        with open(os.path.join(STATE_DIR, name + ".json"), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def _old(state, host, remote, upload_all):
    """Files remembered by `state` – none when everything is to be uploaded (another host or directory)."""
    if upload_all or state.get("host") != host or state.get("remote") != remote:
        return {}
    return state.get("files", {})


def split_remote(remote):
    """'/www/underworlds' → ('/www', 'underworlds'): the directory of the shared files and the dashboard's own."""
    remote = remote.rstrip("/")
    parent, _, name = remote.rpartition("/")
    if not name:
        raise PublishError(f"remote {remote!r} must be a directory below the root (e.g. /www/underworlds)")
    return parent or "/", name


def publish(slug, folder, remote, upload_all=False, overrides=None, root=False):
    """Upload the changed files of `folder` to the directory `remote` on the hosting (SHARED files beside it, see
    above). `overrides` {file: bytes} are uploaded instead of the same files of the folder (the web version of
    dashboards.js, see links.py). With `root` the directory `remote` is the web root itself (the landing page): the
    folder's files go into it, the SHARED ones to their usual places."""
    host = _read_host()
    if root:
        parent, name = remote.rstrip("/") or "/", ""
        remote, prefix = parent, ""
    else:
        parent, name = split_remote(remote)
        remote, prefix = parent.rstrip("/") + "/" + name, name + "/"
    overrides = _web_overrides(folder, overrides, "" if root else "../")
    hashes = _hashes(folder)
    for f, data in overrides.items():
        hashes[f] = hashlib.sha256(data).hexdigest()
    new = {f: h for f, h in hashes.items() if f not in SHARED}
    new_shared = {SHARED[f]: h for f, h in hashes.items() if f in SHARED}
    old = _old(_read_state(slug), host["host"], remote, upload_all)
    old_shared = _old(_read_state(SHARED_STATE), host["host"], parent, upload_all)
    # remote paths relative to `parent` → the local file: the dashboard's own files in its directory, the shared beside
    src = {prefix + f: f for f in new}
    src.update({t: f for f, t in SHARED.items() if t in new_shared})
    changed = sorted(t for t, h in new_shared.items() if old_shared.get(t) != h) + sorted(
        (prefix + f for f, h in new.items() if old.get(f) != h), key=lambda t: (t == prefix + "index.html", t))
    removed = [prefix + f for f in sorted(set(old) - set(new))]
    if not changed and not removed:
        print(f"[publish] {slug}: nothing changed")
        return
    _print_plan(slug, host, remote, folder, changed, removed, src, overrides)
    _upload(host, remote, parent, folder, name, changed, removed, src, overrides)
    _save_state(host, ((SHARED_STATE, parent, dict(old_shared, **new_shared)), (slug, remote, new)))
    print(f"[publish] {slug}: done")


def _read_host():
    try:
        with open(HOSTING, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as e:
        raise PublishError(f"cannot read {os.path.relpath(HOSTING, HERE)}: {e}")


def _web_overrides(folder, overrides, up="../"):
    """`overrides` with the folder's index.html (unless overridden) rewritten for the hosting (web_index)."""
    overrides = dict(overrides or {})
    if "index.html" not in overrides and os.path.isfile(os.path.join(folder, "index.html")):
        with open(os.path.join(folder, "index.html"), "rb") as fh:
            overrides["index.html"] = fh.read()
    if "index.html" in overrides:
        overrides["index.html"] = web_index(overrides["index.html"].decode("utf-8"), up).encode("utf-8")
    return overrides


def _print_plan(slug, host, remote, folder, changed, removed, src, overrides):
    size = sum(len(overrides[src[t]]) if src[t] in overrides else os.path.getsize(os.path.join(folder, src[t]))
               for t in changed)
    print(f"[publish] {slug} → {host['host']}:{remote}: uploading {len(changed)}, deleting {len(removed)} "
          f"({size / 1e6:.1f} MB)")
    for t in changed:
        print(f"  + {t}")
    for t in removed:
        print(f"  - {t}")


def _upload(host, remote, parent, folder, name, changed, removed, src, overrides):
    """Put the `changed` files and delete the `removed` ones with lftp (overridden files from temporary copies)."""
    tmp = tempfile.mkdtemp()
    try:
        sources = {}
        for t in changed:
            if src[t] in overrides:
                sources[t] = os.path.join(tmp, str(len(sources)))
                with open(sources[t], "wb") as fh:
                    fh.write(overrides[src[t]])
        lines = _lftp_head(host, remote, parent, folder, name, changed)
        lines += [f"put {_q(sources.get(t, src[t]))} -o {_q(t)}" for t in changed]
        lines.append("set cmd:fail-exit no")
        lines += [f"rm -f {_q(t)}" for t in removed] + ["pwd"]   # exit code of the last command: success
        _run_lftp(lines, host)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _lftp_head(host, remote, parent, folder, name, changed):
    """The lftp commands before the uploads: settings, login, the directories."""
    lines = ["set cmd:fail-exit yes", "set net:max-retries 3", "set net:timeout 60",
             # explicit FTP over TLS when the server offers it
             "set ftp:ssl-allow yes", "set ftp:ssl-force no", "set ftp:ssl-protect-data yes"]
    if os.environ.get("SSL_CERT_FILE"):
        lines.append(f"set ssl:ca-file {_q(os.environ['SSL_CERT_FILE'])}")
    if host.get("tls_fingerprint"):
        lines.append(f"set ssl:verify-certificate/{host['tls_fingerprint']} no")
    lines.append(f"open -u {_q(host['user'] + ',' + host['password'])} -p {int(host.get('port', 21))} ftp://{host['host']}")
    # mkdir fails when the directory exists (even with -f) and rm when the file is already gone: not fatal
    lines += ["set cmd:fail-exit no", f"mkdir -p -f {_q(remote)}", "set cmd:fail-exit yes",
              f"cd {_q(parent)}", f"lcd {_q(folder)}", "set cmd:fail-exit no"]
    lines += [f"mkdir -p -f {_q(d)}" for d in sorted({os.path.dirname(t) for t in changed} - {"", name})]
    lines.append("set cmd:fail-exit yes")
    return lines


def _run_lftp(lines, host):
    # the script holds the password: a private temporary file, not the command line (visible in `ps`)
    fd, script = tempfile.mkstemp(suffix=".lftp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        r = subprocess.run(["lftp", "-f", script], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           universal_newlines=True)
    finally:
        os.remove(script)
    if r.returncode:
        # lftp does not echo the password, but be safe
        msg = r.stdout.replace(host.get("password") or "\0", "***").strip()
        raise PublishError(f"lftp failed ({r.returncode}): {msg[-1500:]}")


def _save_state(host, states):
    """What is now on the hosting: (state name, remote directory, {file: hash}) – the shared state keeps what other
    dashboards uploaded and this one has not."""
    os.makedirs(STATE_DIR, exist_ok=True)
    for state_name, where, files in states:
        with open(os.path.join(STATE_DIR, state_name + ".json"), "w", encoding="utf-8") as fh:
            json.dump({"host": host["host"], "remote": where, "files": files}, fh, indent=1, sort_keys=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug", help="dashboard from dashboards.json")
    ap.add_argument("--all", action="store_true", help="upload every file, not only the changed ones")
    args = ap.parse_args()
    config = links.load_config()
    home = args.slug == links.LANDING and config.get("home")
    d = home or next((d for d in config["dashboards"] if d["slug"] == args.slug), None)
    if not d:
        sys.exit(f"Unknown dashboard {args.slug} (see dashboards.json)")
    folder = os.path.join(HERE, "dashboards", args.slug)
    if not os.path.isfile(os.path.join(folder, "index.html")):
        sys.exit(f"{folder} has no dashboard – run daily.py --only {args.slug} --no-upload first")
    try:
        publish(args.slug, folder, d["remote"], args.all,
                landing.web_overrides(folder, config) if home else links.web_overrides(args.slug, folder, config), bool(home))
    except PublishError as e:
        sys.exit(f"ERROR: {e}")


if __name__ == "__main__":
    main()
