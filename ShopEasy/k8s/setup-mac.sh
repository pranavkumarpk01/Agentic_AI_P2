#!/usr/bin/env bash
# ---------------------------------------------------------------
# STUDENT SETUP — macOS (Apple Silicon or Intel)
# Installs: Colima (Docker engine), Docker CLI, kind, kubectl
# Then:     starts Colima and creates the kind cluster "shopeasy"
# Run:      bash k8s/setup-mac.sh        (safe to run again)
# ---------------------------------------------------------------
set -euo pipefail
CLUSTER="shopeasy"
step() { printf "\n\033[36m▶ %s\033[0m\n" "$1"; }

# 1. Homebrew is the Mac package manager. We need it for everything else.
step "1/6 Homebrew"
if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew is not installed. Install it with this command, then run this script again:"
  echo '  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"'
  exit 1
fi
echo "Homebrew OK: $(brew --version | head -1)"

# 2. Install the four tools (skips anything already installed)
step "2/6 Install tools"
USING_DOCKER_DESKTOP=0
if [ -d "/Applications/Docker.app" ]; then
  USING_DOCKER_DESKTOP=1
  echo "Docker Desktop found → skipping Colima (Docker Desktop is your Docker engine)."
  TOOLS="kind kubectl"
else
  TOOLS="colima docker kind kubectl"
fi
for t in $TOOLS; do
  if brew list --formula "$t" >/dev/null 2>&1 || command -v "$t" >/dev/null 2>&1; then
    echo "  ✔ $t already installed"
  else
    echo "  → installing $t…"; brew install "$t"
  fi
done

# 3. Start the Docker engine
step "3/6 Start Docker engine"
if docker info >/dev/null 2>&1; then
  echo "Docker engine already running"
elif [ "$USING_DOCKER_DESKTOP" = 1 ]; then
  echo "Opening Docker Desktop… (accept its terms the first time)"
  open -a Docker
  for i in $(seq 1 60); do docker info >/dev/null 2>&1 && break; sleep 3; done
else
  # 4 CPUs + 6 GB RAM is comfortable for kind + ShopEasy
  colima start --cpu 4 --memory 6
fi
docker info >/dev/null 2>&1 || { echo "Docker engine did not start."; exit 1; }
echo "Docker engine running: $(docker info --format '{{.NCPU}} CPU, {{.MemTotal}} bytes RAM')"

# 4. Create the kind cluster (or wake it up if it already exists)
step "4/6 kind cluster '$CLUSTER'"
if kind get clusters 2>/dev/null | grep -qx "$CLUSTER"; then
  echo "Cluster exists → making sure its node container is running"
  docker start "${CLUSTER}-control-plane" >/dev/null
else
  kind create cluster --name "$CLUSTER" --wait 120s
fi

# 5. Point kubectl at the new cluster
step "5/6 kubectl context"
kubectl config use-context "kind-$CLUSTER"
kubectl wait --for=condition=Ready nodes --all --timeout=180s

# 6. Prove it works
step "6/6 Verify"
echo "--- versions ---"
docker --version; kind version; kubectl version --client | head -1
echo "--- cluster ---"
kubectl cluster-info
kubectl get nodes -o wide
echo "--- system pods (should all be Running) ---"
kubectl get pods -n kube-system
cat <<EOF

✅ Setup complete. Your cluster '$CLUSTER' is ready.
Next: cd into the ShopEasy folder, create .env with your GOOGLE_API_KEY, then run
      bash k8s/check.sh
      bash k8s/deploy.sh
EOF
