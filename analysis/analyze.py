#!/usr/bin/env python3
"""Analiza los resultados de las pruebas de carga y genera tablas + gráficos.

Lee:
  results/jtl/<scenario>_<profile>_run<N>.jtl      (salida de JMeter)
  results/raw/<scenario>_<profile>_run<N>_pods.csv (muestreo del cluster)
  results/raw/<scenario>_<profile>_run<N>_meta.json

Produce:
  results/tables/per_run.csv      métricas por corrida
  results/tables/summary.csv      agregado (media ± desvío) por escenario+perfil
  results/tables/comparison.md    tabla comparativa fijo vs HPA
  results/charts/<profile>_<scenario>_timeline.png
  results/charts/comparison_<metric>.png
"""
import glob
import json
import os
import re

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(REPO, "results")
JTL_DIR = os.path.join(RESULTS, "jtl")
RAW_DIR = os.path.join(RESULTS, "raw")
TABLES = os.path.join(RESULTS, "tables")
CHARTS = os.path.join(RESULTS, "charts")

SCENARIOS = ["fixed", "hpa"]
PROFILES = ["low_steady", "ramp_up", "spikes"]
BASELINE_PODS = 6  # 2 réplicas x 3 servicios

NAME_RE = re.compile(r"(?P<scenario>fixed|hpa)_(?P<profile>low_steady|ramp_up|spikes)_run(?P<run>\d+)")


def discover():
    runs = []
    for jtl in sorted(glob.glob(os.path.join(JTL_DIR, "*.jtl"))):
        base = os.path.basename(jtl)[:-4]
        m = NAME_RE.match(base)
        if not m:
            continue
        runs.append({
            "scenario": m["scenario"],
            "profile": m["profile"],
            "run": int(m["run"]),
            "tag": base,
            "jtl": jtl,
            "pods": os.path.join(RAW_DIR, f"{base}_pods.csv"),
            "meta": os.path.join(RAW_DIR, f"{base}_meta.json"),
        })
    return runs


def parse_jtl(path):
    df = pd.read_csv(path)
    df = df[pd.to_numeric(df["timeStamp"], errors="coerce").notna()]
    df["timeStamp"] = df["timeStamp"].astype(np.int64)
    df["elapsed"] = pd.to_numeric(df["elapsed"], errors="coerce")
    df["success"] = df["success"].astype(str).str.lower() == "true"
    return df


def run_metrics(df):
    n = len(df)
    if n == 0:
        return None
    dur_s = (df["timeStamp"].max() - df["timeStamp"].min()) / 1000.0
    dur_s = dur_s if dur_s > 0 else 1.0
    errors = int((~df["success"]).sum())
    return {
        "samples": n,
        "throughput_rps": n / dur_s,
        "avg_ms": df["elapsed"].mean(),
        "p95_ms": np.percentile(df["elapsed"], 95),
        "p99_ms": np.percentile(df["elapsed"], 99),
        "error_pct": 100.0 * errors / n,
        "duration_s": dur_s,
    }


def parse_pods(path):
    if not os.path.exists(path):
        return None
    pdf = pd.read_csv(path)
    # "Pods activos" = suma de réplicas ready de los Deployments (autoritativo).
    # total_pods (de `kubectl top`) subestima durante el ramp porque las métricas
    # de un pod nuevo tardan ~15s en aparecer.
    ready_cols = [c for c in pdf.columns if c.endswith("_ready")]
    pdf["pods_active"] = pdf[ready_cols].sum(axis=1) if ready_cols else 0
    return pdf


