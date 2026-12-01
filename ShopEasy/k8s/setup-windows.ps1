# ---------------------------------------------------------------
# STUDENT SETUP - Windows 10/11
# Installs: WSL2 (if missing), Docker Desktop, kind, kubectl  (via winget)
# Then:     starts Docker Desktop and creates the kind cluster "shopeasy"
#
# Run in PowerShell (as normal user; it asks for admin only when needed):
#   powershell -ExecutionPolicy Bypass -File .\k8s\setup-windows.ps1
# Safe to run again.
# ---------------------------------------------------------------
$Cluster = "shopeasy"
function Step($m) { Write-Host "`n> $m" -ForegroundColor Cyan }
function Ok($m)   { Write-Host "  [OK] $m" -ForegroundColor Green }
function Fail($m) { Write-Host "  [X]  $m" -ForegroundColor Red; exit 1 }
function Refresh-Path {
  # winget installs update PATH in the registry; reload it so this window sees new tools
  $env:Path = [Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
              [Environment]::GetEnvironmentVariable("Path", "User")
}
function Has($cmd) { [bool](Get-Command $cmd -ErrorAction SilentlyContinue) }

# 1. winget (Windows package manager, built into Windows 10 21H2+ / 11)
Step "1/7 winget"
if (-not (Has "winget")) { Fail "winget not found. Install 'App Installer' from the Microsoft Store, then re-run." }
Ok "winget available"

# 2. WSL2 - Docker Desktop runs Linux containers inside WSL2
Step "2/7 WSL2"
wsl --status *> $null
if ($LASTEXITCODE -ne 0) {
  Write-Host "  WSL2 is not installed. Installing (needs admin + a RESTART)..."
  Start-Process powershell -Verb RunAs -Wait -ArgumentList "wsl --install --no-distribution"
  Write-Host "`n  Restart your PC now, then run this script again." -ForegroundColor Yellow
  exit 0
}
Ok "WSL2 present"

# 3. Install tools (skips what is already installed)
Step "3/7 Install Docker Desktop, kind, kubectl"
$pkgs = @(
  @{ cmd = "docker";  id = "Docker.DockerDesktop" },
  @{ cmd = "kind";    id = "Kubernetes.kind" },
  @{ cmd = "kubectl"; id = "Kubernetes.kubectl" }
)
foreach ($p in $pkgs) {
  if (Has $p.cmd) { Ok "$($p.cmd) already installed" }
  else {
    Write-Host "  -> installing $($p.id)..."
    winget install -e --id $p.id --accept-source-agreements --accept-package-agreements
    Refresh-Path
  }
}
Refresh-Path
foreach ($p in $pkgs) {
  if (-not (Has $p.cmd)) { Fail "$($p.cmd) still not found. Close PowerShell, open a new one, and re-run." }
}

# 4. Start Docker Desktop and wait for the engine
Step "4/7 Start Docker Desktop"
docker info *> $null
if ($LASTEXITCODE -ne 0) {
  $dd = "$env:ProgramFiles\Docker\Docker\Docker Desktop.exe"
  if (Test-Path $dd) { Start-Process $dd } else { Fail "Docker Desktop.exe not found at $dd" }
  Write-Host "  Waiting for Docker engine (first start can take 1-2 min; accept the terms window)..."
  for ($i = 0; $i -lt 60; $i++) {
    docker info *> $null
    if ($LASTEXITCODE -eq 0) { break }
    Start-Sleep -Seconds 5
  }
  docker info *> $null
  if ($LASTEXITCODE -ne 0) { Fail "Docker engine did not start. Open Docker Desktop manually, wait for 'Engine running', re-run." }
}
Ok "Docker engine running"

# 5. Create the kind cluster (or wake it up)
Step "5/7 kind cluster '$Cluster'"
$existing = kind get clusters 2>$null
if ($existing -contains $Cluster) {
  Ok "Cluster exists -> starting its node container"
  docker start "$Cluster-control-plane" | Out-Null
} else {
  kind create cluster --name $Cluster --wait 120s
  if ($LASTEXITCODE -ne 0) { Fail "kind create cluster failed (is Docker Desktop running?)" }
}

# 6. Point kubectl at it
Step "6/7 kubectl context"
kubectl config use-context "kind-$Cluster"
kubectl wait --for=condition=Ready nodes --all --timeout=180s
if ($LASTEXITCODE -ne 0) { Fail "Node did not become Ready" }

# 7. Verify
Step "7/7 Verify"
docker --version; kind version; kubectl version --client
kubectl cluster-info
kubectl get nodes -o wide
kubectl get pods -n kube-system

Write-Host "`nSetup complete. Cluster '$Cluster' is ready." -ForegroundColor Green
Write-Host "Next: cd into the ShopEasy folder, create .env with GOOGLE_API_KEY, then run:"
Write-Host "  powershell -ExecutionPolicy Bypass -File .\k8s\deploy.ps1"
