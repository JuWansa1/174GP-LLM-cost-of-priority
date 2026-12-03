"""Figures and LaTeX tables for the formal study (run after run_formal.py and run_sensitivity.py).

Run: python scripts/make_formal_outputs.py
  -> figures/fig5_policy_comparison.png, fig6_frontier.png, fig7_reservation_curves.png,
     fig8_decision_map.png, report/tables/formal_*.tex (copies figures into report/figures)
"""
import shutil
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results" / "formal"
FIG = ROOT / "figures"
T = ROOT / "report" / "tables"
FIG.mkdir(exist_ok=True)
T.mkdir(parents=True, exist_ok=True)

BLUE, ORANGE, AQUA, VIOLET = "#257de0", "#f47230", "#00b894", "#6a4ce2"
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"
plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
    "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 11, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.spines.top": False,
    "axes.spines.right": False, "legend.frameon": False, "legend.labelcolor": INK2,
    "figure.dpi": 150, "axes.axisbelow": True, "savefig.bbox": "tight", "lines.linewidth": 2,
})
TAUS = (0.25, 0.5, 1.0, 2.0)


def pm(m, h, d=2, scale=1.0):
    if pd.isna(m):
        return "--"
    if pd.isna(h):
        return f"{m * scale:.{d}f}"
    return f"{m * scale:.{d}f} $\\pm$ {h * scale:.{d}f}"


s1 = pd.read_csv(R / "e1_summary.csv")
pk = s1[s1.window == "peak_hour"]
base = pk[pk.scenario == "d1.0_p30"].set_index("label")
N = int(base.n_reps.iloc[0])

# ---------------- Table: baseline policy comparison (peak hour, patience 30 s)
cols = [("fcfs", "FCFS"), ("priority", "Priority"), ("reserve_k2", "Res.\\ $k=2$"), ("reserve_k5", "Res.\\ $k=5$")]
rows = [("Paid mean wait (s)", "paid_mean_wait", 2, 1),
        ("Paid 95th-pct.\\ wait (s)", "paid_p95_wait", 2, 1),
        ("Paid share waiting $>1$ s (\\%)", "paid_viol_1s", 1, 100),
        ("Free mean wait, served (s)", "free_mean_wait_served", 2, 1),
        ("Free 95th-pct.\\ wait, served (s)", "free_p95_wait_served", 2, 1),
        ("Free abandonment (\\%)", "free_abandon_rate", 1, 100),
        ("Utilization, all servers (\\%)", "util_overall", 1, 100),
        ("Utilization, reserved servers (\\%)", "util_reserved", 1, 100)]
L = [r"\begin{tabular}{l" + "r" * len(cols) + "}", r"\toprule",
     "Metric & " + " & ".join(c[1] for c in cols) + r" \\", r"\midrule"]
for name, m, d, sc in rows:
    L.append(name + " & " + " & ".join(pm(base.loc[c, m], base.loc[c, m + "_hw"], d, sc) for c, _ in cols) + r" \\")
f = base.loc["fcfs"]
cost = [f"{(base.loc[c].free_mean_wait_served - f.free_mean_wait_served) / (f.paid_mean_wait - base.loc[c].paid_mean_wait):.2f}"
        for c, _ in cols[1:]]
L.append(r"Cost of priority $C$ (free s per paid s) & -- & " + " & ".join(cost) + r" \\")
L += [r"\bottomrule", r"\end{tabular}"]
(T / "formal_policy_comparison.tex").write_text("\n".join(L) + "\n")

# ---------------- Table: k* by tau and demand, search and independent validation
ks = pd.read_csv(R / "e2_kstar.csv")
fe = pd.read_csv(R / "e2_search_feasibility.csv")
L = [r"\begin{tabular}{rrrrrr}", r"\toprule",
     r"Peak load & $\tau$ (s) & $k^*$ (search) & $k^*$ (validated) & Free abandonment at $k^*$ (\%) & Utilization at $k^*$ (\%) \\",
     r"\midrule"]
