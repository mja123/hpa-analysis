# Informe — Réplicas fijas vs. HPA

> Plantilla del informe. Las tablas y gráficos se generan con `analysis/analyze.py`
> a partir de las corridas en `results/`. Tras ejecutar la matriz completa
> (`scripts/run_all.sh`), reemplazar las secciones marcadas con los datos reales.

## 1. Objetivo

Comparar dos estrategias de escalado en Kubernetes para una app de 3 microservicios
(catalog, cart, payments):

- **Escenario A — Fijo**: 2 réplicas por servicio, sin autoscaling.
- **Escenario B — HPA**: min=2, max=10, objetivo de CPU 50%.

## 2. Entorno

- minikube (driver docker), 6 CPU / 8 GB.
- metrics-server habilitado (necesario para HPA y `kubectl top`).
- Carga generada con Apache JMeter (vía Docker).
- Recursos por pod: `requests cpu=200m, mem=128Mi` · `limits cpu=1, mem=256Mi`.

## 3. Perfiles de carga

| Perfil | Descripción |
|---|---|
| `low_steady` | Concurrencia baja y constante. |
| `ramp_up` | Carga creciente (ramp-up progresivo). |
| `spikes` | Picos repentinos sobre una base baja. |

Cada combinación escenario × perfil se repite **5 veces**; se reportan media ± desvío.

> **Estado de este informe:** los números provienen de la **matriz completa** —
> 2 escenarios × 3 perfiles × 5 repeticiones = **30 corridas** (`REPS=5 scripts/run_all.sh`).
> Las tablas y gráficos se regeneran con `analysis/analyze.py`.

## 4. Métricas

Tiempo de respuesta promedio, latencia p95/p99, throughput (req/s), % de errores,
uso de CPU y memoria, cantidad de pods activos y tiempo de reacción del HPA.

## 5. Resultados

### 5.1 Tablas comparativas

(generadas en `results/tables/comparison.md`; detalle por corrida en `per_run.csv` y `summary.csv`)

#### Perfil: low_steady (carga baja y constante)

| Métrica | Fijo | HPA |
|---|---|---|
| Tiempo resp. promedio (ms) | 33.35 ± 1.14 | 31.92 ± 0.67 |
| Latencia p95 (ms) | 55.80 ± 5.07 | 55.40 ± 3.36 |
| Latencia p99 (ms) | 73.80 ± 5.50 | 81.20 ± 3.27 |
| Throughput (req/s) | 291.00 ± 10.01 | 303.93 ± 6.58 |
| % errores | 0.00 ± 0.00 | 0.00 ± 0.00 |
| Pods máx. | 6 | 30 |
| CPU prom. (milicores) | 2891 ± 84 | 4013 ± 170 |
| Memoria máx. (Mi) | 226 ± 1 | 1065 ± 12 |
| Reacción HPA (s) | — | 44.5 ± 10.5 |

#### Perfil: ramp_up (carga creciente)

| Métrica | Fijo | HPA |
|---|---|---|
| Tiempo resp. promedio (ms) | 184.12 ± 18.96 | 128.21 ± 4.62 |
| Latencia p95 (ms) | 410.20 ± 50.87 | 282.20 ± 14.31 |
| Latencia p99 (ms) | 544.20 ± 78.92 | 389.20 ± 22.40 |
| Throughput (req/s) | 242.50 ± 22.10 | 346.24 ± 12.07 |
| % errores | 0.00 ± 0.00 | 0.00 ± 0.00 |
| Pods máx. | 6 | 30 |
| CPU prom. (milicores) | 2947 ± 97 | 5564 ± 318 |
| Memoria máx. (Mi) | 238 ± 3 | 1097 ± 3 |
| Reacción HPA (s) | — | 57.4 ± 17.5 |

#### Perfil: spikes (picos repentinos)

| Métrica | Fijo | HPA |
|---|---|---|
| Tiempo resp. promedio (ms) | 113.45 ± 5.23 | 81.75 ± 3.01 |
| Latencia p95 (ms) | 396.80 ± 7.95 | 276.60 ± 16.38 |
| Latencia p99 (ms) | 537.65 ± 17.79 | 420.17 ± 37.78 |
| Throughput (req/s) | 195.13 ± 8.98 | 270.44 ± 10.00 |
| % errores | 0.00 ± 0.00 | 0.00 ± 0.00 |
| Pods máx. | 6 | 30 |
| CPU prom. (milicores) | 2445 ± 131 | 3732 ± 443 |
| Memoria máx. (Mi) | 240 ± 3 | 1042 ± 79 |
| Reacción HPA (s) | — | 51.3 ± 16.8 |

