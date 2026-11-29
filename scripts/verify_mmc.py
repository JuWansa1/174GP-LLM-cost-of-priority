"""Verification: configure the simulator as a standard M/M/c queue and compare with
the Erlang-C formulas (Lectures 6-7).

Setup: one class, constant Poisson arrivals, exponential service, no abandonment,
c = 10, E[S] = 1.833 s (the workload's mean service time), FCFS.
This is a steady-state comparison, so each replication discards a warm-up of the
first 10% of customers, then averages over the rest. 10 independent replications.

Run: python scripts/verify_mmc.py   -> results/verification/mmc_verification.csv
"""
import sys
from math import factorial, log
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from simulator import simulate  # noqa: E402
from metrics import ci95  # noqa: E402

OUT = ROOT / "results" / "verification"
OUT.mkdir(parents=True, exist_ok=True)

C, ES = 10, 1.833
MU = 1 / ES
N_CUST, WARMUP, REPS = 200_000, 20_000, 30


def erlang_c(c, lam, mu):
    a = lam / mu
    rho = a / c
    tail = a ** c / factorial(c) / (1 - rho)
    pw = tail / (sum(a ** j / factorial(j) for j in range(c)) + tail)
    wq = pw / (c * mu - lam)
    p95 = max(0.0, log(pw / 0.05) / (c * mu - lam)) if pw > 0.05 else 0.0
    return pw, wq, p95


rows = []
for rho in [0.3, 0.5, 0.7, 0.9, 0.95]:
    lam = rho * C * MU
    pw_th, wq_th, p95_th = erlang_c(C, lam, MU)
    est = {"pwait": [], "wq": [], "p95": [], "util": []}
    for r in range(REPS):
        rng = np.random.default_rng([2026, int(rho * 100), r])
        arr = np.cumsum(-np.log(1 - rng.random(N_CUST)) / lam)       # inversion (L5)
        svc = -np.log(1 - rng.random(N_CUST)) / MU
        zeros = np.zeros(N_CUST, dtype=int)
        out = simulate(arr, svc, zeros, np.full(N_CUST, np.inf), C, "fcfs")
        w = (out["start"] - arr)[WARMUP:]
        est["pwait"].append(np.mean(w > 1e-12))
        est["wq"].append(w.mean())
        est["p95"].append(np.quantile(w, 0.95))
        t0, t1 = arr[WARMUP], arr[-1]
        busy = np.clip(np.minimum(out["finish"], t1) - np.maximum(out["start"], t0), 0, None).sum()
        est["util"].append(busy / (C * (t1 - t0)))
    for name, th in [("P(wait>0)", pw_th), ("mean Wq (s)", wq_th), ("p95 Wq (s)", p95_th),
                     ("utilization", rho)]:
        key = {"P(wait>0)": "pwait", "mean Wq (s)": "wq", "p95 Wq (s)": "p95", "utilization": "util"}[name]
        m, h, n = ci95(est[key])
        rows.append({"rho": rho, "metric": name, "theory": th, "sim_mean": m, "ci_half_width": h,
                     "theory_in_ci": abs(m - th) <= h, "rel_error": (m - th) / th if th else np.nan})
    print(f"rho={rho} done")

df = pd.DataFrame(rows)
df.to_csv(OUT / "mmc_verification.csv", index=False)
print(df.round(4).to_string(index=False))
