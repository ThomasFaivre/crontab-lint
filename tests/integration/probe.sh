#!/bin/sh
# Run a crontab under a real cron daemon at a fake date, and print what it did.
#
# Usage: tests/integration/probe.sh [-v] DIALECT DATE TIME < CRONTAB
#
# Installs CRONTAB with the crontab command of DIALECT (vixie, cronie or
# busybox), starts the daemon under faketime 10 seconds before DATE TIME
# (e.g. 2026-06-01 00:01), and waits until the jobs of that minute have
# started. Then it prints the files the jobs wrote in /tmp, the mail cron
# sent and the daemon log. With -v, the daemon logs how it parses the crontab.
#
# Run it on the host: it needs Docker. It builds the image of DIALECT from
# <dialect>.Dockerfile, with the same tag as the integration tests, and runs
# probe-container.sh in a container of that image.

set -eu

verbose=false
if [ "${1:-}" = -v ]; then
    verbose=true
    shift
fi
if [ $# -ne 3 ]; then
    sed -n 's/^# Usage: /usage: /p' "$0" >&2
    exit 2
fi
dialect=$1 date=$2 time=$3

# Vixie cron and cronie only log to stderr with a debug flag: misc adds
# almost nothing else.
case $dialect in
vixie) daemon="cron -f -x misc" ;;
cronie) daemon="crond -n -x misc" ;;
busybox) daemon="crond -f -d 8" ;;
*)
    echo "unknown dialect: $dialect (vixie, cronie or busybox)" >&2
    exit 2
    ;;
esac
if $verbose; then
    case $dialect in
    busybox) daemon="crond -f -d 0" ;;
    *) daemon="$daemon,pars,load" ;;
    esac
fi

hour=${time%:*} minute=${time#*:}
# 10 seconds before TIME, so that the daemon is ready when the minute starts.
start=$(date -u -d "$date $time:00 UTC 10 seconds ago" "+%Y-%m-%d %H:%M:%S")

here=$(dirname "$0")
image=crontab-lint-test-$dialect
docker build -q -t "$image" -f "$here/$dialect.Dockerfile" "$here" >/dev/null

# The sentinel job comes first, so that the crontab cannot change its
# environment. It shows that the jobs of the minute have started.
crontab="${minute#0} ${hour#0} * * * : > /tmp/probe-sentinel
$(cat)
"

docker run --rm -i -e CRONTAB="$crontab" -e START="$start" -e DAEMON="$daemon" \
    "$image" sh -s <"$here/probe-container.sh"
