#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "${PROJECT_ROOT}/config/versions.env"

export ANSIBLE_CONFIG="${PROJECT_ROOT}/ansible/ansible.cfg"
export ANSIBLE_INVENTORY="${PROJECT_ROOT}/ansible/inventories/lab/hosts.yml"
export KUBECONFIG="${PROJECT_ROOT}/artifacts/kubeconfig"

for command in ansible-playbook docker helm kubectl openssl; do
  command -v "$command" >/dev/null || { echo "Falta el comando: $command" >&2; exit 1; }
done
docker buildx version >/dev/null || { echo "Falta el complemento Docker Buildx" >&2; exit 1; }
[[ -s "$KUBECONFIG" ]] || { echo "Ejecuta primero ./scripts/bootstrap-cluster.sh" >&2; exit 1; }

mkdir -p \
  "${PROJECT_ROOT}/.secrets" \
  "${PROJECT_ROOT}/artifacts/images/amd64" \
  "${PROJECT_ROOT}/artifacts/images/arm64"
if [[ ! -s "${PROJECT_ROOT}/.secrets/rabbitmq_app_password" ]]; then
  umask 077
  openssl rand -hex 24 >"${PROJECT_ROOT}/.secrets/rabbitmq_app_password"
fi
if [[ ! -s "${PROJECT_ROOT}/.secrets/grafana_admin_password" ]]; then
  umask 077
  openssl rand -hex 18 >"${PROJECT_ROOT}/.secrets/grafana_admin_password"
fi
[[ -s "${PROJECT_ROOT}/.secrets/teams_webhook_url" ]] || {
  echo "Falta .secrets/teams_webhook_url" >&2
  exit 1
}
RABBIT_PASSWORD="$(<"${PROJECT_ROOT}/.secrets/rabbitmq_app_password")"
GRAFANA_PASSWORD="$(<"${PROJECT_ROOT}/.secrets/grafana_admin_password")"

echo "Creando namespaces"
kubectl apply -f "${PROJECT_ROOT}/kubernetes/base/namespaces.yaml"

echo "Configurando Traefik en alta disponibilidad (3 réplicas)"
kubectl apply -f "${PROJECT_ROOT}/kubernetes/base/traefik-ha.yaml"

echo "Instalando cert-manager"
helm repo add jetstack https://charts.jetstack.io --force-update
helm upgrade --install cert-manager jetstack/cert-manager \
  --namespace cert-manager --create-namespace \
  --version "${CERT_MANAGER_VERSION#v}" --set crds.enabled=true \
  --wait --timeout 10m

echo "Instalando los operadores de RabbitMQ"
kubectl apply -f "https://github.com/rabbitmq/cluster-operator/releases/download/${RABBITMQ_CLUSTER_OPERATOR_VERSION}/cluster-operator.yml"
kubectl apply -f "https://github.com/rabbitmq/messaging-topology-operator/releases/download/${RABBITMQ_TOPOLOGY_OPERATOR_VERSION}/messaging-topology-operator-with-certmanager.yaml"
kubectl --namespace rabbitmq-system rollout status deployment/rabbitmq-cluster-operator --timeout=5m
kubectl --namespace rabbitmq-system rollout status deployment/messaging-topology-operator --timeout=5m

echo "Instalando KEDA"
helm repo add kedacore https://kedacore.github.io/charts --force-update
helm upgrade --install keda kedacore/keda \
  --namespace keda --version "$KEDA_CHART_VERSION" \
  --set-string 'nodeSelector.warehouse\.io/workload=platform' \
  --wait --timeout 10m

echo "Instalando Prometheus, Grafana y Alertmanager"
kubectl --namespace monitoring create secret generic grafana-admin \
  --from-literal=admin-user=admin --from-literal=admin-password="$GRAFANA_PASSWORD" \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl --namespace monitoring create secret generic teams-webhook \
  --from-file=url="${PROJECT_ROOT}/.secrets/teams_webhook_url" \
  --dry-run=client -o yaml | kubectl apply -f -
helm repo add prometheus-community https://prometheus-community.github.io/helm-charts --force-update
helm upgrade --install monitoring prometheus-community/kube-prometheus-stack \
  --namespace monitoring --version "$KUBE_PROMETHEUS_STACK_CHART_VERSION" \
  --values "${PROJECT_ROOT}/kubernetes/monitoring/values.yaml" \
  --wait --timeout 15m