for i, (scen, load) in enumerate([("d1.0_p30", 0.90), ("d1.2_p30", 1.08)]):
    for t in TAUS:
        r = ks[(ks.scenario == scen) & (ks.tau == t)].iloc[0]
        kv = r.k_validated
        if pd.isna(kv):
            L.append(f"{load:.2f} & {t:g} & {r.k_search if not pd.isna(r.k_search) else 'none'} & none & -- & -- \\\\")
            continue
        kv = int(kv)
        b = pk[(pk.scenario == scen) & (pk.k == kv) & (pk.label != "fcfs")].iloc[0]
        L.append(f"{load:.2f} & {t:g} & {int(r.k_search)} & {kv} & "
                 f"{pm(b.free_abandon_rate, b.free_abandon_rate_hw, 1, 100)} & {pm(b.util_overall, b.util_overall_hw, 1, 100)} \\\\")
    if i == 0:
        L.append(r"\midrule")
L += [r"\bottomrule", r"\end{tabular}"]
(T / "formal_sla_kstar.tex").write_text("\n".join(L) + "\n")

# ---------------- Appendix table: full k curve at baseline
d = pk[(pk.scenario == "d1.0_p30") & (pk.label != "fcfs")].sort_values("k")
fb = fe[fe.scenario == "d1.0_p30"].set_index("k")
L = [r"\begin{tabular}{rrrrrrr}", r"\toprule",
     r"$k$ & Paid p95 (s) & UCB $P(W>0.5)$ & UCB $P(W>1)$ & Free mean wait (s) & Free aband.\ (\%) & Util.\ (\%) \\",
     r"\midrule"]
for _, r in d.iterrows():
    k = int(r.k)
    L.append(f"{k} & {pm(r.paid_p95_wait, r.paid_p95_wait_hw, 2)} & {fb.loc[k, 'ucb_viol_0.5s'] * 100:.1f}\\% & "
             f"{fb.loc[k, 'ucb_viol_1s'] * 100:.1f}\\% & {pm(r.free_mean_wait_served, r.free_mean_wait_served_hw, 2)} & "
             f"{pm(r.free_abandon_rate, r.free_abandon_rate_hw, 1, 100)} & {pm(r.util_overall, r.util_overall_hw, 1, 100)} \\\\")
L += [r"\bottomrule", r"\end{tabular}"]
(T / "formal_k_table_baseline.tex").write_text("\n".join(L) + "\n")

# ---------------- Figure 5: policy comparison bars (baseline, peak hour)
order = ["fcfs", "priority", "reserve_k1", "reserve_k2", "reserve_k3", "reserve_k5", "reserve_k8"]
names = {"fcfs": "FCFS", "priority": "Priority", "reserve_k1": "k=1", "reserve_k2": "k=2",
         "reserve_k3": "k=3", "reserve_k5": "k=5", "reserve_k8": "k=8"}


def panel(ax, col, ylabel, title, pct=False):
    df = base.loc[order]
    x = np.arange(len(order))
    sc = 100 if pct else 1
    ax.bar(x, df[col] * sc, color=[ORANGE, BLUE] + [AQUA] * 5, width=0.7)
    ax.errorbar(x, df[col] * sc, yerr=df[col + "_hw"] * sc, fmt="none", ecolor=INK, capsize=3, lw=1)
    ax.set_xticks(x, [names[o] for o in order])
    ax.set(ylabel=ylabel, title=title)


fig, ax = plt.subplots(2, 2, figsize=(10, 6.2))
panel(ax[0, 0], "paid_p95_wait", "Seconds", "(a) Paid 95th-percentile queue wait")
panel(ax[0, 1], "free_mean_wait_served", "Seconds", "(b) Free mean queue wait (served only)")
panel(ax[1, 0], "free_abandon_rate", "Percent of free arrivals", "(c) Free abandonment", pct=True)
panel(ax[1, 1], "util_overall", "Percent", "(d) Utilization, all servers", pct=True)
fig.suptitle(f"Peak hour (arrivals 14:00–15:00), peak load 0.9, mean patience 30 s, {N} replications, 95% CI",
             color=INK, fontsize=10)
fig.tight_layout()
fig.savefig(FIG / "fig5_policy_comparison.png"); plt.close(fig)