def pods_metrics(pdf, t0):
    if pdf is None or pdf.empty:
        return {}
    out = {
        "max_pods": int(pdf["pods_active"].max()),
        "avg_cpu_m": float(pdf["total_cpu_m"].mean()),
        "max_cpu_m": int(pdf["total_cpu_m"].max()),
    }
    mem_cols = [c for c in pdf.columns if c.endswith("_mem_mi")]
    if mem_cols:
        out["avg_mem_mi"] = float(pdf[mem_cols].sum(axis=1).mean())
        out["max_mem_mi"] = int(pdf[mem_cols].sum(axis=1).max())
    # tiempo de reacción del HPA: primer instante en que la suma de réplicas
    # deseadas supera el baseline (6), relativo al inicio de la carga (t0).
    des_cols = [c for c in pdf.columns if c.endswith("_desired")]
    react = np.nan
    if des_cols and t0:
        desired_sum = pdf[des_cols].sum(axis=1)
        scaled = pdf[desired_sum > BASELINE_PODS]
        if not scaled.empty:
            react = float(scaled["epoch"].iloc[0] - t0)
            react = max(react, 0.0)
    out["hpa_reaction_s"] = react
    return out


def load_meta(path):
    if os.path.exists(path):
        with open(path) as f:
            return json.load(f)
    return {}


