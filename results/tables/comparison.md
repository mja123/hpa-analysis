# Comparación Fijo vs HPA


## Perfil: low_steady

| Métrica | Fijo | HPA |
|---|---|---|
| Tiempo resp. promedio (ms) | 33.35 ± 1.14 | 31.92 ± 0.67 |
| Latencia p95 (ms) | 55.80 ± 5.07 | 55.40 ± 3.36 |
| Latencia p99 (ms) | 73.80 ± 5.50 | 81.20 ± 3.27 |
| Throughput (req/s) | 291.00 ± 10.01 | 303.93 ± 6.58 |
| % errores | 0.00 ± 0.00 | 0.00 ± 0.00 |
| Pods máx. | 6.00 ± 0.00 | 30.00 ± 0.00 |
| CPU prom. (milicores) | 2891.45 ± 84.22 | 4013.19 ± 170.47 |
| Memoria máx. (Mi) | 225.60 ± 0.89 | 1065.00 ± 12.19 |
| Reacción HPA (s) | — | 44.54 ± 10.54 |

## Perfil: ramp_up

| Métrica | Fijo | HPA |
|---|---|---|
| Tiempo resp. promedio (ms) | 184.12 ± 18.96 | 128.21 ± 4.62 |
| Latencia p95 (ms) | 410.20 ± 50.87 | 282.20 ± 14.31 |
| Latencia p99 (ms) | 544.20 ± 78.92 | 389.20 ± 22.40 |
| Throughput (req/s) | 242.50 ± 22.10 | 346.24 ± 12.07 |
| % errores | 0.00 ± 0.00 | 0.00 ± 0.00 |
| Pods máx. | 6.00 ± 0.00 | 30.00 ± 0.00 |
| CPU prom. (milicores) | 2946.80 ± 97.08 | 5563.68 ± 318.06 |
| Memoria máx. (Mi) | 237.80 ± 2.95 | 1097.20 ± 3.35 |
| Reacción HPA (s) | — | 57.36 ± 17.49 |

## Perfil: spikes

| Métrica | Fijo | HPA |
|---|---|---|
| Tiempo resp. promedio (ms) | 113.45 ± 5.23 | 81.75 ± 3.01 |
| Latencia p95 (ms) | 396.80 ± 7.95 | 276.60 ± 16.38 |
| Latencia p99 (ms) | 537.65 ± 17.79 | 420.17 ± 37.78 |
| Throughput (req/s) | 195.13 ± 8.98 | 270.44 ± 10.00 |
| % errores | 0.00 ± 0.00 | 0.00 ± 0.00 |
| Pods máx. | 6.00 ± 0.00 | 30.00 ± 0.00 |
| CPU prom. (milicores) | 2444.77 ± 131.22 | 3731.79 ± 442.84 |
| Memoria máx. (Mi) | 240.00 ± 2.92 | 1042.40 ± 79.36 |
| Reacción HPA (s) | — | 51.28 ± 16.84 |
