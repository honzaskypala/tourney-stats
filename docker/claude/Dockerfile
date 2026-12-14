# Runtime for the weekly log check (monitor/weekly.py): Python 3.11 and Claude Code, nothing else.
# Like docker/Dockerfile, the image holds no code, data or secrets: the repository is mounted (read-only except
# logs/), the two tokens the check needs are mounted as single files. See docs/production.md, "Weekly log check".
#
#   docker build -t tourney-stats-claude \
#       --build-arg USER_ID=$(id -u) --build-arg GROUP_ID=$(id -g) --build-arg TZ=Europe/Prague docker/claude/
#
# Claude Code comes from Anthropic's signed apt repository (stable channel) and does not update itself: rebuild the
# image with --no-cache to update it (e.g. when a new model needs a newer version), or pin one with
# --build-arg CLAUDE_CODE_VERSION=<apt version>.
FROM python:3.11-slim-bookworm

ARG CLAUDE_CODE_VERSION=
# The fingerprint of the Claude Code release signing key, as published in the Claude Code setup docs
ARG CLAUDE_RELEASE_FINGERPRINT=31DDDE24DDFAB679F42D7BD2BAA929FF1A7ECACE

RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl gnupg tzdata \
 && install -d -m 0755 /etc/apt/keyrings \
 && curl -fsSL https://downloads.claude.ai/keys/claude-code.asc -o /etc/apt/keyrings/claude-code.asc \
 && found=$(gpg --show-keys --with-colons /etc/apt/keyrings/claude-code.asc | awk -F: '$1 == "fpr" {print $10}') \
 && if [ "$found" != "$CLAUDE_RELEASE_FINGERPRINT" ]; then echo "Unexpected Claude Code signing key: $found" >&2; exit 1; fi \
 && echo "deb [signed-by=/etc/apt/keyrings/claude-code.asc] https://downloads.claude.ai/claude-code/apt/stable stable main" \
      > /etc/apt/sources.list.d/claude-code.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends "claude-code${CLAUDE_CODE_VERSION:+=$CLAUDE_CODE_VERSION}" \
 && apt-get purge -y gnupg && apt-get autoremove -y \
 && rm -rf /var/lib/apt/lists/* \
 && claude --version

# The user that owns the mounted files (logs/ is written as that user)
ARG USER_ID=1000
ARG GROUP_ID=1000
RUN (getent group "${GROUP_ID}" >/dev/null || groupadd --gid "${GROUP_ID}" tourney) \
 && useradd --uid "${USER_ID}" --gid "${GROUP_ID}" --home-dir /tmp/home --no-create-home tourney

# The report names the week by the local date: the time zone of the dashboards' machine
ARG TZ=UTC
ENV TZ=${TZ} LANG=C.UTF-8 PYTHONIOENCODING=utf-8 HOME=/tmp/home DISABLE_AUTOUPDATER=1
