#!/usr/bin/env bash
# Configuración común para los scripts de prueba.
set -euo pipefail

# Raíz del repo (este archivo vive en scripts/).
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Kubernetes
NAMESPACE="${NAMESPACE:-backend}"
SERVICES=(catalog cart payments)
DEPLOYMENTS=(catalog-service cart-service payments-service)

# Acceso al servicio cart (entrypoint de carga) vía NodePort sobre la red docker
# de minikube. Los contenedores JMeter/curl se conectan a esa red y alcanzan el
# nodo en <minikube-ip>:<NODE_PORT>.
MINIKUBE_NET="${MINIKUBE_NET:-minikube}"
NODE_PORT="${NODE_PORT:-30080}"

# Imagen de JMeter (configurable). alpine/jmeter trae JMeter 5.6 con Java incluido.
JMETER_IMAGE="${JMETER_IMAGE:-alpine/jmeter:latest}"
CURL_IMAGE="${CURL_IMAGE:-curlimages/curl:latest}"

# Imágenes de la app
IMAGE_TAG="${IMAGE_TAG:-v0.0.2}"

# Directorios de resultados
RESULTS_DIR="${RESULTS_DIR:-$REPO_ROOT/results}"
RAW_DIR="$RESULTS_DIR/raw"
JTL_DIR="$RESULTS_DIR/jtl"

# Muestreo
SAMPLE_INTERVAL="${SAMPLE_INTERVAL:-2}"

log() { echo -e "[$(date +%H:%M:%S)] $*" >&2; }

ensure_dirs() { mkdir -p "$RAW_DIR" "$JTL_DIR" "$RESULTS_DIR/tables" "$RESULTS_DIR/charts"; }
