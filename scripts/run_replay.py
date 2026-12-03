"""Extension: burst-preserving trace replay vs hourly NHPP on the same day (see src/replay.py).

Day: the median-volume day of BurstGPT_1. Both arrival models are time-compressed so that the
day's busiest hour has peak offered load 0.9 on c = 10 servers. Policies: FCFS and k = 0..10.
40 replications (base_seed = 4000); within a replication REPLAY and NHPP share request sizes,
labels and patience times. Metrics on the busiest (compressed) hour and on the whole day.

Run: python scripts/run_replay.py
  -> data/processed/replay_day.npz (first run, needs data/raw/BurstGPT_1.csv)
     results/replay/replay_raw.csv, replay_summary.csv, replay_kstar.csv, replay_dispersion.csv
"""
import os
import sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from workload import load_request_pool, service_time  # noqa: E402
from replay import (REPLAY_FILE, prepare_replay_day, load_replay_day, compression_factor,  # noqa: E402
                    generate_replay_day)
from simulator import simulate  # noqa: E402
from metrics import summarize  # noqa: E402
from formal_common import ALL_POLICIES, TAUS, C, RHO, label, summarize_raw, feasibility, kstar  # noqa: E402

OUT = ROOT / "results" / "replay"
OUT.mkdir(parents=True, exist_ok=True)
SEED, REPS = 4000, 40

_S = {}


def _init():
    pool = load_request_pool()
    day_id, ts, hourly = load_replay_day()
    es = float(service_time(pool[0], pool[2]).mean())
    alpha = compression_factor(hourly, C, RHO, es)
    h = int(np.argmax(hourly))
    _S.update(pool=pool, ts=ts, hourly=hourly, alpha=alpha,
              windows={"day": (0.0, 24 * 3600 / alpha),
                       "peak_hour": (h * 3600 / alpha, (h + 1) * 3600 / alpha)})


def _task(args):
    mode, rep = args
    wl = generate_replay_day(rep, mode, SEED, _S["alpha"], _S["ts"], _S["hourly"], _S["pool"])
    rows = []
    for pol, k in ALL_POLICIES:
        out = simulate(wl["arrival"], wl["service"], wl["is_paid"], wl["patience"], C, pol, k)
        for wname, win in _S["windows"].items():
            s = summarize(wl, out, C, k, taus=TAUS, window=win)
            s.update(scenario=mode, rep=rep, policy=pol, k=k, label=label(pol, k), window=wname,
                     demand=1.0, mean_patience=30.0, paid_share=0.3, service_scale=1.0)
            rows.append(s)
    return rows


def dispersion(times, t0, t1, bin_s):
    """Variance-to-mean ratio of counts in bins of bin_s seconds inside [t0, t1)."""
    x = times[(times >= t0) & (times < t1)]
    nb = int((t1 - t0) // bin_s)
    c = np.bincount(((x - t0) // bin_s).astype(int), minlength=nb)[:nb]
    return c.var(ddof=1) / c.mean()


if __name__ == "__main__":
    if not REPLAY_FILE.exists():
        day_id, n = prepare_replay_day(ROOT / "data" / "raw" / "BurstGPT_1.csv")
        print(f"prepared replay day {day_id} ({n} requests)")
    _init()
    day_id, ts, hourly = load_replay_day()
    print(f"day {day_id}: {len(ts)} requests, busiest hour {int(np.argmax(hourly))}:00 "
          f"({int(hourly.max())} req), compression alpha = {_S['alpha']:.3f}")

    tasks = [(m, r) for m in ("replay", "nhpp") for r in range(REPS)]
    rows = []
    with Pool(os.cpu_count(), initializer=_init) as p:
        for i, res in enumerate(p.imap_unordered(_task, tasks), 1):
            rows.extend(res)
            if i % 20 == 0:
                print(f"  {i}/{len(tasks)}", flush=True)
    raw = pd.DataFrame(rows)
    raw.to_csv(OUT / "replay_raw.csv", index=False)
    summ = summarize_raw(raw)
    summ.to_csv(OUT / "replay_summary.csv", index=False)

    ks = []
    for mode in ("replay", "nhpp"):
        f = feasibility(raw, mode)
        f.to_csv(OUT / f"replay_feasibility_{mode}.csv", index=False)
        ks.append({"arrivals": mode, **{f"kstar_{t:g}s": kstar(f, t) for t in TAUS}})
    ks = pd.DataFrame(ks)
    ks.to_csv(OUT / "replay_kstar.csv", index=False)

    # How bursty is each arrival model inside the busiest hour? (one replication each)
    a = _S["alpha"]
    t0, t1 = _S["windows"]["peak_hour"]
    disp = []
    for mode in ("replay", "nhpp"):
        wl = generate_replay_day(0, mode, SEED, a, ts, hourly, _S["pool"])
        for real_bin in (60, 600):
            disp.append({"arrivals": mode, "bin_real_s": real_bin,
                         "var_to_mean": dispersion(wl["arrival"], t0, t1, real_bin / a)})
    pd.DataFrame(disp).to_csv(OUT / "replay_dispersion.csv", index=False)

    pk = summ[summ.window == "peak_hour"].set_index(["scenario", "label"])
    show = ["paid_p95_wait", "free_mean_wait_served", "free_abandon_rate", "util_overall"]
    for lab in ("fcfs", "priority", "reserve_k2", "reserve_k5"):
        print(lab)
        print(pk.loc[[("nhpp", lab), ("replay", lab)], show].round(4).to_string())
    print(ks.to_string(index=False))
    print(pd.DataFrame(disp).round(2).to_string(index=False))
