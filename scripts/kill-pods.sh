#!/usr/bin/env bash
# Fault tolerance demo: destroy one frontend pod and one product pod without warning,
# then time how long Kubernetes takes to replace them.
set -euo pipefail
echo "== Before"; kubectl -n shop get pods
victims=$(for app in frontend product-service; do
  kubectl -n shop get pods -l app=$app -o name | head -1; done)
echo "== Killing:" $victims
start=$(date +%s)
kubectl -n shop delete $victims --grace-period=0 --force 2>/dev/null
for app in frontend product-service; do
  kubectl -n shop rollout status deployment/$app --timeout=180s
done
echo "== Recovered in $(($(date +%s) - start)) seconds"; kubectl -n shop get pods
