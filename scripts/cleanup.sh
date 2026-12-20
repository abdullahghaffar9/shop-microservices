#!/usr/bin/env bash
# Remove everything this project created.  Usage: scripts/cleanup.sh <dockerhub-user>
# Touches only this project's resources; the Minikube cluster itself keeps running.
set -euo pipefail
cd "$(dirname "$0")/.."
user=$1 node=${NODE_CONTAINER:-minikube}

echo "== Kubernetes: application and monitoring"
kubectl -n shop delete hpa,deployment,service,pvc --all --ignore-not-found --wait
kubectl delete pv shop-db-pv --ignore-not-found --wait
kubectl delete namespace shop --ignore-not-found --wait
kubectl delete -k k8s/monitoring --ignore-not-found --wait
# The next deployment makes a new database password, so the old files must go too.
docker exec "$node" rm -rf /data/shop-db

echo "== Docker: test containers and locally built images"
docker compose -p shoptest -f docker-compose.test.yml down -v --remove-orphans
docker images --format '{{.Repository}}:{{.Tag}}' |
  { grep -E "^$user/shop-(product-service|order-service|frontend):" || true; } | xargs -r docker rmi -f

echo "== What is left"
kubectl get namespaces
docker images
