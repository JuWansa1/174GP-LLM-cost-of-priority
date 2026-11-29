"""Make report figures from saved data and results (no numbers are typed in by hand).

Run: python scripts/make_figures.py  -> figures/*.png
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from workload import load_request_pool, load_hourly_profile, service_time, arrival_scale_factor  # noqa

FIG = ROOT / "figures"
FIG.mkdir(exist_ok=True)

BLUE, ORANGE, AQUA, YELLOW, MAGENTA, GREEN, VIOLET = (
    "#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2")
INK, INK2, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"

plt.rcParams.update({
    "font.size": 10, "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2,
    "ytick.color": INK2, "axes.titlecolor": INK, "axes.titlesize": 11, "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "axes.spines.top": False,
    "axes.spines.right": False, "legend.frameon": False, "legend.labelcolor": INK2,
    "figure.dpi": 150, "axes.axisbelow": True, "savefig.bbox": "tight", "lines.linewidth": 2,
})

raw = pd.read_csv(ROOT / "data" / "raw" / "BurstGPT_1.csv")
raw = raw[raw["Response tokens"] > 0]
profile = pd.read_csv(ROOT / "data" / "processed" / "hourly_profile.csv")
g, req, resp = load_request_pool()
S = service_time(g, resp)
ES = S.mean()

# ---- Figure 1: hour-of-day arrival profile, mean vs median, and scaled offered load
fig, ax = plt.subplots(1, 2, figsize=(10, 3.4))
h = profile["hour"]
ax[0].plot(h, profile["mean_per_hour"], color=BLUE, marker="o", ms=4, label="Mean over 61 days")
ax[0].plot(h, profile["median_per_hour"], color=ORANGE, marker="o", ms=4, label="Median over 61 days")
ax[0].set(xlabel="Hour of day", ylabel="Requests per hour", title="(a) BurstGPT_1 arrivals by hour of day")
ax[0].set_xticks(range(0, 24, 3)); ax[0].legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=2)
alpha = arrival_scale_factor(10, 0.9, profile["mean_per_hour"].values, ES)
load = profile["mean_per_hour"] * alpha / 3600 * ES / 10
ax[1].bar(h, load, color=BLUE, width=0.75)
ax[1].axhline(0.9, color=INK2, lw=1, ls="--")
ax[1].text(0.3, 0.92, "peak target 0.9", color=INK2, fontsize=9)
ax[1].set(xlabel="Hour of day", ylabel="Offered load per server", ylim=(0, 1.05),
          title=f"(b) Simulated offered load (c = 10, scale α = {alpha:.3f})")
ax[1].set_xticks(range(0, 24, 3))
fig.savefig(FIG / "fig1_arrival_profile.png"); plt.close(fig)

# ---- Figure 2: daily volume
day = (raw["Timestamp"] // 86400).astype(int)
daily = day.value_counts().sort_index()
fig, ax = plt.subplots(figsize=(10, 2.8))
ax.bar(daily.index, daily.values / 1000, color=BLUE, width=0.75)
ax.set(xlabel="Day of trace", ylabel="Requests per day (thousands)",
       title=f"Daily request volume, BurstGPT_1 (min {daily.min():,}, median {int(daily.median()):,}, max {daily.max():,})")
fig.savefig(FIG / "fig2_daily_volume.png"); plt.close(fig)

# ---- Figure 3: response tokens, lognormal fit Q-Q (Lecture 11-12)
rng = np.random.default_rng(174)
samp = np.sort(rng.choice(resp, 20000, replace=False).astype(float))
s, loc, scale = stats.lognorm.fit(samp, floc=0)
pp = (np.arange(1, len(samp) + 1) - 0.5) / len(samp)
theo = stats.lognorm.ppf(pp, s, 0, scale)
fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
bins = np.logspace(0, np.log10(resp.max()), 60)
ax[0].hist(resp, bins=bins, color=BLUE, edgecolor="white", linewidth=0.5)
ax[0].set_xscale("log")
ax[0].set(xlabel="Response tokens (log scale)", ylabel="Requests",
          title=f"(a) Response tokens: mean {resp.mean():.1f}, median {np.median(resp):.0f}")
ax[1].loglog(theo, samp, ".", color=BLUE, ms=3, alpha=0.5, label="Data quantiles")
lim = [1, max(theo.max(), samp.max())]
ax[1].plot(lim, lim, color=INK2, lw=1, ls="--", label="y = x")
ax[1].set(xlabel="Fitted lognormal quantile", ylabel="Empirical quantile",
          title="(b) Q-Q plot vs fitted lognormal")
ax[1].legend(loc="upper left")
fig.savefig(FIG / "fig3_token_qq.png"); plt.close(fig)

# ---- Figure 4: M/M/c verification
ver = pd.read_csv(ROOT / "results" / "verification" / "mmc_verification.csv")
v = ver[ver.metric == "mean Wq (s)"]
v95 = ver[ver.metric == "p95 Wq (s)"]
fig, ax = plt.subplots(1, 2, figsize=(10, 3.4))
for a, d, name in [(ax[0], v, "Mean queue wait (s)"), (ax[1], v95, "95th-percentile queue wait (s)")]:
    a.plot(d.rho, d.theory, color=INK2, lw=1.5, ls="--", label="Erlang-C formula")
    a.errorbar(d.rho, d.sim_mean, yerr=d.ci_half_width, fmt="o", color=BLUE, ms=6,
               capsize=3, label="Simulation, 95% CI (30 reps)")
    a.set(xlabel="Utilization ρ", ylabel=name)
    a.legend(loc="upper left")
ax[0].set_title("(a) M/M/10: mean wait")
ax[1].set_title("(b) M/M/10: 95th-percentile wait")
fig.savefig(FIG / "fig4_mmc_verification.png"); plt.close(fig)

# ---- Pilot figures
ps = pd.read_csv(ROOT / "results" / "pilot" / "pilot_summary.csv")
base = ps[(ps.demand == 1.0) & (ps.mean_patience == 30)]
order = ["fcfs", "priority", "reserve_k1", "reserve_k2", "reserve_k3", "reserve_k5", "reserve_k8"]
names = {"fcfs": "FCFS", "priority": "Priority", "reserve_k1": "k=1", "reserve_k2": "k=2",
         "reserve_k3": "k=3", "reserve_k5": "k=5", "reserve_k8": "k=8"}


def panel(ax, df, col, ylabel, title, pct=False):
    df = df.set_index("label").loc[order]
    x = np.arange(len(order))
    f = 100 if pct else 1
    ax.bar(x, df[col] * f, color=[ORANGE, BLUE] + [AQUA] * 5, width=0.7)
    ax.errorbar(x, df[col] * f, yerr=df[col + "_hw"] * f, fmt="none", ecolor=INK, capsize=3, lw=1)
    ax.set_xticks(x, [names[o] for o in order])
    ax.set(ylabel=ylabel, title=title)


pk = base[base.window == "peak_hour"]
fig, ax = plt.subplots(2, 2, figsize=(10, 6.2))
panel(ax[0, 0], pk, "paid_p95_wait", "Seconds", "(a) Paid 95th-percentile queue wait")
panel(ax[0, 1], pk, "free_mean_wait_served", "Seconds", "(b) Free mean queue wait (served only)")
panel(ax[1, 0], pk, "free_abandon_rate", "Percent of free arrivals", "(c) Free abandonment", pct=True)
panel(ax[1, 1], pk, "util_overall", "Percent", "(d) Utilization, all servers", pct=True)
fig.suptitle("PILOT — peak hour (arrivals 14:00–15:00), peak load 0.9, mean patience 30 s, 10 reps, 95% CI",
             color=INK, fontsize=10)
fig.tight_layout()
fig.savefig(FIG / "fig5_pilot_policy_comparison.png"); plt.close(fig)

# trade-off frontier across patience levels (peak hour)
fig, ax = plt.subplots(figsize=(6.4, 4.2))
cols = {5: BLUE, 15: ORANGE, 30: AQUA, 60: VIOLET}
for th, colr in cols.items():
    d = ps[(ps.window == "peak_hour") & (ps.demand == 1.0) & (ps.mean_patience == th)].set_index("label")
    d = d.loc[["priority", "reserve_k1", "reserve_k2", "reserve_k3", "reserve_k5", "reserve_k8"]]
    ax.plot(d.paid_p95_wait, d.free_abandon_rate * 100, marker="o", ms=5, color=colr, label=f"patience {th} s")
    f = ps[(ps.window == "peak_hour") & (ps.demand == 1.0) & (ps.mean_patience == th) & (ps.label == "fcfs")]
    ax.plot(f.paid_p95_wait, f.free_abandon_rate * 100, marker="s", ms=7, color=colr, mfc="white", mew=2)
d30 = ps[(ps.window == "peak_hour") & (ps.demand == 1.0) & (ps.mean_patience == 30)].set_index("label")
for lab, txt in [("priority", "k=0"), ("reserve_k3", "k=3"), ("reserve_k5", "k=5"), ("reserve_k8", "k=8"), ("fcfs", "FCFS")]:
    ax.annotate(txt, (d30.loc[lab, "paid_p95_wait"], d30.loc[lab, "free_abandon_rate"] * 100),
                textcoords="offset points", xytext=(6, 4), fontsize=8, color=INK2)
ax.set(xlabel="Paid 95th-percentile queue wait (s)", ylabel="Free abandonment (%)",
       title="PILOT — trade-off frontier, peak hour (squares = FCFS)")
ax.legend(loc="upper right")
fig.savefig(FIG / "fig6_pilot_frontier.png"); plt.close(fig)
print("figures written:", sorted(p.name for p in FIG.glob("*.png")))

# ---- Figure 7: reservation curves from the k pilot
fk = pd.read_csv(ROOT / "results" / "pilot" / "pilot_k_feasibility.csv")
fig, ax = plt.subplots(1, 2, figsize=(10, 3.6))
for dem, colr in [(1.0, BLUE), (1.2, ORANGE)]:
    d = fk[fk.demand == dem]
    lab = f"demand ×{dem:g} (peak load {0.9 * dem:.2f})"
    ax[0].errorbar(d.k, d.paid_p95_wait, yerr=d.paid_p95_wait_hw, color=colr, marker="o", ms=5, capsize=3, label=lab)
    ax[1].errorbar(d.k, d.free_abandon_rate * 100, yerr=d.free_abandon_rate_hw * 100, color=colr, marker="o",
                   ms=5, capsize=3, label=lab)
for tau in (0.5, 1.0):
    ax[0].axhline(tau, color=INK2, lw=1, ls="--")
    ax[0].text(9.0, tau + 0.03, f"τ = {tau:g} s", color=INK2, fontsize=8)
ax[0].set(xlabel="Reserved servers k", ylabel="Seconds", title="(a) Paid 95th-percentile queue wait")
ax[1].set(xlabel="Reserved servers k", ylabel="Percent of free arrivals", title="(b) Free abandonment")
for a in ax:
    a.set_xticks(range(0, 11))
ax[0].legend(loc="upper right")
fig.suptitle("PILOT — peak hour, mean patience 30 s, 10 reps, 95% CI", color=INK, fontsize=10)
fig.tight_layout()
fig.savefig(FIG / "fig7_pilot_reservation_curves.png"); plt.close(fig)
print("fig7 written")

# keep the report's copy of the figures in sync
import shutil  # noqa: E402
(ROOT / "report" / "figures").mkdir(parents=True, exist_ok=True)
for p in FIG.glob("*.png"):
    shutil.copy(p, ROOT / "report" / "figures" / p.name)
