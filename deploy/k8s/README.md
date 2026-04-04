# Local k3s Deployment

This manifest set deploys the Copilot demo into one namespace:
`investment-copilot-demo`.

## Deployment story

- The application runs on local k3s for portfolio demo and cloud-native
  architecture validation.
- `check_copilot_k8s_status` uses the backend service account to inspect only
  this namespace with read-only RBAC.
- This keeps the tool-integration story focused on one self-owned application,
  while remaining portable to managed Kubernetes such as Azure AKS.

## Prerequisites

- Keep day-to-day development on Docker Compose for fast edit/reload.
- Use local k3s only as the release/demo runtime for Copilot self-check.
- Make sure a valid provider config file exists on the host. The release script
  reads `${PROVIDERS_FILE_HOST}` and creates `copilot-backend-secret`
  dynamically, so real API keys do not need to be committed into this repo.
  Default path:
  `/home/dtdysh/trading-system/tmp/claude-chat-python/providers.local.json`

## Recommended workflow

- **Inner dev loop**: run Docker Compose, iterate on backend/frontend/prompt
  changes, and validate fast.
- **Release/demo loop**: run `deploy/scripts/release-to-k3s.sh` after a stable
  batch of changes, then use the Data Engineer task template
  `Copilot k3s self-check` to demonstrate tool-based infrastructure
  diagnostics.

This keeps frequent code changes convenient while still providing a
cloud-native runtime story.

## One-command release

```bash
bash deploy/scripts/release-to-k3s.sh
```

The script:

- builds backend/frontend images with a timestamped local tag;
- saves them to `/tmp`;
- imports them into local k3s with `sudo k3s ctr images import`;
- applies all manifests;
- updates backend/frontend deployment image tags;
- waits for postgres/backend/frontend rollout.

## Manual apply

```bash
kubectl apply -f deploy/k8s/namespace.yaml
kubectl apply -f deploy/k8s/postgres-secret.yaml
kubectl apply -f deploy/k8s/postgres-service.yaml
kubectl apply -f deploy/k8s/postgres-statefulset.yaml
kubectl apply -f deploy/k8s/backend-serviceaccount.yaml
kubectl apply -f deploy/k8s/backend-rbac.yaml
kubectl apply -f deploy/k8s/backend-configmap.yaml
kubectl apply -f deploy/k8s/backend-service.yaml
kubectl apply -f deploy/k8s/backend-deployment.yaml
kubectl apply -f deploy/k8s/frontend-service.yaml
kubectl apply -f deploy/k8s/frontend-deployment.yaml
kubectl apply -f deploy/k8s/ingress.yaml
```

## Validate

```bash
kubectl -n investment-copilot-demo get pods,svc,pvc,ingress
```

If `investment-copilot.local` is not resolvable from your browser client, add
a temporary hosts entry pointing it to your k3s node IP.

Then run the Data Engineer task template `Copilot k3s self-check` from
Workspace and verify that the Tool Timeline includes
`check_copilot_k8s_status`.
