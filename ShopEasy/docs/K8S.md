# ShopEasy – running on Kubernetes (kind, local only)

Run every command from the `ShopEasy` folder. Same app and same `.env` as the Docker version, but now Kubernetes runs it.

## 0. One-time setup (installs tools + creates the kind cluster "shopeasy")
    bash k8s/setup-mac.sh                                                  # Mac
    powershell -ExecutionPolicy Bypass -File .\k8s\setup-windows.ps1      # Windows

## 1. Check that everything is ready (changes nothing, Mac)
    bash k8s/check.sh

## 2. Deploy (safe to re-run after every code change)
    bash k8s/deploy.sh                                                     # Mac
    powershell -ExecutionPolicy Bypass -File .\k8s\deploy.ps1             # Windows
It starts Colima if Docker is off, starts your existing kind cluster (or creates one), builds the image,
loads it into kind, turns `.env` into a Secret, and applies the YAML files.

## 3. Open the app
    kubectl -n shopeasy port-forward svc/shopeasy-agent 8501:8501
Open http://localhost:8501 and keep that terminal open. If the Docker version is still running, stop it first (`docker stop shopeasy`), because both use port 8501.

## What each file is
| File | Kubernetes object | Docker equivalent |
|---|---|---|
| k8s/namespace.yaml | Namespace `shopeasy` | – |
| k8s/pvc.yaml | PersistentVolumeClaim (1 Gi) | `-v shopeasy-data:/app/data` |
| Secret (made by deploy.sh) | Secret `shopeasy-env` | `--env-file .env` |
| k8s/deployment.yaml | Deployment (1 pod, health probes) | `docker run` + HEALTHCHECK |
| k8s/service.yaml | Service on 8501 | `-p 8501:8501` |

## Everyday commands
    kubectl -n shopeasy get pods,svc,pvc
    kubectl -n shopeasy logs -f deploy/shopeasy-agent
    kubectl -n shopeasy describe pod -l app=shopeasy-agent      # why is a pod not starting?
    kubectl -n shopeasy exec -it deploy/shopeasy-agent -- python cli_customer.py --customer C001
    kubectl -n shopeasy exec -it deploy/shopeasy-agent -- python cli_manager.py
    kubectl -n shopeasy delete pod -l app=shopeasy-agent        # self-healing demo: a new pod appears, data stays

## Troubleshooting
- **ErrImagePull / ImagePullBackOff**: the image isn't inside kind. Re-run `bash k8s/deploy.sh`.
- **CrashLoopBackOff**: run `kubectl -n shopeasy logs deploy/shopeasy-agent --previous`. This is usually a missing GOOGLE_API_KEY.
- **Pod stuck in Pending**: run `kubectl -n shopeasy get pvc`. If it says Pending, check the `standard` storage class with `kubectl get sc`.
- **Cluster unreachable after a Mac restart**: run `colima start`, then `bash k8s/deploy.sh` (it starts the kind node again).
- **Changed .env**: re-run deploy.sh. It updates the Secret and restarts the pod.

## Cleanup
    bash k8s/cleanup.sh     # removes the app AND its data volume
    colima stop             # frees RAM
