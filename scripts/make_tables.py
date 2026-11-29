"""Write LaTeX tables for the report directly from saved results (no hand-typed numbers).

Run: python scripts/make_tables.py  -> report/tables/*.tex
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "report" / "tables"
T.mkdir(parents=True, exist_ok=True)


def pm(m, h, d=2, scale=1.0):
    if pd.isna(m):
        return "--"
    if pd.isna(h):
        return f"{m * scale:.{d}f}"
    return f"{m * scale:.{d}f} $\\pm$ {h * scale:.{d}f}"


# ---- Verification (Appendix B)
v = pd.read_csv(ROOT / "results" / "verification" / "mmc_verification.csv")
lines = [r"\begin{tabular}{llrrc}", r"\toprule",
         r"$\rho$ & Metric & Erlang-C & Simulation (95\% CI) & In CI \\", r"\midrule"]
for _, r in v.iterrows():
    d = 4
    lines.append(f"{r.rho:.2f} & {r.metric} & {r.theory:.{d}f} & {pm(r.sim_mean, r.ci_half_width, d)} & "
                 f"{'yes' if r.theory_in_ci else 'no'} \\\\")
lines += [r"\bottomrule", r"\end{tabular}"]
(T / "verification_full.tex").write_text("\n".join(lines))

# ---- Table 5.1: baseline policy comparison, peak hour, patience 30
s = pd.read_csv(ROOT / "results" / "pilot" / "pilot_summary.csv")
b = s[(s.window == "peak_hour") & (s.demand == 1.0) & (s.mean_patience == 30)].set_index("label")
cols = [("fcfs", "FCFS"), ("priority", "Priority"), ("reserve_k2", "Res.\\ $k=2$"), ("reserve_k5", "Res.\\ $k=5$")]
rows = [("Paid mean wait (s)", "paid_mean_wait", 2, 1),
        ("Paid 95th-pct.\\ wait (s)", "paid_p95_wait", 2, 1),
        ("Paid share waiting $>1$ s (\\%)", "paid_viol_1s", 1, 100),
        ("Free mean wait, served (s)", "free_mean_wait_served", 2, 1),
        ("Free 95th-pct.\\ wait, served (s)", "free_p95_wait_served", 2, 1),
        ("Free abandonment (\\%)", "free_abandon_rate", 1, 100),
        ("Utilization, all servers (\\%)", "util_overall", 1, 100)]
lines = [r"\begin{tabular}{l" + "r" * len(cols) + "}", r"\toprule",
         "Metric & " + " & ".join(c[1] for c in cols) + r" \\", r"\midrule"]
for name, m, d, sc in rows:
    lines.append(name + " & " + " & ".join(pm(b.loc[c, m], b.loc[c, m + "_hw"], d, sc) for c, _ in cols) + r" \\")
f = b.loc["fcfs"]
cost = []
for c, _ in cols[1:]:
    p = b.loc[c]
    cost.append(f"{(p.free_mean_wait_served - f.free_mean_wait_served) / (f.paid_mean_wait - p.paid_mean_wait):.2f}")
lines.append(r"Cost of priority $C$ (free s per paid s) & -- & " + " & ".join(cost) + r" \\")
lines += [r"\bottomrule", r"\end{tabular}"]
(T / "policy_comparison.tex").write_text("\n".join(lines))

# ---- Table 6.x: smallest feasible k by tau and demand, with free cost at k*
fk = pd.read_csv(ROOT / "results" / "pilot" / "pilot_k_feasibility.csv")
lines = [r"\begin{tabular}{rrrrrr}", r"\toprule",
         r"Demand & Peak load & $\tau$ (s) & $k^*$ & Free abandonment at $k^*$ (\%) & Utilization at $k^*$ (\%) \\",
         r"\midrule"]
for dem in (1.0, 1.2):
    d = fk[fk.demand == dem]
    for tau in (0.25, 0.5, 1.0, 2.0):
        ok = d[d[f"feasible_{tau:g}s"]]
        if len(ok):
            r = ok.sort_values("k").iloc[0]
            lines.append(f"$\\times${dem:g} & {0.9 * dem:.2f} & {tau:g} & {int(r.k)} & "
                         f"{pm(r.free_abandon_rate, r.free_abandon_rate_hw, 1, 100)} & "
                         f"{pm(r.util_overall, r.util_overall_hw, 1, 100)} \\\\")
        else:
            lines.append(f"$\\times${dem:g} & {0.9 * dem:.2f} & {tau:g} & none & -- & -- \\\\")
    if dem == 1.0:
        lines.append(r"\midrule")
lines += [r"\bottomrule", r"\end{tabular}"]
(T / "sla_kstar.tex").write_text("\n".join(lines))

# ---- Appendix: full k table, demand 1.0
d = fk[fk.demand == 1.0]
lines = [r"\begin{tabular}{rrrrrrr}", r"\toprule",
         r"$k$ & Paid p95 (s) & UCB $P(W>0.5)$ & UCB $P(W>1)$ & Free mean wait (s) & Free aband.\ (\%) & Util.\ (\%) \\",
         r"\midrule"]
for _, r in d.iterrows():
    lines.append(f"{int(r.k)} & {pm(r.paid_p95_wait, r.paid_p95_wait_hw, 2)} & {r['ucb_viol_0.5s'] * 100:.1f}\\% & "
                 f"{r['ucb_viol_1s'] * 100:.1f}\\% & {pm(r.free_mean_wait_served, r.free_mean_wait_served_hw, 2)} & "
                 f"{pm(r.free_abandon_rate, r.free_abandon_rate_hw, 1, 100)} & {pm(r.util_overall, r.util_overall_hw, 1, 100)} \\\\")
lines += [r"\bottomrule", r"\end{tabular}"]
(T / "k_table_demand1.tex").write_text("\n".join(lines))
print("tables:", sorted(p.name for p in T.glob("*.tex")))
