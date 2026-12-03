# The Cost of Priority — INDENG 174 Project Code

Discrete-event simulation of an LLM serving cluster shared by free and paid users.
Compares first-come-first-served (FCFS), strict paid priority, and priority with `k` of `c`
servers reserved for paid users, using arrivals and request sizes from the public BurstGPT trace.

Course: UC Berkeley INDENG 174, Simulation for Enterprise-Scale Systems (Fall 2026).
Team: Sarah Li, Wutian Zhong.

## Setup

Python 3.10 or newer.

```bash
pip install -r requirements.txt
bash scripts/download_burstgpt.sh        # downloads BurstGPT_1.csv and BurstGPT_3.csv (~284 MB) into data/raw/
python scripts/prepare_data.py           # builds data/processed/request_pool.npz and hourly_profile.csv
```

## Reproduce the results

Run in this order. Every script is seeded, so results are identical on every run.

| Step | Command | Output | Time |
| --- | --- | --- | --- |
| Tests | `python -m pytest tests -q` | 10 deterministic tests | < 1 s |
| M/M/c verification | `python scripts/verify_mmc.py` | `results/verification/mmc_verification.csv` | ~2 min |
| Pilot: policies × patience | `python scripts/run_pilot.py` | `results/pilot/pilot_raw.csv`, `pilot_summary.csv` | ~7 min |
| Pilot: all reservation levels | `python scripts/run_pilot_k.py` | `results/pilot/pilot_k_raw.csv`, `pilot_k_feasibility.csv` | ~5 min |
| Priority verification (Cobham) | `python scripts/verify_priority.py` | `results/verification/priority_verification.csv` | ~4 min |
| Formal E1 + E2 (40 reps, k = 0..10, independent validation) | `python scripts/run_formal.py` | `results/formal/e1_*.csv`, `e2_*.csv` | ~30 min on 2 cores |
| Formal E3 sensitivity | `python scripts/run_sensitivity.py` | `results/formal/e3_*.csv` | ~28 min on 2 cores |
| Extension: burst-preserving replay | `python scripts/run_replay.py` | `results/replay/*.csv` | ~30 s |
| Formal figures and tables | `python scripts/make_formal_outputs.py` | `figures/fig5–8_*.png`, `report/tables/formal_*.tex` | ~10 s |
| Figures | `python scripts/make_figures.py` | `figures/*.png` | ~30 s |
| Report tables | `python scripts/make_tables.py` | `report/tables/*.tex` | < 1 s |

## Layout

```
src/
  workload.py     one simulated day: NHPP arrivals by thinning, empirical request sizes,
                  paid/free labels, exponential patience; separate random streams (CRN)
  simulator.py    event-driven multi-server queue; policies "fcfs", "priority", "reserve"
  metrics.py      per-replication measures and 95% confidence intervals
scripts/          data download and preparation, verification, experiments, figures, tables
tests/            deterministic tests of the simulation logic
results/          saved experiment outputs (CSV)
figures/          figures generated from results/
report/           LaTeX source of the report (main.tex, sections/, tables/, figures/)
data/processed/   hourly_profile.csv (request_pool.npz is rebuilt by prepare_data.py)
```

## Model in one paragraph

`c = 10` identical servers, one request each, no preemption. Arrivals follow a
non-homogeneous Poisson process with the BurstGPT hour-of-day profile, scaled so the peak hour
has offered load 0.9. Each request copies the (model, response tokens) of a random trace
record; service time = `t0[model] + b[model] * response_tokens`. Requests are paid with
probability 0.3. Free requests abandon after an exponential patience time. Each replication
simulates 24 hours of arrivals starting empty, then runs until the system is empty.

## Data

BurstGPT (Wang et al., KDD 2025), https://github.com/HPMLL/BurstGPT, release v2.0, CC-BY-4.0.
Raw files are not stored in this repository; use `scripts/download_burstgpt.sh`.
