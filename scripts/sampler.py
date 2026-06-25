#!/usr/bin/env python3
"""Muestrea el estado del cluster cada N segundos y lo escribe a un CSV.

Por cada intervalo registra, para los 3 servicios:
  - réplicas ready / deseadas (Deployment)
  - cantidad de pods
  - uso de CPU (milicores) y memoria (Mi)  -> kubectl top pods
  - estado del HPA (currentReplicas, desiredReplicas, CPU% actual) si existe

Uso: sampler.py <output.csv> [namespace] [interval_seconds]
Se detiene con SIGINT/SIGTERM (lo envía run_test.sh al terminar la carga).
"""
import csv
import json
import signal
import subprocess
import sys
import time

NS = sys.argv[2] if len(sys.argv) > 2 else "backend"
INTERVAL = float(sys.argv[3]) if len(sys.argv) > 3 else 2.0
OUT = sys.argv[1]

SERVICES = ["catalog-service", "cart-service", "payments-service"]

_running = True


def _stop(*_):
    global _running
    _running = False


signal.signal(signal.SIGINT, _stop)
signal.signal(signal.SIGTERM, _stop)


def kubectl_json(args):
    try:
        out = subprocess.run(
            ["kubectl", "-n", NS, *args, "-o", "json"],
            capture_output=True, text=True, timeout=15,
        )
        if out.returncode != 0:
            return None
        return json.loads(out.stdout)
    except Exception:
        return None


def cpu_to_m(val):
    """'123m' -> 123 ; '1' -> 1000."""
    val = val.strip()
    if val.endswith("m"):
        return int(val[:-1])
    if val.endswith("n"):  # nanocores
        return int(val[:-1]) // 1_000_000
    try:
        return int(float(val) * 1000)
    except ValueError:
        return 0


def mem_to_mi(val):
    val = val.strip()
    if val.endswith("Mi"):
        return int(val[:-2])
    if val.endswith("Gi"):
        return int(float(val[:-2]) * 1024)
    if val.endswith("Ki"):
        return int(val[:-2]) // 1024
    return 0


def top_pods():
    """Devuelve {service: {'cpu_m':x, 'mem_mi':y, 'pods':n}}."""
    res = {s: {"cpu_m": 0, "mem_mi": 0, "pods": 0} for s in SERVICES}
    try:
        out = subprocess.run(
            ["kubectl", "-n", NS, "top", "pods", "--no-headers"],
            capture_output=True, text=True, timeout=15,
        )
        if out.returncode != 0:
            return res
        for line in out.stdout.splitlines():
            parts = line.split()
            if len(parts) < 3:
                continue
            name, cpu, mem = parts[0], parts[1], parts[2]
            for s in SERVICES:
                if name.startswith(s + "-"):
                    res[s]["cpu_m"] += cpu_to_m(cpu)
                    res[s]["mem_mi"] += mem_to_mi(mem)
                    res[s]["pods"] += 1
    except Exception:
        pass
    return res


def deploy_state():
    res = {s: {"ready": 0, "desired": 0} for s in SERVICES}
    data = kubectl_json(["get", "deploy"])
    if not data:
        return res
    for item in data.get("items", []):
        name = item["metadata"]["name"]
        if name in res:
            res[name]["ready"] = item.get("status", {}).get("readyReplicas", 0) or 0
            res[name]["desired"] = item.get("spec", {}).get("replicas", 0) or 0
    return res


def hpa_state():
    res = {s: {"cur": "", "des": "", "cpu": ""} for s in SERVICES}
    data = kubectl_json(["get", "hpa"])
    if not data:
        return res
    for item in data.get("items", []):
        name = item["metadata"]["name"]
        if name not in res:
            continue
        st = item.get("status", {})
        res[name]["cur"] = st.get("currentReplicas", "")
        res[name]["des"] = st.get("desiredReplicas", "")
        # autoscaling/v2: status.currentMetrics[].resource.current.averageUtilization
        cpu = ""
        for m in st.get("currentMetrics", []) or []:
            r = m.get("resource") or {}
            if r.get("name") == "cpu":
                cpu = (r.get("current") or {}).get("averageUtilization", "")
        res[name]["cpu"] = cpu
    return res


def main():
    header = ["epoch", "iso"]
    for s in SERVICES:
        short = s.replace("-service", "")
        header += [f"{short}_ready", f"{short}_desired", f"{short}_pods",
                   f"{short}_cpu_m", f"{short}_mem_mi",
                   f"{short}_hpa_cur", f"{short}_hpa_des", f"{short}_hpa_cpu"]
    header += ["total_pods", "total_cpu_m"]

    with open(OUT, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(header)
        f.flush()
        while _running:
            now = time.time()
            top = top_pods()
            dep = deploy_state()
            hpa = hpa_state()
            row = [round(now, 1), time.strftime("%H:%M:%S", time.localtime(now))]
            total_pods = total_cpu = 0
            for s in SERVICES:
                row += [dep[s]["ready"], dep[s]["desired"], top[s]["pods"],
                        top[s]["cpu_m"], top[s]["mem_mi"],
                        hpa[s]["cur"], hpa[s]["des"], hpa[s]["cpu"]]
                total_pods += top[s]["pods"]
                total_cpu += top[s]["cpu_m"]
            row += [total_pods, total_cpu]
            w.writerow(row)
            f.flush()
            # dormir en tramos cortos para reaccionar rápido a la señal de parada
            slept = 0.0
            while _running and slept < INTERVAL:
                time.sleep(0.2)
                slept += 0.2


if __name__ == "__main__":
    main()
