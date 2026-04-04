#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
NAMESPACE="${NAMESPACE:-investment-copilot-demo}"
TAG="${IMAGE_TAG:-local-$(date +%Y%m%d-%H%M%S)}"
BACKEND_IMAGE="investment-research-copilot-backend:${TAG}"
FRONTEND_IMAGE="investment-research-copilot-frontend:${TAG}"
BACKEND_TAR="/tmp/investment-research-copilot-backend-${TAG}.tar"
FRONTEND_TAR="/tmp/investment-research-copilot-frontend-${TAG}.tar"
PROVIDERS_FILE_HOST="${PROVIDERS_FILE_HOST:-/home/dtdysh/trading-system/tmp/claude-chat-python/providers.local.json}"

require_cmd() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "Missing required command: $1" >&2
    exit 1
  fi
}

require_cmd docker
require_cmd kubectl

K3S_CMD=()
if command -v sudo >/dev/null 2>&1 && sudo -n k3s ctr images import --help >/dev/null 2>&1; then
  K3S_CMD=(sudo -n k3s)
elif command -v k3s >/dev/null 2>&1 && k3s --version >/dev/null 2>&1; then
  K3S_CMD=(k3s)
else
  echo "k3s image import is not available in non-interactive mode." >&2
  echo "Please configure passwordless sudo for k3s, or run the image import step manually." >&2
  exit 1
fi

if [[ ! -f "${PROVIDERS_FILE_HOST}" ]]; then
  echo "Provider config not found: ${PROVIDERS_FILE_HOST}" >&2
  echo "Set PROVIDERS_FILE_HOST to a providers.local.json file before releasing." >&2
  exit 1
fi

echo "Release tag: ${TAG}"
echo "Building backend image: ${BACKEND_IMAGE}"
docker build -t "${BACKEND_IMAGE}" "${ROOT_DIR}/backend"

echo "Building frontend image: ${FRONTEND_IMAGE}"
docker build -t "${FRONTEND_IMAGE}" "${ROOT_DIR}/frontend"

echo "Saving images to /tmp"
docker save "${BACKEND_IMAGE}" -o "${BACKEND_TAR}"
docker save "${FRONTEND_IMAGE}" -o "${FRONTEND_TAR}"

echo "Importing images into local k3s"
"${K3S_CMD[@]}" ctr images import "${BACKEND_TAR}"
"${K3S_CMD[@]}" ctr images import "${FRONTEND_TAR}"

echo "Applying Kubernetes manifests"
kubectl apply -f "${ROOT_DIR}/deploy/k8s/namespace.yaml"
kubectl apply -f "${ROOT_DIR}/deploy/k8s/postgres-secret.yaml"
kubectl apply -f "${ROOT_DIR}/deploy/k8s/postgres-service.yaml"
kubectl apply -f "${ROOT_DIR}/deploy/k8s/postgres-statefulset.yaml"
kubectl apply -f "${ROOT_DIR}/deploy/k8s/backend-serviceaccount.yaml"
kubectl apply -f "${ROOT_DIR}/deploy/k8s/backend-rbac.yaml"
kubectl apply -f "${ROOT_DIR}/deploy/k8s/backend-configmap.yaml"
kubectl -n "${NAMESPACE}" create secret generic copilot-backend-secret \
  --from-literal=GITHUB_TOKEN="${GITHUB_TOKEN:-}" \
  --from-literal=EMBEDDING_API_KEY="${EMBEDDING_API_KEY:-}" \
  --from-literal=EMBEDDING_BASE_URL="${EMBEDDING_BASE_URL:-}" \
  --from-file=providers.local.json="${PROVIDERS_FILE_HOST}" \
  --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f "${ROOT_DIR}/deploy/k8s/backend-service.yaml"
kubectl apply -f "${ROOT_DIR}/deploy/k8s/backend-deployment.yaml"
kubectl apply -f "${ROOT_DIR}/deploy/k8s/frontend-service.yaml"
kubectl apply -f "${ROOT_DIR}/deploy/k8s/frontend-deployment.yaml"
kubectl apply -f "${ROOT_DIR}/deploy/k8s/ingress.yaml"

echo "Updating deployment images"
kubectl -n "${NAMESPACE}" set image deployment/backend backend="${BACKEND_IMAGE}"
kubectl -n "${NAMESPACE}" set image deployment/frontend frontend="${FRONTEND_IMAGE}"

echo "Waiting for rollout"
kubectl -n "${NAMESPACE}" rollout status statefulset/postgres --timeout=300s
kubectl -n "${NAMESPACE}" rollout status deployment/backend --timeout=300s
kubectl -n "${NAMESPACE}" rollout status deployment/frontend --timeout=300s

echo "Release completed."
echo "Check resources:"
echo "  kubectl -n ${NAMESPACE} get pods,svc,pvc,ingress"
echo ""
echo "If DNS is not configured, add this temporary hosts entry on your client machine:"
echo "  <K3S_NODE_IP> investment-copilot.local"
echo ""
echo "Then open http://investment-copilot.local and run the Data Engineer task template:"
echo "  Copilot k3s self-check"
