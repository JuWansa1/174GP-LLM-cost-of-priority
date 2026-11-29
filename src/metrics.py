"""Per-replication performance measures (within-replication outputs, Lecture 12).

Each function returns one number per replication; confidence intervals are then
built across independent replications (across-replication outputs, Lectures 5-7, 11).

Definitions
- Waiting time W = start of service - arrival (queue wait only, excludes generation).
- Paid metrics use all paid requests (paid requests never abandon).
- Free "served" metrics use only free requests that were served. Because the
  longest-waiting free users abandon, these understate the free experience; they are
  always reported next to the abandonment rate.
- Abandonment rate = abandoned free requests / all free arrivals.
- SLA violation = share of paid requests with W > tau.
- Utilization = busy server-seconds inside the time window / (servers * window length);
  by default the window is [0, 24 h), so work during the drain period is excluded.
  For the peak-hour window it is busy time between 14:00 and 15:00.
- Missing values (e.g. no free request served when k = c) are NaN, never 0.
"""
import numpy as np
from scipy.stats import t as t_dist

HORIZON = 24 * 3600.0


def _q(x, p):
    return float(np.quantile(x, p)) if len(x) else np.nan


def summarize(wl, out, c, k=0, taus=(1.0, 2.0, 5.0), window=None):
    """window = (t0, t1) restricts request-level metrics to arrivals in [t0, t1)."""
    arr = wl["arrival"]
    paid = wl["is_paid"] == 1
    sel = np.ones(len(arr), dtype=bool)
    if window is not None:
        sel = (arr >= window[0]) & (arr < window[1])
    wait = out["start"] - arr
    served = ~out["abandoned"]

    p = sel & paid
    f = sel & ~paid
    fs = f & served
    fa = f & out["abandoned"]
    wp = wait[p]
    wf = wait[fs]

    res = {
        "n_paid": int(p.sum()),
        "n_free": int(f.sum()),
        "paid_mean_wait": float(wp.mean()) if len(wp) else np.nan,
        "paid_p95_wait": _q(wp, 0.95),
        "paid_p99_wait": _q(wp, 0.99),
        "free_mean_wait_served": float(wf.mean()) if len(wf) else np.nan,
        "free_p95_wait_served": _q(wf, 0.95),
        "free_abandon_rate": float(fa.sum() / f.sum()) if f.sum() else np.nan,
        "free_mean_wait_before_abandon": float((out["finish"][fa] - arr[fa]).mean()) if fa.sum() else np.nan,
        "free_served_count": int(fs.sum()),
    }
    for t in taus:
        res[f"paid_viol_{t:g}s"] = float((wp > t).mean()) if len(wp) else np.nan

    # utilization: busy server-seconds inside the time window / (servers * window length)
    t0, t1 = (0.0, HORIZON) if window is None else window
    s_idx = out["server"]
    st, fn = out["start"], out["finish"]
    ok = s_idx >= 0
    busy_in = np.clip(np.minimum(fn[ok], t1) - np.maximum(st[ok], t0), 0, None)
    per_server = np.bincount(s_idx[ok], weights=busy_in, minlength=c)
    length = t1 - t0
    res["util_overall"] = float(per_server.sum() / (c * length))
    res["util_reserved"] = float(per_server[:k].sum() / (k * length)) if k > 0 else np.nan
    res["util_shared"] = float(per_server[k:].sum() / ((c - k) * length)) if c > k else np.nan
    res["last_departure_h"] = float(np.nanmax(fn) / 3600.0) if len(fn) else np.nan
    return res


def ci95(x):
    """Mean and 95% half-width across replications (Lectures 5-7, 11).

    The lectures use the CLT value 1.96, the large-n limit. With few replications
    (n = 10-30) we use the Student-t value t_{0.975, n-1} instead (2.26 at n = 10,
    2.05 at n = 30), which gives the intended 95% coverage for small n.
    """
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 2:
        return (float(x.mean()) if n else np.nan, np.nan, n)
    return float(x.mean()), float(t_dist.ppf(0.975, n - 1) * x.std(ddof=1) / np.sqrt(n)), n
