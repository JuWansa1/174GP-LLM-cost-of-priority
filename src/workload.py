"""Workload generation: one simulated day of requests.

Every random input is generated from Uniform(0,1) numbers, following the course:
  - arrival times: non-homogeneous Poisson process by thinning (Lecture 10)
  - exponential variables: inversion, -log(1-U)/rate (Lecture 5)
  - paid/free label: Bernoulli(q) as U < q (Lecture 4)
  - request size: empirical sampling, pick a random row of the trace (Lectures 11-12)

Common random numbers (Lectures 16-17): each input has its own random stream,
seeded by (base_seed, replication, stream id). A workload is generated once per
replication and then given unchanged to every policy.
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"

SECONDS_PER_HOUR = 3600.0
HORIZON = 24 * SECONDS_PER_HOUR

# Service time S = t0[model] + b[model] * response_tokens   (seconds)
# Calibrated by the teammate from BurstGPT_3 elapsed times (binned medians, weighted LS,
# response tokens >= 50). ChatGPT slope independently re-estimated within 5%.
SERVICE_PARAMS = {
    "chatgpt": {"t0": 0.0136, "b": 0.01096},
    "gpt4": {"t0": 0.6469, "b": 0.0213},
}

# Stream ids for common random numbers
STREAM_ARRIVAL, STREAM_THIN, STREAM_SIZE, STREAM_CLASS, STREAM_PATIENCE = range(5)


def load_request_pool():
    d = np.load(PROCESSED / "request_pool.npz")
    return d["is_gpt4"], d["request_tokens"], d["response_tokens"]


def load_hourly_profile():
    """Mean arrivals per hour of day (requests/hour), length 24."""
    return pd.read_csv(PROCESSED / "hourly_profile.csv")["mean_per_hour"].values


def service_time(is_gpt4, response_tokens, scale=1.0):
    t0 = np.where(is_gpt4 == 1, SERVICE_PARAMS["gpt4"]["t0"], SERVICE_PARAMS["chatgpt"]["t0"])
    b = np.where(is_gpt4 == 1, SERVICE_PARAMS["gpt4"]["b"], SERVICE_PARAMS["chatgpt"]["b"])
    return scale * (t0 + b * response_tokens)


def mean_service_time(scale=1.0):
    """E[S] over the empirical request pool (exact, no sampling)."""
    g, _, r = load_request_pool()
    return float(service_time(g, r, scale).mean())


def arrival_scale_factor(c, rho_peak, profile_per_hour, mean_s):
    """alpha such that peak-hour offered load lambda_peak * E[S] / c equals rho_peak."""
    lam_peak = profile_per_hour.max() / SECONDS_PER_HOUR
    return rho_peak * c / (lam_peak * mean_s)


def _rng(base_seed, rep, stream):
    return np.random.default_rng(np.random.SeedSequence([base_seed, rep, stream]))


def nhpp_thinning(rate_per_hour, rng_arrival, rng_thin, horizon=HORIZON):
    """Arrival times on [0, horizon) of an NHPP with piecewise-constant hourly rate.

    Lecture 10, thinning:
      Step 1: simulate a Poisson process with constant rate lam_max >= lambda(t)
              (inter-arrival times by inversion: -log(1-U)/lam_max)
      Step 2: keep the arrival at time t with probability lambda(t)/lam_max
      Step 3: output the accepted arrival times
    """
    lam = np.asarray(rate_per_hour, dtype=float) / SECONDS_PER_HOUR   # req/s per hour
    lam_max = lam.max()
    # Step 1: generate enough candidate inter-arrival times in one batch
    expected = lam_max * horizon
    n_cand = int(expected + 10 * np.sqrt(expected) + 100)
    times = []
    t = 0.0
    while t < horizon:
        u = rng_arrival.random(n_cand)
        gaps = -np.log(1.0 - u) / lam_max
        cand = t + np.cumsum(gaps)
        times.append(cand[cand < horizon])
        t = cand[-1]
    cand = np.concatenate(times)
    # Step 2: accept with probability lambda(t)/lam_max
    hour = np.minimum((cand // SECONDS_PER_HOUR).astype(int), len(lam) - 1)
    u2 = rng_thin.random(len(cand))
    keep = u2 <= lam[hour] / lam_max
    return cand[keep]


def generate_day(rep, base_seed=174, c=10, rho_peak=0.9, paid_share=0.3,
                 mean_patience=30.0, service_scale=1.0, demand_multiplier=1.0,
                 pool=None, profile=None):
    """Generate one replication's workload. Returns a dict of equal-length arrays.

    Scaling: arrival rates are scaled so that the peak hour has offered load rho_peak
    at the baseline service scale; demand_multiplier then scales demand further
    (e.g. 1.1 = 10% more traffic with the same servers).
    """
    if pool is None:
        pool = load_request_pool()
    if profile is None:
        profile = load_hourly_profile()
    is_gpt4_pool, req_pool, resp_pool = pool

    mean_s = float(service_time(is_gpt4_pool, resp_pool).mean())
    alpha = arrival_scale_factor(c, rho_peak, profile, mean_s) * demand_multiplier
    rate = profile * alpha

    arrivals = nhpp_thinning(rate, _rng(base_seed, rep, STREAM_ARRIVAL),
                             _rng(base_seed, rep, STREAM_THIN))
    n = len(arrivals)

    # empirical paired sampling of (model, request tokens, response tokens)
    u = _rng(base_seed, rep, STREAM_SIZE).random(n)
    idx = np.minimum((u * len(resp_pool)).astype(int), len(resp_pool) - 1)
    is_gpt4 = is_gpt4_pool[idx]
    resp = resp_pool[idx]

    # paid/free label: paid if U < q (same U for every q, so changing q only relabels)
    u_class = _rng(base_seed, rep, STREAM_CLASS).random(n)
    is_paid = (u_class < paid_share).astype(np.int8)

    # patience by inversion of Exponential(mean = mean_patience): -mean * log(1-U)
    u_pat = _rng(base_seed, rep, STREAM_PATIENCE).random(n)
    patience = -mean_patience * np.log(1.0 - u_pat)

    return {
        "arrival": arrivals,
        "service": service_time(is_gpt4, resp, service_scale),
        "is_paid": is_paid,
        "patience": patience,
        "is_gpt4": is_gpt4,
        "response_tokens": resp,
        "alpha": alpha,
        "mean_service_baseline": mean_s,
    }
