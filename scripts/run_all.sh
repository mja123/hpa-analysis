#!/usr/bin/env bash
# Ejecuta la matriz completa: 2 escenarios x 3 perfiles x N repeticiones.
# Entre corridas espera un cooldown para que el HPA reduzca réplicas (scaleDown).
#
# Uso: scripts/run_all.sh
# Variables: REPS (default 5), COOLDOWN (default 150s), SCENARIOS, PROFILES
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/lib.sh"

REPS="${REPS:-5}"
COOLDOWN="${COOLDOWN:-150}"
read -r -a SCENARIOS <<< "${SCENARIOS:-fixed hpa}"
read -r -a PROFILES <<< "${PROFILES:-low_steady ramp_up spikes}"

ensure_dirs
log "Matriz: escenarios=[${SCENARIOS[*]}] perfiles=[${PROFILES[*]}] reps=$REPS"

total=$(( ${#SCENARIOS[@]} * ${#PROFILES[@]} * REPS ))
i=0
for scenario in "${SCENARIOS[@]}"; do
  for profile in "${PROFILES[@]}"; do
    for run in $(seq 1 "$REPS"); do
      i=$((i + 1))
      log "===== [$i/$total] $scenario / $profile / run $run ====="
      "$REPO_ROOT/scripts/run_test.sh" "$scenario" "$profile" "$run"
      if [[ $i -lt $total ]]; then
        log "Cooldown ${COOLDOWN}s (esperando scaleDown del HPA)..."
        sleep "$COOLDOWN"
      fi
    done
  done
done

log "Matriz completa. Corré 'python3 analysis/analyze.py' para generar tablas y gráficos."
