#!/usr/bin/env bash
# Ejecuta UNA corrida: despliega el escenario, arranca el sampler, corre JMeter
# contra cart /checkout, y guarda JTL + CSV de pods + eventos.
#
# Uso: scripts/run_test.sh <fixed|hpa> <low_steady|ramp_up|spikes> <run_index>
# Variables de entorno útiles: DURATION, THREADS, SPIKE_THREADS, COOLDOWN_BEFORE,
#   JMETER_IMAGE, SAMPLE_INTERVAL, RESET_REPLICAS=true|false
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

SCENARIO="${1:?escenario requerido: fixed|hpa}"
PROFILE="${2:?perfil requerido: low_steady|ramp_up|spikes}"
RUN="${3:?indice de corrida requerido}"

case "$SCENARIO" in fixed|hpa) ;; *) echo "escenario invalido: $SCENARIO"; exit 1;; esac
case "$PROFILE" in low_steady|ramp_up|spikes) ;; *) echo "perfil invalido: $PROFILE"; exit 1;; esac

ensure_dirs
TAG="${SCENARIO}_${PROFILE}_run${RUN}"
JTL="$JTL_DIR/${TAG}.jtl"
JLOG="$JTL_DIR/${TAG}.log"
PODS_CSV="$RAW_DIR/${TAG}_pods.csv"
EVENTS="$RAW_DIR/${TAG}_events.txt"
META="$RAW_DIR/${TAG}_meta.json"
RESET_REPLICAS="${RESET_REPLICAS:-true}"
COOLDOWN_BEFORE="${COOLDOWN_BEFORE:-15}"

cleanup() {
  [[ -n "${SAMPLER_PID:-}" ]] && kill "$SAMPLER_PID" 2>/dev/null || true
}
trap cleanup EXIT

# ---------------------------------------------------------------------------
# 1) Desplegar el escenario
# ---------------------------------------------------------------------------
log "Desplegando escenario '$SCENARIO' (overlay infra/overlays/$SCENARIO)"
kubectl apply -k "$REPO_ROOT/infra/overlays/$SCENARIO" >/dev/null

if [[ "$SCENARIO" == "fixed" ]]; then
  kubectl delete hpa --all -n "$NAMESPACE" --ignore-not-found >/dev/null 2>&1 || true
fi

if [[ "$RESET_REPLICAS" == "true" ]]; then
  log "Reiniciando réplicas a 2 (baseline)"
  kubectl -n "$NAMESPACE" scale deploy --all --replicas=2 >/dev/null 2>&1 || true
fi

for d in "${DEPLOYMENTS[@]}"; do
  kubectl -n "$NAMESPACE" rollout status "deploy/$d" --timeout=180s >/dev/null
done
log "Despliegue listo. Esperando ${COOLDOWN_BEFORE}s para estabilizar métricas..."
sleep "$COOLDOWN_BEFORE"

# ---------------------------------------------------------------------------
# 2) Resolver acceso al NodePort de cart (vía red docker de minikube)
# ---------------------------------------------------------------------------
MIP="$(minikube ip)"
TARGET_URL="http://${MIP}:${NODE_PORT}"
log "Verificando acceso a cart en ${TARGET_URL} (red docker '${MINIKUBE_NET}')"
for i in $(seq 1 30); do
  if docker run --rm --network "$MINIKUBE_NET" "$CURL_IMAGE" \
       -fsS "${TARGET_URL}/healthz" >/dev/null 2>&1; then break; fi
  sleep 1
  [[ $i -eq 30 ]] && { echo "cart no respondió en ${TARGET_URL}"; exit 1; }
done
log "cart accesible en ${TARGET_URL}"

# ---------------------------------------------------------------------------
# 3) Sampler en background
# ---------------------------------------------------------------------------
python3 "$REPO_ROOT/scripts/sampler.py" "$PODS_CSV" "$NAMESPACE" "$SAMPLE_INTERVAL" &
SAMPLER_PID=$!

# ---------------------------------------------------------------------------
# 4) Ejecutar JMeter (headless) vía Docker
# ---------------------------------------------------------------------------
T0=$(date +%s)
rm -f "$JTL" "$JLOG"

# Propiedades opcionales (-J) según variables de entorno presentes.
PROPS=(-JHOST="$MIP" -JPORT="$NODE_PORT")
[[ -n "${DURATION:-}" ]]       && PROPS+=(-JDURATION="$DURATION")
[[ -n "${RAMP:-}" ]]           && PROPS+=(-JRAMP="$RAMP")
[[ -n "${THREADS:-}" ]]        && PROPS+=(-JTHREADS="$THREADS")
[[ -n "${BASE_THREADS:-}" ]]   && PROPS+=(-JBASE_THREADS="$BASE_THREADS")
[[ -n "${SPIKE_THREADS:-}" ]]  && PROPS+=(-JSPIKE_THREADS="$SPIKE_THREADS")
[[ -n "${SPIKE_DURATION:-}" ]] && PROPS+=(-JSPIKE_DURATION="$SPIKE_DURATION")

log "Ejecutando JMeter: perfil=$PROFILE props=${PROPS[*]}"
docker run --rm --network "$MINIKUBE_NET" \
  -v "$REPO_ROOT":/work -w /work \
  "$JMETER_IMAGE" \
  -n -t "loadtests/${PROFILE}.jmx" \
  -l "results/jtl/${TAG}.jtl" \
  -j "results/jtl/${TAG}.log" \
  "${PROPS[@]}"

T1=$(date +%s)
log "JMeter finalizó en $((T1 - T0))s"

# ---------------------------------------------------------------------------
# 5) Cortar sampler + capturar eventos y metadatos
# ---------------------------------------------------------------------------
kill "$SAMPLER_PID" 2>/dev/null || true
wait "$SAMPLER_PID" 2>/dev/null || true
SAMPLER_PID=""

kubectl -n "$NAMESPACE" get events --sort-by=.lastTimestamp 2>/dev/null > "$EVENTS" || true

cat > "$META" <<EOF
{
  "scenario": "$SCENARIO",
  "profile": "$PROFILE",
  "run": $RUN,
  "load_start_epoch": $T0,
  "load_end_epoch": $T1,
  "duration_s": $((T1 - T0)),
  "namespace": "$NAMESPACE"
}
EOF

log "Resultados:"
log "  JTL    -> $JTL"
log "  pods   -> $PODS_CSV"
log "  events -> $EVENTS"
log "  meta   -> $META"
