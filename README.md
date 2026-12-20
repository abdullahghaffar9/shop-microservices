# Desk Shop: automated deployment and monitoring of a microservices application

CSC418 DevOps for Cloud Computing, Lab Project. Razi-ur-Rehman, FA23-BAI-045.

```
browser -> frontend -> product-service -> PostgreSQL (PersistentVolume)
                  \-> order-service  ---/
                          \-> product-service (reserves stock)
```

| Folder | Contents |
|---|---|
| `frontend`, `product-service`, `order-service` | Flask services, each with its Dockerfile and unit tests |
| `functional-tests`, `docker-compose.test.yml` | Selenium tests and the temporary copy of the app they run against |
| `Jenkinsfile` | Pipeline: fetch, build, unit test, images, functional test, deploy, monitor, cleanup |
| `k8s/app` | Deployments, Services, PV, PVC, autoscalers |
| `k8s/monitoring` | Prometheus, kube-state-metrics, Grafana and its dashboard |
| `loadtest`, `scripts` | Locust workload and the demo scripts |
| `server/setup.sh` | Prepares the Ubuntu cloud server |

## Demos (on the server, while the application is deployed)

```
scripts/with-probe.sh scripts/kill-pods.sh     # fault tolerance
scripts/with-probe.sh scripts/deploy.sh <dockerhub-user> <tag>   # rolling update
scripts/evaluate.sh                            # three workloads, about 10 minutes
kubectl -n monitoring get secret grafana-admin -o jsonpath='{.data.password}' | base64 -d   # Grafana login (user: admin)
```

Ports: Jenkins 8080, shop 30080, Prometheus 30090, Grafana 30300.
After restarting the server run `minikube start`.

Both data services share one PostgreSQL server but own separate tables and never read each other's.