### 5.2 Series temporales (carga, latencia, pods)

Cada gráfico muestra throughput y p95 (ejes gemelos, arriba) y pods activos en escalón (abajo).

**ramp_up** — HPA vs. Fijo:

![ramp_up hpa](charts/ramp_up_hpa_timeline.png)
![ramp_up fijo](charts/ramp_up_fixed_timeline.png)

**spikes** — HPA vs. Fijo:

![spikes hpa](charts/spikes_hpa_timeline.png)
![spikes fijo](charts/spikes_fixed_timeline.png)

**low_steady** — HPA vs. Fijo:

![low_steady hpa](charts/low_steady_hpa_timeline.png)
![low_steady fijo](charts/low_steady_fixed_timeline.png)

### 5.3 Comparación por métrica

![p95](charts/comparison_p95_ms.png)
![throughput](charts/comparison_throughput_rps.png)
![errores](charts/comparison_error_pct.png)
![pods](charts/comparison_max_pods.png)
![reacción HPA](charts/comparison_hpa_reaction_s.png)

## 6. Conclusiones (matriz completa: 5 repeticiones por celda)

- **El HPA mejora throughput y latencia donde hay carga sostenida.** Bajo `ramp_up`
  subió el throughput +43% (242→346 req/s) y bajó la p95 de 410 a 282 ms (−31%) y el
  promedio de 184 a 128 ms. Bajo `spikes` el patrón se repite: +39% de throughput
  (195→270 req/s) y p95 de 397 a 277 ms (−30%). La ventaja es consistente entre
  repeticiones (desvíos del HPA notablemente menores que los del escenario fijo, p. ej.
  p95 ramp_up ±14 vs ±51 ms: el autoscaling también **estabiliza** la performance).
- **Bajo carga baja la diferencia se diluye.** En `low_steady` ambos escenarios quedan
  casi iguales (p95 ~55 ms, throughput ~290–304 req/s): cuando 6 pods ya alcanzan, sumar
  réplicas no mejora la latencia, solo agrega costo.
- **Costo de la reacción.** El HPA tardó en promedio **45–57 s** en crear las primeras
  réplicas (scrapeo del metrics-server ~15 s + ventana de evaluación del HPA). El desvío
  alto (±10–17 s) refleja que el momento del cruce del 50% de CPU varía entre corridas.
  En `ramp_up`/`spikes` la p95 tiene un pico transitorio durante esa ventana
  (ver timelines) antes de estabilizarse al sumar pods.
- **Sin errores (0%) en ningún escenario ni perfil.** Con este nivel de carga la
  diferencia se ve en latencia y throughput, no en disponibilidad: ningún escenario llegó
  a saturarse hasta el punto de rechazar requests.
- **El HPA cambia recursos por rendimiento.** Escaló a 30 pods (2→10 por servicio) en
  los **tres** perfiles, incluido `low_steady`: como cada `/checkout` es CPU-bound y
  satura ~1 core, hasta la carga "baja" mantiene la CPU por encima del objetivo 50%. Eso
  multiplica el consumo agregado — memoria de pico ~226→1065 Mi y CPU hasta ~5.6 cores
  en `ramp_up` — sin beneficio de latencia en el caso de baja carga.
- **Techo del nodo.** Con 6 CPU, los 30 pods (requests 200m = 6 cores) llegan al límite
  del nodo; por eso el HPA alcanza siempre el máximo configurado. En un cluster con más
  nodos el scale-up sería más gradual y `low_steady` probablemente se mantendría cerca
  del mínimo (min=2).

> **Lectura para el trabajo:** el HPA conviene claramente ante carga variable o creciente
> (`ramp_up`, `spikes`), donde mejora y estabiliza latencia y throughput; bajo carga baja
> y constante (`low_steady`) no aporta y solo agrega consumo. El precio del autoscaling es
> el retardo de reacción (~45–57 s aquí), durante el cual la latencia sufre un pico
> transitorio.
