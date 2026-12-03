"""Formal study E1 + E2 (replaces the pilot numbers in the report).

E1  Policy comparison. FCFS and priority with k = 0..10 reserved servers (k = 0 is strict
    priority), mean free patience 5/15/30/60 s at baseline demand, plus 30 s at 20% higher
    demand (peak load 1.08). 40 replications, search seeds (base_seed = 2000), CRN across
    policies within a replication.

E2  Reservation search + independent validation, mean patience 30 s, both demand levels.
    k* = smallest k whose one-sided 95% upper confidence bound on the share of peak-hour paid
    requests waiting longer than tau is at most 5%. Each k* is then re-run on 40 NEW
    replications (base_seed = 3000). If it fails there, the next k is tried, and so on.

Run: python scripts/run_formal.py
  -> results/formal/e1_raw.csv, e1_summary.csv, e2_search_feasibility.csv,
     e2_validation_raw.csv, e2_kstar.csv
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from formal_common import (ROOT, TAUS, C, SEARCH_SEED, VALID_SEED, run, summarize_raw,  # noqa: E402
                           feasibility, kstar, ucb, SLA_SHARE)

OUT = ROOT / "results" / "formal"
OUT.mkdir(parents=True, exist_ok=True)

if __name__ == "__main__":
    scen = {f"d1.0_p{th}": dict(demand=1.0, mean_patience=float(th)) for th in (5, 15, 30, 60)}
    scen["d1.2_p30"] = dict(demand=1.2, mean_patience=30.0)

    print("E1/E2 search runs")
    raw = run(scen, SEARCH_SEED, out_csv=OUT / "e1_raw.csv")
    summarize_raw(raw).to_csv(OUT / "e1_summary.csv", index=False)

    # ---- E2: search ----
    feas_all, plan = [], []
    for s in ("d1.0_p30", "d1.2_p30"):
        f = feasibility(raw, s)
        feas_all.append(f)
        for t in TAUS:
            plan.append({"scenario": s, "tau": t, "k_search": kstar(f, t)})
    pd.concat(feas_all).to_csv(OUT / "e2_search_feasibility.csv", index=False)

    # ---- E2: independent validation on new seeds ----
    print("E2 validation runs")
    val_rows, cache = [], {}

    def validate(s, k):
        if (s, k) not in cache:
            r = run({s: scen[s]}, VALID_SEED, policies=[("reserve", k)])
            cache[(s, k)] = r
            val_rows.append(r)
        g = cache[(s, k)]
        return g[g.window == "peak_hour"]

    results = []
    for p in plan:
        s, t, k = p["scenario"], p["tau"], p["k_search"]
        res = dict(p, k_validated=None, ucb_validation=None, n_extra_steps=0)
        while k is not None and k <= C:
            g = validate(s, k)
            u = ucb(g[f"paid_viol_{t:g}s"])
            if u <= SLA_SHARE:
                res.update(k_validated=k, ucb_validation=u)
                break
            res["n_extra_steps"] += 1
            k += 1
        results.append(res)
        print(f"  {s} tau={t}: search k*={p['k_search']}, validated k*={res['k_validated']}")
    pd.concat(val_rows).to_csv(OUT / "e2_validation_raw.csv", index=False)
    pd.DataFrame(results).to_csv(OUT / "e2_kstar.csv", index=False)
    print(pd.DataFrame(results).to_string(index=False))
