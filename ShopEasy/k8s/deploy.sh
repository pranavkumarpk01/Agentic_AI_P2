#!/usr/bin/env bash
# ---------------------------------------------------------------
# ShopEasy on kind — ONE-COMMAND DEPLOY
# Run from the ShopEasy folder:   bash k8s/deploy.sh
# Safe to re-run any time (after code changes too).
# ---------------------------------------------------------------
set -euo pipefail
IMAGE="shopeasy-agent:v1"
NS="shopeasy"
APP="shopeasy-agent"
LOCAL_PORT="${LOCAL_PORT:-8501}"
step() { printf "\n\033[36m▶ %s\033[0m\n" "$1"; }

# Always work from the ShopEasy folder (the parent of k8s/), wherever you run this from
cd "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
echo "Project folder: $(pwd)"

# 1. Docker engine ------------------------------------------------
step "1/8 Docker engine"
if ! docker info >/dev/null 2>&1; then
  if command -v colima >/dev/null 2>&1; then
    echo "Docker not running → starting Colima (4 CPU / 6 GB)…"
    colima start --cpu 4 --memory 6
  else
    echo "Docker is not running. Start Docker Desktop and re-run."; exit 1
  fi
fi
echo "Docker OK"

# 2. kind cluster: reuse existing, or create one -------------------
step "2/8 kind cluster"
CLUSTER="${CLUSTER:-$(kind get clusters 2>/dev/null | head -1)}"
if [ -z "$CLUSTER" ]; then
  CLUSTER="shopeasy"
  echo "No cluster found → creating '$CLUSTER' (takes ~1 min)…"
  kind create cluster --name "$CLUSTER"
else
  echo "Using existing cluster: $CLUSTER"
  # "Activate": after a Colima/Mac restart the node container is stopped
  for node in $(docker ps -a --filter "label=io.x-k8s.kind.cluster=$CLUSTER" --format '{{.Names}}'); do
    docker start "$node" >/dev/null && echo "node $node running"
  done
fi
kubectl config use-context "kind-$CLUSTER" >/dev/null
echo "Waiting for node(s) to be Ready…"
kubectl wait --for=condition=Ready nodes --all --timeout=180s

# 3. Build image ----------------------------------------------------
step "3/8 Build image $IMAGE"
docker build -t "$IMAGE" .

# 4. Load image into kind (kind can't see your local Docker images) --
step "4/8 Load image into kind"
if ! kind load docker-image "$IMAGE" --name "$CLUSTER"; then
  echo "Direct load failed → retrying via tar archive…"
  TMP_TAR="$(mktemp -t shopeasy-img).tar"
  docker save "$IMAGE" -o "$TMP_TAR"
  kind load image-archive "$TMP_TAR" --name "$CLUSTER"
  rm -f "$TMP_TAR"
fi

# 5. Namespace ------------------------------------------------------
step "5/8 Namespace + storage"
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/pvc.yaml

# 6. Secret from .env (API keys never go into YAML or the image) ----
step "6/8 Secret from .env"
[ -f .env ] || { echo ".env not found in $(pwd)"; exit 1; }
kubectl -n "$NS" create secret generic shopeasy-env --from-env-file=.env \
  --dry-run=client -o yaml | kubectl apply -f -

# 7. Deployment + Service --------------------------------------------
step "7/8 Deployment + Service"
kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml
# Same tag (v1) every time → force pods to pick up the freshly loaded image
kubectl -n "$NS" rollout restart deployment/"$APP"
kubectl -n "$NS" rollout status deployment/"$APP" --timeout=180s

# 8. Done -----------------------------------------------------------
step "8/8 Status"
kubectl -n "$NS" get pods,svc
cat <<EOF

✅ ShopEasy is running in Kubernetes (cluster: $CLUSTER, namespace: $NS)

Open it in your browser — run this and keep the terminal open:
    kubectl -n $NS port-forward svc/$APP $LOCAL_PORT:8501
then visit  http://localhost:$LOCAL_PORT
(first page load creates the databases + demo accounts)
(stop the Docker version first if it is using port 8501: docker stop shopeasy)

Logs:      kubectl -n $NS logs -f deploy/$APP
CLI tools: kubectl -n $NS exec -it deploy/$APP -- python cli_manager.py
Clean up:  bash k8s/cleanup.sh
EOF
