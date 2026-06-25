# HPA Observability — Réplicas fijas vs. Horizontal Pod Autoscaler

Comparación del comportamiento de una app de microservicios en Kubernetes bajo dos
estrategias de escalado, midiendo latencia, throughput, errores, uso de recursos,
cantidad de pods y tiempo de reacción del autoscaler.

## Arquitectura

Tres microservicios FastAPI (Python). Cada uno expone trabajo **CPU-bound** para que
la carga consuma CPU real y el HPA pueda dispararse.

```
        JMeter  ──POST /checkout──►  cart-service
                                        │  (consume CPU local)
                                        ├──GET  /products──►  catalog-service
                                        └──POST /pay──────►  payments-service
```

- **catalog** (`backend/catalog`): `/products`, `/work`, `/healthz`.
- **payments** (`backend/payments`): `/pay`, `/work`, `/healthz`.
- **cart** (`backend/cart`): `/checkout` (orquesta los otros dos), `/work`, `/healthz`.

El coste de CPU por request se ajusta con la env `WORK_ITERATIONS`.

## Escenarios

| | Réplicas | Autoscaling |
|---|---|---|
| **A — Fijo** (`infra/overlays/fixed`) | 2 por servicio | — |
| **B — HPA** (`infra/overlays/hpa`) | 2–10 por servicio | CPU objetivo 50% |

Manifiestos con [Kustomize]: `infra/base` + dos overlays. Recursos por pod:
`requests cpu=200m / mem=128Mi`, `limits cpu=1 / mem=256Mi`.

## Requisitos

- Docker, minikube, kubectl (ya presentes en el entorno).
- JMeter se ejecuta vía Docker (`alpine/jmeter`), **no** hace falta instalar Java.
- Python 3 con `pandas`, `numpy`, `matplotlib` para el análisis (ver más abajo).

## Puesta en marcha

```bash
# 1) (Re)crear el cluster con 6 CPU / 8 GB, metrics-server e imágenes construidas.
#    ⚠️ DESTRUCTIVO: borra el minikube actual.
scripts/setup_cluster.sh hpa        # despliega el escenario HPA por defecto

# 2) Verificar
kubectl -n backend get pods,hpa
```

## Ejecutar pruebas de carga

Perfiles JMeter (`loadtests/`):
- `low_steady.jmx` — carga baja y estable (concurrencia constante).
- `ramp_up.jmx` — carga creciente (ramp-up progresivo).
- `spikes.jmx` — picos repentinos (ráfagas escalonadas sobre una base baja).

```bash
# Una corrida puntual:  <escenario> <perfil> <indice>
scripts/run_test.sh hpa ramp_up 1
scripts/run_test.sh fixed low_steady 1

# Matriz completa (2 escenarios x 3 perfiles x 5 repeticiones):
REPS=5 scripts/run_all.sh
```

Cada corrida genera:
- `results/jtl/<tag>.jtl` — muestras de JMeter (latencia, éxito, hilos…).
- `results/raw/<tag>_pods.csv` — serie temporal de pods, CPU, memoria y estado del HPA.
- `results/raw/<tag>_events.txt` — eventos de Kubernetes (incluye `ScalingReplicaSet`).
- `results/raw/<tag>_meta.json` — marcas de tiempo de la corrida.

Variables útiles: `DURATION`, `THREADS`, `SPIKE_THREADS`, `COOLDOWN`, `JMETER_IMAGE`.

## Análisis y reporte

```bash
python3 -m venv analysis/venv
analysis/venv/bin/pip install -r analysis/requirements.txt
analysis/venv/bin/python analysis/analyze.py
```

Genera:
- `results/tables/per_run.csv` — métricas por corrida.
- `results/tables/summary.csv` — agregado (media ± desvío) por escenario y perfil.
- `results/tables/comparison.md` — tabla comparativa **Fijo vs HPA**.
- `results/charts/<perfil>_<escenario>_timeline.png` — carga, latencia y pods en el tiempo.
- `results/charts/comparison_<métrica>.png` — barras comparativas.

El informe final está en [`results/REPORT.md`](results/REPORT.md).

## Métricas registradas

Tiempo de respuesta promedio · latencia p95 / p99 · throughput (req/s) · % de errores ·
uso de CPU y memoria · cantidad de pods activos · **tiempo de reacción del HPA**
(Δt entre el inicio de la carga y el primer aumento de réplicas deseadas).

## Estructura

```
backend/<svc>/src/main.py   código de cada microservicio
infra/base                  manifiestos base (namespace, deployments, services)
infra/overlays/{fixed,hpa}  los dos escenarios
loadtests/*.jmx             planes JMeter (3 perfiles)
scripts/                    setup_cluster, run_test, run_all, sampler
analysis/analyze.py         parseo + tablas + gráficos
results/                    salidas (jtl, raw, tables, charts) + REPORT.md
```

[Kustomize]: https://kustomize.io/
