#!/usr/bin/env bash
# Removes the ShopEasy app from the cluster (the kind cluster itself stays).
set -euo pipefail
kubectl delete namespace shopeasy --ignore-not-found
echo "ShopEasy removed (this also deleted its data volume: accounts, orders, chats)."
echo "To also delete the whole cluster:  kind delete cluster --name \$(kind get clusters | head -1)"
echo "To stop everything (frees RAM):    colima stop"
