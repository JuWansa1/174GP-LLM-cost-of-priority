"""Pilot of the reservation search (RQ2): every k = 0..10, two demand levels.

Same pilot seeds as run_pilot.py (base_seed = 1000), 10 replications, mean patience 30 s.
Paid SLA thresholds tau = 0.25, 0.5, 1, 2 s, evaluated on the peak-hour cohort.

Run: python scripts/run_pilot_k.py -> results/pilot/pilot_k_raw.csv, pilot_k_feasibility.csv
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t as t_dist

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from workload import generate_day, load_request_pool, load_hourly_profile  # noqa: E402
from simulator import simulate  # noqa: E402
from metrics import summarize, ci95  # noqa: E402

OUT = ROOT / "results" / "pilot"
C, REPS, BASE_SEED, THETA = 10, 10, 1000, 30.0
TAUS = (0.25, 0.5, 1.0, 2.0)
PEAK = (14 * 3600, 15 * 3600)

pool, profile = load_request_pool(), load_hourly_profile()
rows = []
for demand in (1.0, 1.2):
    for r in range(REPS):
        wl = generate_day(r, base_seed=BASE_SEED, c=C, mean_patience=THETA,
                          demand_multiplier=demand, pool=pool, profile=profile)
        for k in range(C + 1):
            out = simulate(wl["arrival"], wl["service"], wl["is_paid"], wl["patience"], C, "reserve", k)
            s = summarize(wl, out, C, k, taus=TAUS, window=PEAK)
            s.update(demand=demand, rep=r, k=k)
            rows.append(s)
    print("demand", demand, "done")
raw = pd.DataFrame(rows)
raw.to_csv(OUT / "pilot_k_raw.csv", index=False)

feas = []
for (demand, k), g in raw.groupby(["demand", "k"]):
    d = {"demand": demand, "k": k}
    for m in ["paid_p95_wait", "free_mean_wait_served", "free_abandon_rate", "util_overall",
              "util_reserved"] + [f"paid_viol_{t:g}s" for t in TAUS]:
        mean, hw, n = ci95(g[m])
        d[m] = mean
        d[m + "_hw"] = hw
    for t in TAUS:
        m = f"paid_viol_{t:g}s"
        x = g[m].values
        # one-sided 95% upper confidence bound on the violation share
        ucb = x.mean() + t_dist.ppf(0.95, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))
        d[f"ucb_viol_{t:g}s"] = ucb
        d[f"feasible_{t:g}s"] = bool(ucb <= 0.05)
    feas.append(d)
feas = pd.DataFrame(feas)
feas.to_csv(OUT / "pilot_k_feasibility.csv", index=False)
for demand, g in feas.groupby("demand"):
    print(f"\ndemand {demand}")
    print(g[["k", "paid_p95_wait", "free_abandon_rate", "util_overall"] +
            [f"ucb_viol_{t:g}s" for t in TAUS]].round(4).to_string(index=False))
    for t in TAUS:
        ok = g[g[f"feasible_{t:g}s"]]
        print(f"  tau={t}s: smallest feasible k = {int(ok.k.min()) if len(ok) else 'none'}")
