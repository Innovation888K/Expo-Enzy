#!/bin/sh
# Restart cloudflared when it is still running but has no healthy edge
# connection.
#
# `Restart=on-failure` never fires for the failure that actually happened on
# 2026-11-13: the process stayed up with zero registered connections while
# Cloudflare's edge answered 502/530 to every visitor. cloudflared exposes a
# readiness endpoint on its metrics server (127.0.0.1:20241 by default) that
# answers 200 only when at least one QUIC/HTTP2 connection is registered, so
# that is the signal to act on.
#
# Runs from cloudflared-watchdog.timer every 30 s. A single bad sample is
# ignored; WATCHDOG_THRESHOLD consecutive ones (3 => ~90 s down) trigger a
# restart. The strike count lives in /run so it survives between the timer's
# one-shot processes.

set -eu

URL="${WATCHDOG_URL:-http://127.0.0.1:20241/ready}"
STATE="${WATCHDOG_STATE:-/run/cloudflared-watchdog.strikes}"
LIMIT="${WATCHDOG_THRESHOLD:-3}"

strikes=0
if [ -r "$STATE" ]; then
    strikes=$(cat "$STATE" 2>/dev/null || echo 0)
fi
case "$strikes" in
    '' | *[!0-9]*) strikes=0 ;;
esac

# -f makes curl treat the 503 that /ready returns while disconnected as a
# failure, and also catches the metrics server being gone entirely.
if curl -fsS -m 5 -o /dev/null "$URL"; then
    echo 0 > "$STATE"
    exit 0
fi

strikes=$((strikes + 1))
echo "$strikes" > "$STATE"
echo "cloudflared-watchdog: /ready failed ($strikes/$LIMIT)"

if [ "$strikes" -ge "$LIMIT" ]; then
    echo "cloudflared-watchdog: no healthy edge connection, restarting cloudflared"
    systemctl restart cloudflared
    echo 0 > "$STATE"
fi
