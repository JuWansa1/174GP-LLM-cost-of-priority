"""Shared helpers for the formal study (run_formal.py, run_sensitivity.py).

Every task = one (scenario, replication). Within a task every policy sees the same
workload (common random numbers). Tasks run in parallel across CPU cores.
"""
import os
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t as t_dist

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from workload import generate_day, load_request_pool, load_hourly_profile  # noqa: E402
from simulator import simulate  # noqa: E402
from metrics import summarize, ci95  # noqa: E402

C = 10
RHO = 0.9                      # baseline peak-hour offered load
TAUS = (0.25, 0.5, 1.0, 2.0)   # paid SLA targets (s)
SLA_SHARE = 0.05               # at most 5% of paid requests may exceed tau
WINDOWS = {"day": None, "peak_hour": (14 * 3600, 15 * 3600)}

# Seeds: pilot used 1000. Formal search uses 2000, independent validation uses 3000.
SEARCH_SEED = 2000
VALID_SEED = 3000
REPS = 40

ALL_POLICIES = [("fcfs", 0)] + [("reserve", k) for k in range(C + 1)]   # reserve k=0 == strict priority

BASELINE = dict(demand=1.0, mean_patience=30.0, paid_share=0.3, service_scale=1.0)


def label(pol, k):
    if pol == "fcfs":
        return "fcfs"
    return "priority" if k == 0 else f"reserve_k{k}"


_POOL = _PROFILE = None


def _init():
    global _POOL, _PROFILE
    _POOL, _PROFILE = load_request_pool(), load_hourly_profile()


def _task(args):
    scen_name, params, rep, base_seed, policies = args
    wl = generate_day(rep, base_seed=base_seed, c=C, rho_peak=RHO,
                      paid_share=params["paid_share"], mean_patience=params["mean_patience"],
                      service_scale=params["service_scale"], demand_multiplier=params["demand"],
                      pool=_POOL, profile=_PROFILE)
    rows = []
    for pol, k in policies:
        out = simulate(wl["arrival"], wl["service"], wl["is_paid"], wl["patience"], C, pol, k)
        for wname, win in WINDOWS.items():
            s = summarize(wl, out, C, k, taus=TAUS, window=win)
            s.update(scenario=scen_name, rep=rep, seed=base_seed, policy=pol, k=k,
                     label=label(pol, k), window=wname, **params)
            rows.append(s)
    return rows


def run(scenarios, base_seed, reps=REPS, policies=ALL_POLICIES, out_csv=None, workers=None):
    """scenarios: dict name -> params (keys of BASELINE). Returns a raw DataFrame."""
    workers = workers or os.cpu_count()
    tasks = [(name, {**BASELINE, **p}, r, base_seed, policies)
             for name, p in scenarios.items() for r in range(reps)]
    rows, t0 = [], time.time()
    with Pool(workers, initializer=_init) as pool:
        for i, res in enumerate(pool.imap_unordered(_task, tasks), 1):
            rows.extend(res)
            if i % 20 == 0 or i == len(tasks):
                print(f"  {i}/{len(tasks)} tasks, {time.time() - t0:.0f}s", flush=True)
                if out_csv is not None:
                    pd.DataFrame(rows).to_csv(out_csv, index=False)   # checkpoint
    raw = pd.DataFrame(rows).sort_values(["scenario", "label", "rep", "window"]).reset_index(drop=True)
    if out_csv is not None:
        raw.to_csv(out_csv, index=False)
    return raw


METRICS = ["paid_mean_wait", "paid_p95_wait", "paid_p99_wait", "free_mean_wait_served",
           "free_p95_wait_served", "free_abandon_rate", "free_mean_wait_before_abandon",
           "util_overall", "util_reserved"] + [f"paid_viol_{t:g}s" for t in TAUS]


def summarize_raw(raw, keys=("scenario", "window", "label", "k")):
    out = []
    for key, g in raw.groupby(list(keys), sort=False):
        d = dict(zip(keys, key))
        for col in BASELINE:
            d[col] = g[col].iloc[0]
        d["n_reps"] = g["rep"].nunique()
        for m in METRICS:
            if m in g:
                mean, hw, _ = ci95(g[m])
                d[m], d[m + "_hw"] = mean, hw
        out.append(d)
    return pd.DataFrame(out)


def ucb(x, level=0.95):
    """One-sided upper confidence bound on a mean across replications."""
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    return x.mean() + t_dist.ppf(level, len(x) - 1) * x.std(ddof=1) / np.sqrt(len(x))


def feasibility(raw, scenario):
    """Per k: UCB of the paid violation share (peak-hour cohort) for each tau."""
    g0 = raw[(raw.scenario == scenario) & (raw.window == "peak_hour") & (raw.policy == "reserve")]
    rows = []
    for k, g in g0.groupby("k"):
        d = {"scenario": scenario, "k": int(k),
             "paid_p95_wait": g.paid_p95_wait.mean(), "free_abandon_rate": g.free_abandon_rate.mean(),
             "util_overall": g.util_overall.mean(), "util_reserved": g.util_reserved.mean()}
        for t in TAUS:
            m = f"paid_viol_{t:g}s"
            d[f"mean_viol_{t:g}s"] = g[m].mean()
            d[f"ucb_viol_{t:g}s"] = ucb(g[m])
            d[f"feasible_{t:g}s"] = bool(d[f"ucb_viol_{t:g}s"] <= SLA_SHARE)
        rows.append(d)
    return pd.DataFrame(rows).sort_values("k").reset_index(drop=True)


def kstar(feas, tau):
    ok = feas[feas[f"feasible_{tau:g}s"]]
    return int(ok.k.min()) if len(ok) else None