# ---------------- Figure 6: trade-off frontier across patience levels
fig, ax = plt.subplots(figsize=(6.4, 4.2))
for th, colr in {5: BLUE, 15: ORANGE, 30: AQUA, 60: VIOLET}.items():
    dd = pk[pk.scenario == f"d1.0_p{th}"].set_index("label")
    curve = dd[dd.index != "fcfs"].sort_values("k")
    ax.plot(curve.paid_p95_wait, curve.free_abandon_rate * 100, marker="o", ms=4, color=colr, label=f"patience {th} s")
    ax.plot(dd.loc["fcfs", "paid_p95_wait"], dd.loc["fcfs", "free_abandon_rate"] * 100, marker="s", ms=7,
            color=colr, mfc="white", mew=2)
for lab, txt in [("priority", "k=0"), ("reserve_k3", "k=3"), ("reserve_k5", "k=5"), ("reserve_k8", "k=8"), ("fcfs", "FCFS")]:
    ax.annotate(txt, (base.loc[lab, "paid_p95_wait"], base.loc[lab, "free_abandon_rate"] * 100),
                textcoords="offset points", xytext=(6, 4), fontsize=8, color=INK2)
ax.set(xlabel="Paid 95th-percentile queue wait (s)", ylabel="Free abandonment (%)",
       title=f"Trade-off frontier, peak hour, k = 0..10 (squares = FCFS), {N} reps")
ax.legend(loc="upper right")
fig.savefig(FIG / "fig6_frontier.png"); plt.close(fig)

# ---------------- Figure 7: reservation curves at two demand levels
fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
for scen, load, colr in [("d1.0_p30", 0.90, BLUE), ("d1.2_p30", 1.08, ORANGE)]:
    dd = pk[(pk.scenario == scen) & (pk.label != "fcfs")].sort_values("k")
    lab = f"peak load {load:.2f}"
    ax[0].errorbar(dd.k, dd.paid_p95_wait, yerr=dd.paid_p95_wait_hw, color=colr, marker="o", ms=5, capsize=3, label=lab)
    ax[1].errorbar(dd.k, dd.free_abandon_rate * 100, yerr=dd.free_abandon_rate_hw * 100, color=colr, marker="o",
                   ms=5, capsize=3, label=lab)
for tau in (0.5, 1.0):
    ax[0].axhline(tau, color=INK2, lw=1, ls="--")
    ax[0].text(9.0, tau + 0.03, f"τ = {tau:g} s", color=INK2, fontsize=8)
ax[0].set(xlabel="Reserved servers k", ylabel="Seconds", title="(a) Paid 95th-percentile queue wait")
ax[1].set(xlabel="Reserved servers k", ylabel="Percent of free arrivals", title="(b) Free abandonment")
for a in ax:
    a.set_xticks(range(0, 11))
ax[0].legend(loc="lower left")
fig.suptitle(f"Peak hour, mean patience 30 s, {N} replications, 95% CI", color=INK, fontsize=10)
fig.tight_layout()
fig.savefig(FIG / "fig7_reservation_curves.png"); plt.close(fig)

