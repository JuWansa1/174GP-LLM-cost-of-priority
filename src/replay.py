"""Burst-preserving trace replay (extension).

Question: the main study generates arrivals from an hourly NHPP, which smooths out the
minute-scale bursts in BurstGPT. How much does that understate congestion?

Design (one representative day, the median-volume day of BurstGPT_1):
  * REPLAY: the day's real arrival timestamps (whole seconds, jittered uniformly inside
    their second), compressed in time by a factor alpha.
  * NHPP:   an hourly NHPP with that same day's own hourly counts, compressed by the same
    alpha. It has the same hourly volumes as REPLAY and differs only inside each hour.
Both are compressed so that the day's busiest hour has peak offered load RHO on c servers.

Why time compression: the raw trace is ~10x too light for 10 servers. Duplicating or
rate-scaling individual arrivals would multiply the trace's own Poisson noise and create
artificial bursts. Compressing time scales the arrival rate by alpha while keeping the
relative burst pattern exactly (the order and spacing ratios of real arrivals). The cost is
that each burst also lasts alpha times shorter than in the trace; we state this as a caveat.

Request sizes, paid labels and patience times are drawn exactly as in workload.generate_day,
from separate random streams, so REPLAY and NHPP share them (common random numbers).
"""
from pathlib import Path

import numpy as np
import pandas as pd

from workload import (PROCESSED, SECONDS_PER_HOUR, service_time, nhpp_thinning, _rng,
                      STREAM_ARRIVAL, STREAM_THIN, STREAM_SIZE, STREAM_CLASS, STREAM_PATIENCE)

STREAM_JITTER = 10
REPLAY_FILE = PROCESSED / "replay_day.npz"


def prepare_replay_day(raw_csv, out=REPLAY_FILE):
    """Pick the median-volume day of BurstGPT_1 and save its timestamps and hourly counts."""
    d = pd.read_csv(raw_csv, usecols=["Timestamp", "Response tokens"])
    d = d[d["Response tokens"] > 0]
    day = (d["Timestamp"] // 86400).astype(int)
    counts = day.value_counts().sort_index()
    day_id = int((counts - counts.median()).abs().idxmin())
    ts = np.sort(d.loc[day == day_id, "Timestamp"].values - day_id * 86400).astype(float)
    hourly = np.bincount((ts // SECONDS_PER_HOUR).astype(int), minlength=24)[:24]
    np.savez(out, day_id=day_id, timestamps=ts, hourly=hourly,
             daily_counts=counts.values, median_daily=float(counts.median()))
    return day_id, len(ts)


def load_replay_day():
    z = np.load(REPLAY_FILE)
    return int(z["day_id"]), z["timestamps"], z["hourly"].astype(float)


def compression_factor(hourly, c, rho_peak, mean_s):
    """alpha such that the busiest hour, compressed by alpha, has offered load rho_peak."""
    return rho_peak * c / (hourly.max() / SECONDS_PER_HOUR * mean_s)


def generate_replay_day(rep, mode, base_seed, alpha, timestamps, hourly, pool,
                        paid_share=0.3, mean_patience=30.0):
    """mode = 'replay' or 'nhpp'. Times are in compressed seconds; horizon = 24 h / alpha."""
    if mode == "replay":
        jitter = _rng(base_seed, rep, STREAM_JITTER).random(len(timestamps))
        real = np.sort(timestamps + jitter)
    elif mode == "nhpp":
        real = nhpp_thinning(hourly, _rng(base_seed, rep, STREAM_ARRIVAL), _rng(base_seed, rep, STREAM_THIN))
    else:
        raise ValueError(mode)
    arrivals = real / alpha
    n = len(arrivals)
    is_gpt4_pool, _, resp_pool = pool
    u = _rng(base_seed, rep, STREAM_SIZE).random(n)
    idx = np.minimum((u * len(resp_pool)).astype(int), len(resp_pool) - 1)
    is_gpt4, resp = is_gpt4_pool[idx], resp_pool[idx]
    is_paid = (_rng(base_seed, rep, STREAM_CLASS).random(n) < paid_share).astype(np.int8)
    patience = -mean_patience * np.log(1.0 - _rng(base_seed, rep, STREAM_PATIENCE).random(n))
    return {"arrival": arrivals, "service": service_time(is_gpt4, resp), "is_paid": is_paid,
            "patience": patience, "is_gpt4": is_gpt4, "response_tokens": resp}
