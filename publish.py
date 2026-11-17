#!/usr/bin/env python3
"""Upload a generated dashboard to the web hosting over FTP – only the files that changed.

The hosting runs no scripts, so the dashboard folder is copied as it is. What was uploaded last time is
remembered in data/published/<slug>.json (SHA-256 of every file): unchanged files are skipped, new and
changed ones uploaded (index.html last), files that no longer exist deleted. Uses lftp; the connection
is encrypted with explicit TLS when the server offers it (certificates from SSL_CERT_FILE when set).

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
import shutil
import subprocess
import sys
import tempfile

import links

HERE = os.path.dirname(os.path.abspath(__file__))
HOSTING = os.path.join(HERE, "secrets", "hosting.json")
STATE_DIR = os.path.join(HERE, "data", "published")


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


def publish(slug, folder, remote, upload_all=False, overrides=None):
    """Upload the changed files of `folder` to the directory `remote` on the hosting. `overrides` {file: bytes}
    are uploaded instead of the same files of the folder (the web version of dashboards.js, see links.py)."""
    overrides = overrides or {}
    try:
        with open(HOSTING, encoding="utf-8") as fh:
            host = json.load(fh)
    except (OSError, ValueError) as e:
        raise PublishError(f"cannot read {os.path.relpath(HOSTING, HERE)}: {e}")
    state_file = os.path.join(STATE_DIR, slug + ".json")
    try:
        with open(state_file, encoding="utf-8") as fh:
            state = json.load(fh)
    except (OSError, ValueError):
        state = {}
    old = {} if upload_all or state.get("remote") != remote else state.get("files", {})
    new = _hashes(folder)
    for f, data in overrides.items():
        new[f] = hashlib.sha256(data).hexdigest()
    changed = sorted((f for f, h in new.items() if old.get(f) != h), key=lambda f: (f == "index.html", f))
    removed = sorted(set(old) - set(new))
    if not changed and not removed:
        print(f"[publish] {slug}: nothing changed")
        return
    print(f"[publish] {slug} → {host['host']}:{remote}: uploading {len(changed)}, deleting {len(removed)} "
          f"({sum(os.path.getsize(os.path.join(folder, f)) for f in changed) / 1e6:.1f} MB)")
    for f in changed:
        print(f"  + {f}")
    for f in removed:
        print(f"  - {f}")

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
              f"cd {_q(remote)}", f"lcd {_q(folder)}", "set cmd:fail-exit no"]
    lines += [f"mkdir -p -f {_q(d)}" for d in sorted({os.path.dirname(f) for f in changed} - {""})]
    lines.append("set cmd:fail-exit yes")
    # an overridden file is put from a temporary copy
    tmp = tempfile.mkdtemp()
    sources = {}
    for f in changed:
        if f in overrides:
            sources[f] = os.path.join(tmp, str(len(sources)))
            with open(sources[f], "wb") as fh:
                fh.write(overrides[f])
    lines += [f"put {_q(sources.get(f, f))} -o {_q(f)}" for f in changed]
    lines.append("set cmd:fail-exit no")
    lines += [f"rm -f {_q(f)}" for f in removed] + ["pwd"]   # exit code of the last command: success
    # the script holds the password: a private temporary file, not the command line (visible in `ps`)
    fd, script = tempfile.mkstemp(suffix=".lftp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
        r = subprocess.run(["lftp", "-f", script], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           universal_newlines=True)
    finally:
        os.remove(script)
        shutil.rmtree(tmp, ignore_errors=True)
    if r.returncode:
        # lftp does not echo the password, but be safe
        msg = r.stdout.replace(host.get("password") or "\0", "***").strip()
        raise PublishError(f"lftp failed ({r.returncode}): {msg[-1500:]}")
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(state_file, "w", encoding="utf-8") as fh:
        json.dump({"remote": remote, "files": new}, fh, indent=1, sort_keys=True)
    print(f"[publish] {slug}: done")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug", help="dashboard from dashboards.json")
    ap.add_argument("--all", action="store_true", help="upload every file, not only the changed ones")
    args = ap.parse_args()
    with open(os.path.join(HERE, "dashboards.json"), encoding="utf-8") as fh:
        d = next((d for d in json.load(fh) if d["slug"] == args.slug), None)
    if not d:
        sys.exit(f"Unknown dashboard {args.slug} (see dashboards.json)")
    folder = os.path.join(HERE, "dashboards", args.slug)
    if not os.path.isfile(os.path.join(folder, "index.html")):
        sys.exit(f"{folder} has no dashboard – run daily.py --only {args.slug} --no-upload first")
    try:
        with open(os.path.join(HERE, "dashboards.json"), encoding="utf-8") as fh:
            config = json.load(fh)
        publish(args.slug, folder, d["remote"], args.all, links.web_overrides(args.slug, folder, config))
    except PublishError as e:
        sys.exit(f"ERROR: {e}")


if __name__ == "__main__":
    main()