# ---------------------------------------------------------------------------
# Gráficos
# ---------------------------------------------------------------------------
def timeline_chart(run, df, pdf, t0):
    """Carga (RPS) + p95 latencia + pods activos a lo largo del tiempo."""
    rel = (df["timeStamp"] - df["timeStamp"].min()) / 1000.0
    df = df.assign(rel=rel, bin=(rel // 5).astype(int) * 5)
    grp = df.groupby("bin")
    tput = grp.size() / 5.0
    p95 = grp["elapsed"].quantile(0.95)
    x = tput.index.values

    fig, (ax1, ax3) = plt.subplots(2, 1, figsize=(10, 7), sharex=True,
                                   gridspec_kw={"height_ratios": [2, 1]})
    ax1.plot(x, tput.values, color="tab:blue", label="Carga (req/s)")
    ax1.set_ylabel("Throughput (req/s)", color="tab:blue")
    ax1.tick_params(axis="y", labelcolor="tab:blue")
    ax2 = ax1.twinx()
    ax2.plot(p95.index.values, p95.values, color="tab:red", label="p95 latencia (ms)")
    ax2.set_ylabel("p95 latencia (ms)", color="tab:red")
    ax2.tick_params(axis="y", labelcolor="tab:red")
    ax1.set_title(f"{run['scenario'].upper()} / {run['profile']} — corrida {run['run']}")

    if pdf is not None and not pdf.empty and t0:
        prel = pdf["epoch"] - t0
        ax3.step(prel, pdf["pods_active"], where="post", color="tab:green")
        ax3.set_ylabel("Pods activos")
        ax3.set_ylim(bottom=0)
    ax3.set_xlabel("Tiempo desde inicio (s)")
    ax3.grid(True, alpha=0.3)
    ax1.grid(True, alpha=0.3)

    fig.tight_layout()
    out = os.path.join(CHARTS, f"{run['profile']}_{run['scenario']}_timeline.png")
    fig.savefig(out, dpi=110)
    plt.close(fig)
    return out


def comparison_charts(summary):
    """Barras agrupadas fijo vs HPA por perfil, para cada métrica."""
    metrics = [
        ("p95_ms", "p95 latencia (ms)"),
        ("throughput_rps", "Throughput (req/s)"),
        ("error_pct", "% errores"),
        ("max_pods", "Pods máx."),
        ("hpa_reaction_s", "Reacción HPA (s)"),
    ]
    outs = []
    profiles = [p for p in PROFILES if p in summary["profile"].values]
    x = np.arange(len(profiles))
    width = 0.35
    for key, label in metrics:
        if key not in summary.columns:
            continue
        fig, ax = plt.subplots(figsize=(8, 4.5))
        for i, scenario in enumerate(SCENARIOS):
            vals, errs = [], []
            for p in profiles:
                row = summary[(summary.scenario == scenario) & (summary.profile == p)]
                vals.append(row[key].values[0] if not row.empty else 0)
                ekey = key + "_std"
                errs.append(row[ekey].values[0] if (not row.empty and ekey in row) else 0)
            ax.bar(x + (i - 0.5) * width, vals, width, yerr=errs, capsize=3,
                   label="Fijo" if scenario == "fixed" else "HPA")
        ax.set_xticks(x)
        ax.set_xticklabels(profiles)
        ax.set_ylabel(label)
        ax.set_title(f"Fijo vs HPA — {label}")
        ax.legend()
        ax.grid(True, axis="y", alpha=0.3)
        fig.tight_layout()
        out = os.path.join(CHARTS, f"comparison_{key}.png")
        fig.savefig(out, dpi=110)
        plt.close(fig)
        outs.append(out)
    return outs


# ---------------------------------------------------------------------------
def main():
    os.makedirs(TABLES, exist_ok=True)
    os.makedirs(CHARTS, exist_ok=True)
    runs = discover()
    if not runs:
        print("No se encontraron resultados en results/jtl/. Corré primero las pruebas.")
        return

    rows = []
    for run in runs:
        df = parse_jtl(run["jtl"])
        rm = run_metrics(df)
        if rm is None:
            continue
        meta = load_meta(run["meta"])
        t0 = meta.get("load_start_epoch")
        pdf = parse_pods(run["pods"])
        pm = pods_metrics(pdf, t0)
        rows.append({"scenario": run["scenario"], "profile": run["profile"],
                     "run": run["run"], **rm, **pm})
        timeline_chart(run, df, pdf, t0)
        print(f"  procesado {run['tag']}")

    per_run = pd.DataFrame(rows)
    per_run.to_csv(os.path.join(TABLES, "per_run.csv"), index=False)

    # Agregado: media y desvío por escenario+perfil
    metric_cols = [c for c in per_run.columns if c not in ("scenario", "profile", "run")]
    agg = per_run.groupby(["scenario", "profile"])[metric_cols].agg(["mean", "std"])
    agg.columns = [f"{m}" if s == "mean" else f"{m}_std" for m, s in agg.columns]
    agg = agg.reset_index()
    agg.to_csv(os.path.join(TABLES, "summary.csv"), index=False)

    comparison_charts(agg)
    write_comparison_md(agg)
    print(f"\nListo. Tablas en {TABLES}, gráficos en {CHARTS}")


def write_comparison_md(agg):
    """Tabla Markdown comparativa fijo vs HPA por perfil."""
    metrics = [
        ("avg_ms", "Tiempo resp. promedio (ms)"),
        ("p95_ms", "Latencia p95 (ms)"),
        ("p99_ms", "Latencia p99 (ms)"),
        ("throughput_rps", "Throughput (req/s)"),
        ("error_pct", "% errores"),
        ("max_pods", "Pods máx."),
        ("avg_cpu_m", "CPU prom. (milicores)"),
        ("max_mem_mi", "Memoria máx. (Mi)"),
        ("hpa_reaction_s", "Reacción HPA (s)"),
    ]
    lines = ["# Comparación Fijo vs HPA\n"]
    profiles = [p for p in PROFILES if p in agg["profile"].values]
    for p in profiles:
        lines.append(f"\n## Perfil: {p}\n")
        lines.append("| Métrica | Fijo | HPA |")
        lines.append("|---|---|---|")
        fr = agg[(agg.scenario == "fixed") & (agg.profile == p)]
        hr = agg[(agg.scenario == "hpa") & (agg.profile == p)]

        def cell(row, key):
            if row.empty or key not in row or pd.isna(row[key].values[0]):
                return "—"
            mean = row[key].values[0]
            skey = key + "_std"
            std = row[skey].values[0] if skey in row and not pd.isna(row[skey].values[0]) else 0
            return f"{mean:.2f} ± {std:.2f}"

        for key, label in metrics:
            lines.append(f"| {label} | {cell(fr, key)} | {cell(hr, key)} |")
    out = os.path.join(TABLES, "comparison.md")
    with open(out, "w") as f:
        f.write("\n".join(lines) + "\n")
    return out


if __name__ == "__main__":
    main()
