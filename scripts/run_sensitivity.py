"""Formal study E3: one-factor-at-a-time sensitivity (report Table 7).

Baseline: peak load 0.90, paid share 0.3, mean patience 30 s, service scale 1.0.
New levels run here (patience and peak load 1.08 come from run_formal.py):
  peak load 0.80 and 1.00   -> demand multiplier 0.8/0.9 and 1.0/0.9
  paid share 0.1 and 0.5
  service-time scale 0.75 and 1.25
Same search seeds as run_formal.py (base_seed = 2000), so every scenario shares
the baseline's random numbers (CRN across scenarios as well as policies).

Output: results/formal/e3_raw.csv, e3_summary.csv, e3_kstar.csv (k* per scenario and tau,
including the baseline and peak-load 1.08 rows from run_formal.py), i.e. the decision map.

Run (after run_formal.py): python scripts/run_sensitivity.py
"""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from formal_common import ROOT, TAUS, SEARCH_SEED, run, summarize_raw, feasibility, kstar  # noqa: E402

OUT = ROOT / "results" / "formal"

if __name__ == "__main__":
    scen = {
        "load0.80": dict(demand=0.8 / 0.9),
        "load1.00": dict(demand=1.0 / 0.9),
        "paid0.1": dict(paid_share=0.1),
        "paid0.5": dict(paid_share=0.5),
        "svc0.75": dict(service_scale=0.75),
        "svc1.25": dict(service_scale=1.25),
    }
    print("E3 runs")
    raw = run(scen, SEARCH_SEED, out_csv=OUT / "e3_raw.csv")
    summarize_raw(raw).to_csv(OUT / "e3_summary.csv", index=False)

    # Decision map: add baseline and load-1.08 rows from E1
    e1 = pd.read_csv(OUT / "e1_raw.csv")
    both = pd.concat([raw, e1[e1.scenario.isin(["d1.0_p30", "d1.2_p30"])]], ignore_index=True)
    names = {"d1.0_p30": "baseline", "d1.2_p30": "load1.08"}
    rows = []
    for s in ["load0.80", "d1.0_p30", "load1.00", "d1.2_p30", "paid0.1", "paid0.5", "svc0.75", "svc1.25"]:
        f = feasibility(both, s)
        d = {"scenario": names.get(s, s)}
        for t in TAUS:
            d[f"kstar_{t:g}s"] = kstar(f, t)
        base = f[f.k == 0].iloc[0]
        d["priority_paid_p95"] = base.paid_p95_wait
        d["priority_free_abandon"] = base.free_abandon_rate
        rows.append(d)
    dm = pd.DataFrame(rows)
    dm.to_csv(OUT / "e3_kstar.csv", index=False)
    print(dm.to_string(index=False))
