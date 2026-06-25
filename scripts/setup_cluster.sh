#!/usr/bin/env bash
# Prepara el cluster minikube desde cero para las pruebas.
# ⚠️ DESTRUCTIVO: borra el cluster minikube actual (y todo lo desplegado en él).
#
# Uso: scripts/setup_cluster.sh [fixed|hpa]   (default: hpa)
# Variables: MK_CPUS (6), MK_MEM (8192), SKIP_DELETE=true para no recrear.
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

DEPLOY_SCENARIO="${1:-hpa}"
MK_CPUS="${MK_CPUS:-6}"
MK_MEM="${MK_MEM:-8192}"
SKIP_DELETE="${SKIP_DELETE:-false}"

if [[ "$SKIP_DELETE" != "true" ]]; then
  log "⚠️  Borrando cluster minikube actual..."
  minikube delete || true
  log "Creando minikube con ${MK_CPUS} CPU / ${MK_MEM}MB"
  minikube start --cpus="$MK_CPUS" --memory="$MK_MEM" --driver=docker
fi

log "Habilitando addons: metrics-server, ingress"
minikube addons enable metrics-server
minikube addons enable ingress || log "ingress no se pudo habilitar (opcional)"

log "Construyendo imágenes para el daemon de minikube (tag $IMAGE_TAG)"
# Apuntamos el docker CLI al daemon de minikube: el contexto de build se transmite
# desde el host (el daemon del nodo no puede leer /mnt/c directamente).
eval "$(minikube docker-env)"
for s in "${SERVICES[@]}"; do
  log "  build mja123/$s:$IMAGE_TAG"
  docker build -t "mja123/$s:$IMAGE_TAG" -f "$REPO_ROOT/backend/$s/dockerfile" "$REPO_ROOT/backend/$s"
done
eval "$(minikube docker-env -u)"

log "Esperando a metrics-server..."
kubectl -n kube-system rollout status deploy/metrics-server --timeout=180s || true

log "Desplegando escenario inicial: $DEPLOY_SCENARIO"
kubectl apply -k "$REPO_ROOT/infra/overlays/$DEPLOY_SCENARIO"
for d in "${DEPLOYMENTS[@]}"; do
  kubectl -n "$NAMESPACE" rollout status "deploy/$d" --timeout=180s
done

log "Estado:"
kubectl -n "$NAMESPACE" get pods,svc,hpa
log "Cluster listo. Probá: scripts/run_test.sh $DEPLOY_SCENARIO ramp_up 1"
