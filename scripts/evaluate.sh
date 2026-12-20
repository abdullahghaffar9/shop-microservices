#!/usr/bin/env bash
# Performance evaluation: same shop, three workloads.
#   1 normal load, 2 replicas   2 high load, scaling blocked   3 high load, autoscaling on
# Settings: DURATION (seconds per phase), NORMAL and HIGH (number of users).
set -euo pipefail
cd "$(dirname "$0")/.."
duration=${DURATION:-180} normal=${NORMAL:-10} high=${HIGH:-300}
target=${SHOP_URL:-http://localhost:30080}
mkdir -p results; rm -f results/*.csv results/summary.md
max_replicas() { for n in frontend product-service; do
  kubectl -n shop patch hpa $n -p "{\"spec\":{\"maxReplicas\":$1}}"; done; }
recorder=
trap 'kill $recorder 2>/dev/null || true; max_replicas 6' EXIT

echo "time,phase,deployment,replicas,cpu_percent_of_request" >results/replicas.csv
record() { while :; do
  kubectl -n shop get hpa -o jsonpath='{range .items[*]}{.metadata.name},{.status.currentReplicas},{.status.currentMetrics[0].resource.current.averageUtilization}{"\n"}{end}' |
    sed "s/^/$(date +%T),$1,/" >>results/replicas.csv || true
  sleep 5; done; }

run() { # name, users
  echo "== Phase $1: $2 users for ${duration}s"
  record "$1" & recorder=$!
  docker run --rm --network "${LOCUST_NETWORK:-host}" -v "${HOST_DIR:-$PWD}/loadtest:/mnt/locust:ro" \
    locustio/locust:2.32.4 -f /mnt/locust/locustfile.py --headless --host "$target" \
    -u "$2" -r "$(( $2 / 20 + 1 ))" -t "${duration}s" --only-summary --csv /tmp/out --exit-code-on-error 0 2>&1 \
    | tee "results/$1.txt"
  kill $recorder; recorder=
}

max_replicas 2
kubectl -n shop wait --for=jsonpath='{.status.currentReplicas}'=2 hpa --all --timeout=120s
sleep 20   # let pods left over from an earlier run finish
run normal "$normal"
run high-fixed "$high"
max_replicas 6
run high-autoscaled "$high"

{ echo "| Phase | Requests | Failures | Average (ms) | Requests/s | Highest frontend replicas |"
  echo "|---|---|---|---|---|---|"
  for p in normal high-fixed high-autoscaled; do
    top=$(awk -F, -v p=$p '$2==p && $3=="frontend" && $4>m {m=$4} END {print m+0}' results/replicas.csv)
    # first "Aggregated" line: name requests fails(%) | avg min max med | req/s fail/s
    awk -v p=$p -v top=$top '$1=="Aggregated" {split($3,f,"("); print "| " p " | " $2 " | " f[1] " | " $5 " | " $10 " | " top " |"; exit}' "results/$p.txt"
  done; } | tee results/summary.md
echo "Response time percentiles are at the end of results/<phase>.txt; replica history is in results/replicas.csv"
