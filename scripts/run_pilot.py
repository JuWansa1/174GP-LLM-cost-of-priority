"""Pilot experiment (small, to size the formal study; results are labeled PILOT).

Design
- c = 10 servers, paid share q = 0.3, peak-hour offered load 0.9, 24 h + drain.
- Policies: FCFS, strict priority, reservation k = 1, 2, 3, 5, 8.
- Mean free patience: 5, 15, 30, 60 s (exponential).
- Demand multiplier 1.0 (all patience levels) and 1.2 (patience 30 s only).
- 10 replications. Pilot seeds (base_seed = 1000) are separate from the formal study.
- Common random numbers: within a replication every policy sees the same workload.
- Two observation windows: whole day, and the peak hour (arrivals 14:00-15:00).

Run: python scripts/run_pilot.py  -> results/pilot/pilot_raw.csv, pilot_summary.csv
"""
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from workload import generate_day, load_request_pool, load_hourly_profile  # noqa: E402
from simulator import simulate  # noqa: E402
from metrics import summarize, ci95  # noqa: E402

OUT = ROOT / "results" / "pilot"
OUT.mkdir(parents=True, exist_ok=True)

C, Q, RHO, REPS, BASE_SEED = 10, 0.3, 0.9, 10, 1000
POLICIES = [("fcfs", 0), ("priority", 0)] + [("reserve", k) for k in (1, 2, 3, 5, 8)]
SCENARIOS = [(1.0, th) for th in (5, 15, 30, 60)] + [(1.2, 30)]
WINDOWS = {"day": None, "peak_hour": (14 * 3600, 15 * 3600)}

pool, profile = load_request_pool(), load_hourly_profile()
rows = []
t_start = time.time()
for demand, theta in SCENARIOS:
    for r in range(REPS):
        wl = generate_day(r, base_seed=BASE_SEED, c=C, rho_peak=RHO, paid_share=Q,
                          mean_patience=theta, demand_multiplier=demand,
                          pool=pool, profile=profile)
        for pol, k in POLICIES:
            out = simulate(wl["arrival"], wl["service"], wl["is_paid"], wl["patience"], C, pol, k)
            for wname, win in WINDOWS.items():
                s = summarize(wl, out, C, k, window=win)
                s.update(demand=demand, mean_patience=theta, rep=r, policy=pol, k=k,
                         label=pol if pol != "reserve" else f"reserve_k{k}", window=wname)
                rows.append(s)
    print(f"demand={demand} patience={theta} done, {time.time() - t_start:.0f}s")

raw = pd.DataFrame(rows)
raw.to_csv(OUT / "pilot_raw.csv", index=False)

metrics = ["paid_mean_wait", "paid_p95_wait", "paid_viol_1s", "paid_viol_2s", "paid_viol_5s",
           "free_mean_wait_served", "free_p95_wait_served", "free_abandon_rate",
           "free_mean_wait_before_abandon", "util_overall", "util_reserved"]
summ = []
for key, g in raw.groupby(["window", "demand", "mean_patience", "label", "k"], sort=False):
    d = dict(zip(["window", "demand", "mean_patience", "label", "k"], key))
    for m in metrics:
        mean, hw, n = ci95(g[m])
        d[m] = mean
        d[m + "_hw"] = hw
    summ.append(d)
summ = pd.DataFrame(summ)
summ.to_csv(OUT / "pilot_summary.csv", index=False)
print(f"total {time.time() - t_start:.0f}s")