echo "Creando las credenciales de la aplicación"
RABBIT_URI="amqp://warehouse-app:${RABBIT_PASSWORD}@warehouse.warehouse.svc.cluster.local:5672/warehouse"
kubectl --namespace warehouse create secret generic warehouse-app-credentials \
  --from-literal=username=warehouse-app \
  --from-literal=password="$RABBIT_PASSWORD" \
  --from-literal=uri="$RABBIT_URI" \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl --namespace warehouse label secret warehouse-app-credentials rabbitmq.com/topology-operator=true --overwrite

echo "Construyendo las imágenes AMD64 y ARM64 de la aplicación"
BUILDX_BUILDER="cimsi-multiarch"
if ! docker buildx inspect "$BUILDX_BUILDER" >/dev/null 2>&1; then
  docker buildx create --name "$BUILDX_BUILDER" --driver docker-container >/dev/null
fi
docker buildx inspect "$BUILDX_BUILDER" --bootstrap >/dev/null

for arch in amd64 arm64; do
  for component in producer consumer; do
    docker buildx build \
      --builder "$BUILDX_BUILDER" \
      --platform "linux/${arch}" \
      --file "${PROJECT_ROOT}/app/${component}/Dockerfile" \
      --tag "warehouse/${component}:${APP_VERSION}" \
      --output "type=docker,dest=${PROJECT_ROOT}/artifacts/images/${arch}/${component}-${APP_VERSION}.tar" \
      "${PROJECT_ROOT}/app"
  done
done
ansible-playbook "${PROJECT_ROOT}/ansible/playbooks/import-images.yml"

echo "Desplegando RabbitMQ"
kubectl apply -f "${PROJECT_ROOT}/kubernetes/rabbitmq/cluster.yaml"
kubectl --namespace warehouse wait rabbitmqcluster/warehouse --for=condition=AllReplicasReady --timeout=15m
kubectl apply -f "${PROJECT_ROOT}/kubernetes/rabbitmq/topology.yaml"
kubectl --namespace warehouse wait --for=condition=Ready --timeout=5m \
  -f "${PROJECT_ROOT}/kubernetes/rabbitmq/topology.yaml"

echo "Desplegando el productor y los robots"
kubectl apply -f "${PROJECT_ROOT}/kubernetes/apps/producer.yaml"
kubectl apply -f "${PROJECT_ROOT}/kubernetes/apps/consumer.yaml"
kubectl --namespace warehouse set image deployment/producer "producer=warehouse/producer:${APP_VERSION}"
kubectl --namespace warehouse set image deployment/robot "robot=warehouse/consumer:${APP_VERSION}"
kubectl apply -f "${PROJECT_ROOT}/kubernetes/apps/pdb.yaml"
kubectl apply -f "${PROJECT_ROOT}/kubernetes/apps/keda.yaml"
kubectl apply -f "${PROJECT_ROOT}/kubernetes/rabbitmq/management-ingress.yaml"

echo "Aplicando la monitorización"
kubectl apply -f "${PROJECT_ROOT}/kubernetes/monitoring/monitors.yaml"
kubectl apply -f "${PROJECT_ROOT}/kubernetes/monitoring/alerts.yaml"
kubectl apply -f "${PROJECT_ROOT}/kubernetes/monitoring/dashboard.yaml"

kubectl --namespace warehouse rollout status deployment/producer --timeout=5m
kubectl --namespace warehouse rollout status deployment/robot --timeout=5m
kubectl --namespace warehouse get pods,services,rabbitmqclusters

WORKER_IP="$(kubectl get nodes -l warehouse.io/workload=platform -o jsonpath='{.items[0].status.addresses[?(@.type=="InternalIP")].address}')"
RABBIT_USER="$(kubectl --namespace warehouse get secret warehouse-default-user -o jsonpath='{.data.username}' | base64 -d)"
RABBIT_ADMIN_PASSWORD="$(kubectl --namespace warehouse get secret warehouse-default-user -o jsonpath='{.data.password}' | base64 -d)"

echo
echo "Añade a tu archivo hosts:"
echo "$WORKER_IP warehouse.local grafana.local rabbitmq.local"
echo "Aplicación: http://warehouse.local"
echo "Grafana:    http://grafana.local (admin / $GRAFANA_PASSWORD)"
echo "RabbitMQ:   http://rabbitmq.local ($RABBIT_USER / $RABBIT_ADMIN_PASSWORD)"
