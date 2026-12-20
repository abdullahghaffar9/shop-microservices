#!/usr/bin/env bash
# Prepare a fresh Ubuntu cloud server: Docker, Jenkins, kubectl and a Minikube cluster.
# Run once as the normal login user:  bash server/setup.sh
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive

echo "== 1/5 Docker, Java, tools"
sudo apt-get update -q
sudo apt-get install -yq docker.io docker-buildx docker-compose-v2 git curl openssl fontconfig openjdk-21-jre-headless
sudo usermod -aG docker "$USER"

echo "== 2/5 Jenkins"
sudo curl -fsSL https://pkg.jenkins.io/debian-stable/jenkins.io-2026.key -o /usr/share/keyrings/jenkins.asc
echo "deb [signed-by=/usr/share/keyrings/jenkins.asc] https://pkg.jenkins.io/debian-stable binary/" |
  sudo tee /etc/apt/sources.list.d/jenkins.list >/dev/null
sudo apt-get update -q
sudo apt-get install -yq jenkins
sudo usermod -aG docker jenkins
jar=jenkins-plugin-manager-2.17.0.jar
base=https://github.com/jenkinsci/plugin-installation-manager-tool/releases/download/2.17.0
(cd /tmp && curl -fsSLO "$base/$jar" && curl -fsSL "$base/$jar.sha256" | awk -v f=$jar '{print $1 "  " f}' | sha256sum -c)
sudo java -jar /tmp/$jar --war /usr/share/java/jenkins.war --plugin-download-directory /var/lib/jenkins/plugins \
  --plugins workflow-aggregator git github docker-workflow credentials-binding junit htmlpublisher timestamper pipeline-graph-view
sudo chown -R jenkins:jenkins /var/lib/jenkins/plugins
# The Selenium report draws its table with inline JavaScript, which Jenkins blocks by default.
# "sandbox" without allow-same-origin keeps the report unable to act as the logged-in user.
sudo mkdir -p /etc/systemd/system/jenkins.service.d
sudo tee /etc/systemd/system/jenkins.service.d/reports.conf >/dev/null <<'CONF'
[Service]
Environment="JAVA_OPTS=-Djava.awt.headless=true \"-Dhudson.model.DirectoryBrowserSupport.CSP=sandbox allow-scripts; default-src 'none'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline';\""
CONF
sudo systemctl daemon-reload
sudo systemctl enable jenkins
sudo systemctl restart jenkins

echo "== 3/5 kubectl and Minikube"
version=$(curl -fsSL https://dl.k8s.io/release/stable.txt)
(cd /tmp && curl -fsSLO "https://dl.k8s.io/release/$version/bin/linux/amd64/kubectl" &&
  echo "$(curl -fsSL "https://dl.k8s.io/release/$version/bin/linux/amd64/kubectl.sha256")  kubectl" | sha256sum -c &&
  curl -fsSLO https://storage.googleapis.com/minikube/releases/latest/minikube-linux-amd64)
sudo install /tmp/kubectl /usr/local/bin/kubectl
sudo install /tmp/minikube-linux-amd64 /usr/local/bin/minikube

echo "== 4/5 Kubernetes cluster"
# The published ports make the shop, Prometheus and Grafana reachable on the server itself.
sg docker -c "minikube start --driver=docker --container-runtime=containerd --cpus=${CPUS:-3} --memory=${MEMORY:-5g} \
  --ports=30080:30080,30090:30090,30300:30300 --addons=metrics-server"

# Minikube measures CPU once a minute; every 15 seconds lets the autoscaler react sooner.
kubectl -n kube-system get deployment metrics-server -o yaml |
  sed 's/--metric-resolution=60s/--metric-resolution=15s/' | kubectl apply -f -

echo "== 5/5 Let Jenkins use the cluster"
kubectl config view --flatten --minify | sudo install -D -o jenkins -g jenkins -m 600 /dev/stdin /var/lib/jenkins/.kube/config
sudo -u jenkins -H kubectl get nodes
echo "Done. Jenkins is on port 8080."
