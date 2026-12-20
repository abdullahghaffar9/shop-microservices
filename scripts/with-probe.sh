#!/usr/bin/env bash
# Run a command while requesting the shop's product page 5 times a second, and report
# how many requests failed.  Usage: scripts/with-probe.sh <command...>
# Examples:
#   scripts/with-probe.sh scripts/kill-pods.sh
#   scripts/with-probe.sh scripts/deploy.sh <dockerhub-user> <new-tag>
set -uo pipefail
url=${SHOP_URL:-http://localhost:30080/}
log=$(mktemp)
( while :; do
    curl -s -o /dev/null -m 5 -w '%{http_code}\n' "$url" >>"$log"; sleep 0.2
  done ) &
probe=$!
trap 'kill $probe 2>/dev/null; rm -f "$log"' EXIT
sleep 2
"$@"; status=$?
sleep 10   # keep probing while old pods finish
echo "== Availability while running: $*"
echo "requests: $(wc -l <"$log")   failed: $(grep -vc '^200$' "$log")"
sort "$log" | uniq -c
exit $status
