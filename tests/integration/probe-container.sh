#!/bin/sh
# The part of probe.sh that runs in the container of the dialect.
#
# Installs $CRONTAB, starts $DAEMON under faketime at $START, waits until the
# sentinel job has run, and prints what the jobs did.

# A fake sendmail, recording the mail cron sends. In BusyBox, the original
# is a link to the busybox binary, which must not be overwritten.
rm -f /usr/sbin/sendmail
printf "#!/bin/sh\necho \"sendmail \$*\" >> /tmp/probe-mail\ncat >> /tmp/probe-mail\n" \
    >/usr/sbin/sendmail
chmod +x /usr/sbin/sendmail

echo "--- crontab:"
if printf "%s" "$CRONTAB" | crontab - 2>&1; then
    echo "installed"
else
    echo "rejected"
    exit 1
fi
# $DAEMON is the command and its options: it must be split.
# shellcheck disable=SC2086
faketime -f "@$START" $DAEMON >/tmp/probe-log 2>&1 &
tries=0
until [ -e /tmp/probe-sentinel ]; do
    tries=$((tries + 1))
    if [ "$tries" -gt 40 ]; then
        echo "the sentinel job did not run" >&2
        cat /tmp/probe-log >&2
        exit 1
    fi
    sleep 1
done
# Let the other jobs of the minute finish.
sleep 3

echo "--- files written in /tmp:"
for file in /tmp/*; do
    case $file in
    /tmp/probe-*) continue ;;
    *) [ -f "$file" ] || continue ;;
    esac
    # Show a carriage return in the name, which cron may keep in a command.
    printf "%s:\n" "$file" | sed "s/$(printf "\r")/\\\\r/g"
    sed "s/^/    /" "$file"
done
echo "--- mail:"
cat /tmp/probe-mail 2>/dev/null || true
echo "--- log:"
cat /tmp/probe-log
