# ---------------------------------------------------------------
# ShopEasy on kind - DEPLOY (Windows version of deploy.sh)
# Run from the ShopEasy folder:
#   powershell -ExecutionPolicy Bypass -File .\k8s\deploy.ps1
# Safe to re-run after every code change.
# ---------------------------------------------------------------
$Image = "shopeasy-agent:v1"
$Ns    = "shopeasy"
$App   = "shopeasy-agent"
# Always work from the ShopEasy folder (the parent of k8s\), wherever you run this from
Set-Location (Split-Path -Parent $PSScriptRoot)
Write-Host "Project folder: $(Get-Location)"
function Step($m) { Write-Host "`n> $m" -ForegroundColor Cyan }
# Native tools (docker, kind, kubectl) don't throw on failure; check the exit code ourselves
function Run { param([scriptblock]$cmd, [string]$what)
  & $cmd
  if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: $what" -ForegroundColor Red; exit 1 }
}

Step "1/8 Docker engine"
docker info *> $null
if ($LASTEXITCODE -ne 0) { Write-Host "Docker is not running. Start Docker Desktop, wait for 'Engine running', re-run." -ForegroundColor Red; exit 1 }
Write-Host "Docker OK"

Step "2/8 kind cluster"
$Cluster = (kind get clusters 2>$null | Select-Object -First 1)
if (-not $Cluster) {
  $Cluster = "shopeasy"
  Write-Host "No cluster found -> creating '$Cluster'..."
  Run { kind create cluster --name $Cluster } "create cluster"
} else {
  Write-Host "Using existing cluster: $Cluster"
  docker start "$Cluster-control-plane" | Out-Null
}
Run { kubectl config use-context "kind-$Cluster" } "switch context"
Run { kubectl wait --for=condition=Ready nodes --all --timeout=180s } "node ready"

Step "3/8 Build image $Image"
Run { docker build -t $Image . } "docker build"

Step "4/8 Load image into kind"
kind load docker-image $Image --name $Cluster
if ($LASTEXITCODE -ne 0) {
  Write-Host "Direct load failed -> retrying via tar archive..."
  $tar = Join-Path $env:TEMP "shopeasy-img.tar"
  Run { docker save $Image -o $tar } "docker save"
  Run { kind load image-archive $tar --name $Cluster } "kind load image-archive"
  Remove-Item $tar -ErrorAction SilentlyContinue
}

Step "5/8 Namespace + storage"
Run { kubectl apply -f k8s/namespace.yaml } "namespace"
Run { kubectl apply -f k8s/pvc.yaml } "pvc"

Step "6/8 Secret from .env"
if (-not (Test-Path .env)) { Write-Host ".env not found in $(Get-Location)" -ForegroundColor Red; exit 1 }
kubectl -n $Ns create secret generic shopeasy-env --from-env-file=.env --dry-run=client -o yaml | kubectl apply -f -
if ($LASTEXITCODE -ne 0) { Write-Host "FAILED: secret" -ForegroundColor Red; exit 1 }

Step "7/8 Deployment + Service"
Run { kubectl apply -f k8s/deployment.yaml -f k8s/service.yaml } "apply"
Run { kubectl -n $Ns rollout restart deployment/$App } "rollout restart"
Run { kubectl -n $Ns rollout status deployment/$App --timeout=180s } "rollout status"

Step "8/8 Status"
kubectl -n $Ns get pods,svc,pvc
Write-Host "`nShopEasy is running in Kubernetes (cluster: $Cluster, namespace: $Ns)" -ForegroundColor Green
Write-Host "Open it - run this and keep the window open:"
Write-Host "  kubectl -n $Ns port-forward svc/$App 8501:8501"
Write-Host "then visit http://localhost:8501"
