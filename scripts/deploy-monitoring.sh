#!/usr/bin/env bash
# Deploy Prometheus, kube-state-metrics and Grafana.
set -euo pipefail
cd "$(dirname "$0")/.."
kubectl create namespace monitoring --dry-run=client -o yaml | kubectl apply -f -
kubectl -n monitoring get secret grafana-admin >/dev/null 2>&1 ||
  kubectl -n monitoring create secret generic grafana-admin --from-literal=password="$(openssl rand -hex 8)"
kubectl apply -k k8s/monitoring
for name in prometheus kube-state-metrics grafana; do
  kubectl -n monitoring rollout status deployment/$name --timeout=300s
done
