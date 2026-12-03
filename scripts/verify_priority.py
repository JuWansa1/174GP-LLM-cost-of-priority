"""Verification of the priority logic: two-class M/M/c with non-preemptive priority.

verify_mmc.py checks FCFS only. This script checks the "priority" policy against the
exact closed form for an M/M/c queue with non-preemptive priority and equal exponential
service rates (Cobham's formula):

    Wq_k = P(wait) / (c * mu) / ((1 - sigma_{k-1}) * (1 - sigma_k))

where P(wait) is the Erlang-C probability for the total load and sigma_k is the load
of classes 1..k (sigma_0 = 0). Class 1 = paid (share q), class 2 = free.

It also reports the conservation-law ratio: with no abandonment, switching from FCFS
to priority moves waiting from paid to free at the rate q / (1 - q) free-seconds per
paid-second (work-conserving policies, identical service distributions).

Run: python scripts/verify_priority.py -> results/verification/priority_verification.csv
"""
import sys
from math import factorial
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from simulator import simulate  # noqa: E402
from metrics import ci95  # noqa: E402

OUT = ROOT / "results" / "verification"
OUT.mkdir(parents=True, exist_ok=True)

C, ES, Q = 10, 1.833, 0.3
MU = 1 / ES
N_CUST, WARMUP, REPS = 200_000, 20_000, 30


def erlang_c_pwait(c, lam, mu):
    a = lam / mu
    tail = a ** c / factorial(c) / (1 - a / c)
    return tail / (sum(a ** j / factorial(j) for j in range(c)) + tail)


rows = []
for rho in [0.5, 0.7, 0.9, 0.95]:
    lam = rho * C * MU
    pw = erlang_c_pwait(C, lam, MU)
    s1 = Q * rho
    theory = {"paid": pw / (C * MU) / (1 - s1),
              "free": pw / (C * MU) / ((1 - s1) * (1 - rho)),
              "fcfs_all": pw / (C * MU - lam)}
    est = {"paid": [], "free": [], "ratio": []}
    for r in range(REPS):
        rng = np.random.default_rng([2027, int(rho * 100), r])
        arr = np.cumsum(-np.log(1 - rng.random(N_CUST)) / lam)
        svc = -np.log(1 - rng.random(N_CUST)) / MU
        paid = (rng.random(N_CUST) < Q).astype(np.int8)
        no_ab = np.full(N_CUST, np.inf)
        w_pr = simulate(arr, svc, paid, no_ab, C, "priority")["start"] - arr
        w_fc = simulate(arr, svc, paid, no_ab, C, "fcfs")["start"] - arr     # CRN
        p, f = paid[WARMUP:] == 1, paid[WARMUP:] == 0
        wp, wf, w0 = w_pr[WARMUP:], w_pr[WARMUP:], w_fc[WARMUP:]
        est["paid"].append(wp[p].mean())
        est["free"].append(wf[f].mean())
        est["ratio"].append((wf[f].mean() - w0[f].mean()) / (w0[p].mean() - wp[p].mean()))
    for cls in ("paid", "free"):
        m, h, n = ci95(est[cls])
        rows.append({"rho": rho, "metric": f"{cls} mean Wq (s)", "theory": theory[cls],
                     "sim_mean": m, "ci_half_width": h, "theory_in_ci": abs(m - theory[cls]) <= h})
    m, h, n = ci95(est["ratio"])
    rows.append({"rho": rho, "metric": "conservation ratio", "theory": Q / (1 - Q),
                 "sim_mean": m, "ci_half_width": h, "theory_in_ci": abs(m - Q / (1 - Q)) <= h})
    print(f"rho={rho} done")

df = pd.DataFrame(rows)
df.to_csv(OUT / "priority_verification.csv", index=False)
print(df.round(4).to_string(index=False))
