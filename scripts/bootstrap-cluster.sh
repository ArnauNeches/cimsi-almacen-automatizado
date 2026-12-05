#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
source "${PROJECT_ROOT}/config/versions.env"

export ANSIBLE_CONFIG="${PROJECT_ROOT}/ansible/ansible.cfg"
export ANSIBLE_INVENTORY="${PROJECT_ROOT}/ansible/inventories/lab/hosts.yml"
export KUBECONFIG="${PROJECT_ROOT}/artifacts/kubeconfig"

for command in ansible-galaxy ansible-playbook kubectl openssl; do
  command -v "$command" >/dev/null || { echo "Falta el comando: $command" >&2; exit 1; }
done

[[ -f "$ANSIBLE_INVENTORY" ]] || { echo "Falta el inventario: $ANSIBLE_INVENTORY" >&2; exit 1; }

mkdir -p "${PROJECT_ROOT}/.secrets" "${PROJECT_ROOT}/artifacts"
if [[ ! -s "${PROJECT_ROOT}/.secrets/k3s_token" ]]; then
  umask 077
  openssl rand -hex 32 >"${PROJECT_ROOT}/.secrets/k3s_token"
fi

echo "Instalando dependencias de Ansible"
ansible-galaxy collection install -r "${PROJECT_ROOT}/ansible/requirements.yml"

echo "Comprobando los nodos"
ansible-playbook "${PROJECT_ROOT}/ansible/playbooks/preflight.yml"

echo "Instalando K3s"
export K3S_VERSION
ansible-playbook "${PROJECT_ROOT}/ansible/playbooks/site.yml"

echo "Comprobando el clúster"
kubectl wait --for=condition=Ready nodes --all --timeout=300s
kubectl get nodes -o wide
