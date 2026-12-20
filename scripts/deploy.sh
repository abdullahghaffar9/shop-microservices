#!/usr/bin/env bash
# Deploy one version of the application.  Usage: scripts/deploy.sh <dockerhub-user> <image-tag>
set -euo pipefail
cd "$(dirname "$0")/.."
user=$1 tag=$2

kubectl apply -f k8s/app/00-namespace.yaml
kubectl -n shop get secret shop-db >/dev/null 2>&1 ||
  kubectl -n shop create secret generic shop-db --from-literal=password="$(openssl rand -hex 16)"

for file in k8s/app/*.yaml; do
  sed "s|DOCKERHUB_USER/|$user/|; s|IMAGE_TAG|$tag|" "$file" | kubectl apply -f -
done
kubectl -n shop annotate deployment product-service order-service frontend \
  kubernetes.io/change-cause="image tag $tag" --overwrite
for name in postgres product-service order-service frontend; do
  kubectl -n shop rollout status deployment/$name --timeout=300s
done
