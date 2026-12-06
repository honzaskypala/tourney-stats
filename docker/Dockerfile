# Runtime for the daily job (daily.py, crawl.py, generate.py, publish.py): the interpreter and tools only.
# The code, data and secrets stay outside the image and are mounted into the container, so a `git pull`
# in the mounted repository keeps deploying new code without a rebuild. See docs/production.md.
#
#   docker build -t tourney-stats \
#       --build-arg USER_ID=$(id -u) --build-arg GROUP_ID=$(id -g) \
#       --build-arg HOME_DIR=$HOME --build-arg TZ=Europe/Prague docker/
FROM python:3.11-slim-bookworm

# git: `git pull` in the daily job; openssh-client: git over ssh; lftp: publish.py; tzdata: the time zone
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates git lftp openssh-client tzdata \
 && rm -rf /var/lib/apt/lists/*

# Pinned so that a rebuild does not change them silently (keep in step with requirements.txt)
RUN pip install --no-cache-dir openpyxl==3.1.5 pypdf==7.2.0

# The user that owns the mounted files (ssh also needs a passwd entry for it)
ARG USER_ID=1000
ARG GROUP_ID=1000
ARG HOME_DIR=/home/tourney
RUN (getent group "${GROUP_ID}" >/dev/null || groupadd --gid "${GROUP_ID}" tourney) \
 && useradd --uid "${USER_ID}" --gid "${GROUP_ID}" --home-dir "${HOME_DIR}" --no-create-home tourney

# `daily.py` and the logs use the local date: set the time zone of the dashboards' machine
ARG TZ=UTC
ENV TZ=${TZ} LANG=C.UTF-8 PYTHONIOENCODING=utf-8