# ---------------- Sensitivity: decision map (k* by scenario and tau) + table
e3p = R / "e3_kstar.csv"
if e3p.exists():
    dm = pd.read_csv(e3p)
    lab = {"load0.80": "Peak load 0.80", "baseline": "Baseline (0.90)", "load1.00": "Peak load 1.00",
           "load1.08": "Peak load 1.08", "paid0.1": "Paid share 0.1", "paid0.5": "Paid share 0.5",
           "svc0.75": "Service time ×0.75", "svc1.25": "Service time ×1.25"}
    M = np.full((len(dm), len(TAUS)), np.nan)
    for i, r in dm.iterrows():
        for j, t in enumerate(TAUS):
            v = r[f"kstar_{t:g}s"]
            M[i, j] = np.nan if pd.isna(v) else v
    fig, ax = plt.subplots(figsize=(6.2, 4.2))
    cmap = plt.get_cmap("Blues").copy()
    cmap.set_bad("#f2c4c4")
    im = ax.imshow(np.ma.masked_invalid(M), cmap=cmap, vmin=0, vmax=10, aspect="auto")
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            txt = "none" if np.isnan(M[i, j]) else f"{int(M[i, j])}"
            ax.text(j, i, txt, ha="center", va="center", fontsize=10,
                    color="white" if (not np.isnan(M[i, j]) and M[i, j] >= 6) else INK)
    ax.set_xticks(range(len(TAUS)), [f"τ = {t:g} s" for t in TAUS])
    ax.set_yticks(range(len(dm)), [lab.get(s, s) for s in dm.scenario])
    ax.grid(False)
    ax.set_title("Decision map: smallest k meeting the paid SLA", fontsize=11)
    fig.colorbar(im, ax=ax, label="Reserved servers k*")
    fig.savefig(FIG / "fig8_decision_map.png"); plt.close(fig)

    L = [r"\begin{tabular}{l" + "r" * len(TAUS) + "rr}", r"\toprule",
         "Scenario & " + " & ".join(f"$k^*$, $\\tau={t:g}$" for t in TAUS) +
         r" & Priority paid p95 (s) & Priority free aband.\ (\%) \\", r"\midrule"]
    for _, r in dm.iterrows():
        ks_ = ["none" if pd.isna(r[f"kstar_{t:g}s"]) else str(int(r[f"kstar_{t:g}s"])) for t in TAUS]
        L.append(lab.get(r.scenario, r.scenario).replace("×", r"$\times$") + " & " + " & ".join(ks_) +
                 f" & {r.priority_paid_p95:.2f} & {r.priority_free_abandon * 100:.1f} \\\\")
    L += [r"\bottomrule", r"\end{tabular}"]
    (T / "formal_decision_map.tex").write_text("\n".join(L) + "\n")

# ---------------- Extension: burst-preserving replay vs NHPP (same day, same hourly volumes)
rp = ROOT / "results" / "replay" / "replay_summary.csv"
if rp.exists():
    rs = pd.read_csv(rp)
    rk = pd.read_csv(ROOT / "results" / "replay" / "replay_kstar.csv").set_index("arrivals")
    rpk = rs[rs.window == "peak_hour"].set_index(["scenario", "label"])
    labs = ["fcfs", "priority", "reserve_k2", "reserve_k5"]
    nm = ["FCFS", "Priority", "k=2", "k=5"]
    x = np.arange(len(labs)); w = 0.38
    fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
    for a, col, ylab, title, sc in [(ax[0], "paid_p95_wait", "Seconds", "(a) Paid 95th-percentile queue wait", 1),
                                    (ax[1], "free_abandon_rate", "Percent of free arrivals", "(b) Free abandonment", 100)]:
        for j, (mode, colr, txt) in enumerate([("nhpp", BLUE, "Hourly NHPP"), ("replay", ORANGE, "Trace replay (bursts kept)")]):
            v = [rpk.loc[(mode, l), col] * sc for l in labs]
            e = [rpk.loc[(mode, l), col + "_hw"] * sc for l in labs]
            a.bar(x + (j - 0.5) * w, v, w, color=colr, label=txt)
            a.errorbar(x + (j - 0.5) * w, v, yerr=e, fmt="none", ecolor=INK, capsize=3, lw=1)
        a.set_xticks(x, nm); a.set(ylabel=ylab, title=title)
    ax[0].legend(loc="upper right")
    k1 = {m: rk.loc[m, "kstar_1s"] for m in ("nhpp", "replay")}
    fig.suptitle(f"Median-volume day, busiest hour, peak load 0.9, 40 reps, 95% CI.  "
                 f"k* for τ = 1 s: NHPP {int(k1['nhpp'])}, replay {int(k1['replay'])}", color=INK, fontsize=10)
    fig.tight_layout()
    fig.savefig(FIG / "fig9_burst_replay.png"); plt.close(fig)

(ROOT / "report" / "figures").mkdir(parents=True, exist_ok=True)
for p in FIG.glob("*.png"):
    shutil.copy(p, ROOT / "report" / "figures" / p.name)
print("formal outputs written")
