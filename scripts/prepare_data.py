"""Prepare simulation inputs from the raw BurstGPT_1 trace.

Outputs (in data/processed/):
  request_pool.npz   - one row per valid request: is_gpt4, request_tokens, response_tokens
  hourly_profile.csv - mean arrivals per hour of day (all days, failures removed)

Run:  python scripts/prepare_data.py
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "BurstGPT_1.csv"
OUT = ROOT / "data" / "processed"
OUT.mkdir(parents=True, exist_ok=True)

df = pd.read_csv(RAW)
n_all = len(df)
df = df[df["Response tokens"] > 0]          # drop failed requests (response tokens = 0)
print(f"rows: {n_all}, after removing failures: {len(df)}")

# 1) Request pool for empirical (paired) sampling, lecture 11-12
np.savez_compressed(
    OUT / "request_pool.npz",
    is_gpt4=(df["Model"].values == "GPT-4").astype(np.int8),
    request_tokens=df["Request tokens"].values.astype(np.int32),
    response_tokens=df["Response tokens"].values.astype(np.int32),
)

# 2) Hour-of-day mean arrival profile (requests per hour), averaged over all 61 days
day = (df["Timestamp"] // 86400).astype(int)
hour = ((df["Timestamp"] % 86400) // 3600).astype(int)
counts = df.groupby([day, hour]).size()
full = pd.MultiIndex.from_product([range(day.min(), day.max() + 1), range(24)])
counts = counts.reindex(full, fill_value=0)
profile = counts.groupby(level=1).agg(["mean", "median"])
profile.index.name = "hour"
profile.columns = ["mean_per_hour", "median_per_hour"]
profile.to_csv(OUT / "hourly_profile.csv")
print(profile.round(1).to_string())
