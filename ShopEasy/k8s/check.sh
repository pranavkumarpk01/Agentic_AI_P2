#!/usr/bin/env bash
# ---------------------------------------------------------------
# ShopEasy on kind — PREFLIGHT CHECK (changes nothing, only reads)
# Run from the ShopEasy folder (the one with the Dockerfile):
#     bash k8s/check.sh
# ---------------------------------------------------------------
APP_PORT="${APP_PORT:-8501}"     # port your app listens on inside the container
PASS=0; FAIL=0; WARN=0

# Always work from the ShopEasy folder (the parent of k8s/), wherever you run this from
cd "$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
echo "Project folder: $(pwd)"
ok()   { printf "  \033[32m✔\033[0m %s\n" "$1"; PASS=$((PASS+1)); }
bad()  { printf "  \033[31m✘\033[0m %s\n      → %s\n" "$1" "$2"; FAIL=$((FAIL+1)); }
warn() { printf "  \033[33m!\033[0m %s\n      → %s\n" "$1" "$2"; WARN=$((WARN+1)); }

echo ""
echo "== 1. Tools installed =="
if command -v docker >/dev/null 2>&1; then ok "docker CLI: $(docker --version 2>/dev/null)"; else bad "docker CLI missing" "brew install docker"; fi
if command -v kind   >/dev/null 2>&1; then ok "kind: $(kind version 2>/dev/null)";          else bad "kind missing" "brew install kind"; fi
if command -v kubectl >/dev/null 2>&1; then ok "kubectl: $(kubectl version --client 2>/dev/null | head -1)"; else bad "kubectl missing" "brew install kubectl"; fi
if command -v colima >/dev/null 2>&1; then ok "colima installed (your Docker engine)"; HAS_COLIMA=1
else warn "colima not found" "Fine if you use Docker Desktop instead; otherwise: brew install colima"; HAS_COLIMA=0; fi

echo ""
echo "== 2. Docker engine running =="
if docker info >/dev/null 2>&1; then
  ok "Docker engine is running"
  MEM=$(docker info --format '{{.MemTotal}}' 2>/dev/null || echo 0)
  MEM_GB=$((MEM / 1024 / 1024 / 1024))
  CPUS=$(docker info --format '{{.NCPU}}' 2>/dev/null || echo 0)
  if [ "$MEM_GB" -lt 4 ]; then
    warn "Docker VM has only ~${MEM_GB} GB RAM, ${CPUS} CPU" "kind + app needs ~4 GB+. Run: colima stop && colima start --cpu 4 --memory 6"
  else ok "Docker VM resources: ~${MEM_GB} GB RAM, ${CPUS} CPU"; fi
else
  if [ "$HAS_COLIMA" = 1 ]; then bad "Docker engine NOT running" "Run: colima start   (deploy.sh does this for you)"
  else bad "Docker engine NOT running" "Start Docker Desktop (or install colima and run: colima start)"; fi
fi

echo ""
echo "== 3. kind cluster =="
CLUSTERS=$(kind get clusters 2>/dev/null)
if [ -z "$CLUSTERS" ]; then
  bad "No kind cluster found" "deploy.sh will create one called 'shopeasy' (or run: kind create cluster --name shopeasy)"
else
  for C in $CLUSTERS; do
    STATES=$(docker ps -a --filter "label=io.x-k8s.kind.cluster=$C" --format '{{.Names}}={{.State}}' 2>/dev/null | tr '\n' ' ')
    if echo "$STATES" | grep -q "=running"; then ok "Cluster '$C' exists and its node container is running ($STATES)"
    else warn "Cluster '$C' exists but node is stopped ($STATES)" "This is the 'activate' step: docker start ${C}-control-plane  (deploy.sh does this)"; fi
  done
  FIRST=$(echo "$CLUSTERS" | head -1)
  CTX=$(kubectl config current-context 2>/dev/null)
  if [ "$CTX" = "kind-$FIRST" ]; then ok "kubectl context points to kind-$FIRST"
  else warn "kubectl context is '$CTX'" "Run: kubectl config use-context kind-$FIRST  (deploy.sh does this)"; fi
  if kubectl --context "kind-$FIRST" get nodes >/dev/null 2>&1; then
    ok "API server reachable: $(kubectl --context kind-$FIRST get nodes --no-headers 2>/dev/null | awk '{print $1" "$2}' | tr '\n' ' ')"
  else warn "Cannot reach cluster API yet" "Usually fixed once the node container is started"; fi
fi

echo ""
echo "== 4. Your project (current folder: $(pwd)) =="
if [ -f Dockerfile ]; then
  ok "Dockerfile found"
  EXPOSED=$(grep -iE '^\s*EXPOSE' Dockerfile | awk '{print $2}' | head -1)
  if [ -n "$EXPOSED" ] && [ "$EXPOSED" != "$APP_PORT" ]; then
    warn "Dockerfile EXPOSEs $EXPOSED but k8s files use $APP_PORT" "Change 8501 → $EXPOSED in k8s/deployment.yaml and k8s/service.yaml"
  elif [ -n "$EXPOSED" ]; then ok "Dockerfile port $EXPOSED matches k8s files"; fi
  if grep -E 'CMD|ENTRYPOINT' Dockerfile | grep -qE '127\.0\.0\.1|localhost'; then
    bad "App binds to 127.0.0.1/localhost" "Inside Kubernetes it must listen on 0.0.0.0 (e.g. streamlit run ... --server.address=0.0.0.0)"
  fi
else bad "No Dockerfile in this folder" "cd into ShopEasy"; fi

if [ -f .env ]; then
  ok ".env found"
  if grep -qE '^(GOOGLE_API_KEY|GEMINI_API_KEY)=.+' .env; then ok "Gemini API key variable present in .env"
  else warn "No GOOGLE_API_KEY / GEMINI_API_KEY in .env" "The agent will fail on its first LLM call without it"; fi
  if grep -qE "^[A-Za-z_]+=[\"']" .env; then warn ".env values are wrapped in quotes" "Kubernetes keeps the quotes literally — remove them (KEY=value)"; fi
  if grep -qE '^export ' .env; then bad ".env lines start with 'export'" "Remove 'export ' — kubectl can't read that format"; fi
else bad "No .env file" "deploy.sh turns .env into a Kubernetes Secret — create it first"; fi

if [ -f .dockerignore ] && grep -qE '^\.env$' .dockerignore; then ok ".env excluded from the image (.dockerignore)"
else warn ".env is not in .dockerignore" "Add a line '.env' so your API key is not baked into the image"; fi

for f in namespace.yaml pvc.yaml deployment.yaml service.yaml deploy.sh; do
  [ -f "k8s/$f" ] && ok "k8s/$f present" || bad "k8s/$f missing" "The k8s folder must sit inside the ShopEasy folder"
done

echo ""
echo "== RESULT: $PASS ok, $WARN warnings, $FAIL problems =="
[ "$FAIL" -eq 0 ] && echo "Ready → run: bash k8s/deploy.sh" || echo "Fix the ✘ items above (or let deploy.sh handle the ones it says it does), then re-run."
echo ""
