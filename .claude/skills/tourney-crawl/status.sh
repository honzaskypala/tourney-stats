#!/bin/sh
# Status of a crawl started by /tourney-crawl: sh .claude/skills/tourney-crawl/status.sh <local|nas> [log file relative to the repo]
# Without a log file the newest crawl log is used. Not in git (names the user's machine).
TARGET=${1:-local}
LOG=${2:-}

BODY='
date "+now: %Y-%m-%d %H:%M"
if pgrep -f "[c]rawl.py --game" >/dev/null 2>&1; then
    echo "crawl: RUNNING"
else
    echo "crawl: finished"
fi
if pgrep -f "[d]aily.py" >/dev/null 2>&1; then echo "daily: RUNNING"; else echo "daily: not running"; fi
L="$LOG"
[ -n "$L" ] || L="logs/$(ls -t logs | grep "^crawl-" | head -1)"
echo "--- $L"; head -1 "$L" | cut -c1-160
grep -E "found|downloading|Done|ERROR|WARNING|Traceback|^[[:space:]]*!" "$L" | tail -10
echo "last: $(tail -1 "$L")"
'

case "$TARGET" in
    local|lokál|lokal)
        cd "$(dirname "$0")/../../.." || exit 1
        LOG="$LOG" sh -c "$BODY" ;;
    nas)
        ssh -o BatchMode=yes -o ConnectTimeout=15 -o LogLevel=ERROR nas.local "cd ~/tourney-stats && LOG='$LOG' sh -c '$(printf %s "$BODY" | sed "s/'/'\\\\''/g")'" ;;
    *)
        echo "usage: $0 <local|nas> [log]" >&2; exit 2 ;;
esac
