"""
Computes the data for the reliability diagrams of rainfall forecasts against rain gauge observations.

For each dataset in DATASETS, each forecast base date from BASE_DATE_START to BASE_DATE_END (at BASE_TIME), each lead
time in STEP_END_LIST and each rainfall threshold in THRESHOLDS, the event is defined as "rainfall >= threshold" (mm
per ACC hours). At every station, the forecast probability of the event is the fraction of forecast values (ensemble
members, or percentiles for ecpoint) that are >= threshold, so it can take M+1 values: 0/M, 1/M, ..., M/M. The
probability bins are these M+1 values (one bin per number k of forecast values exceeding the threshold). For each bin
the following are counted: the number of forecasts, and the number of those for which the event was observed. The
observed relative frequency of the event in a bin is n_obs / n_fc. Stations where the observation or any forecast value
is missing are discarded.

Input parameters:
    ACC (integer, hours): accumulation period of the rainfall forecasts and observations.
    BASE_DATE_START (string, YYYYMMDD): first forecast base date.
    BASE_DATE_END (string, YYYYMMDD): last forecast base date.
    BASE_TIME (integer, 0 to 23, UTC): forecast base time.
    STEP_END_LIST (list of integers, hours): end steps of the accumulation periods.
    THRESHOLDS (list of floats, mm): rainfall thresholds defining the events.
    DATASETS (list of strings): name of the rainfall forecast datasets to verify. The names must match the column names in the input parquet files.
    ROOT_DIR (string, path): root directory.
    IN_DIR (string, path): relative path of the input directory.
    OUT_DIR (string, path): relative path of the output directory.

Input:  <IN_DIR>/tp_<ACC>h/<dataset>/<YYYYMMDDHH>/pairs_<dataset>_<YYYYMMDD>_<HH>_<step:03d>.parquet
        with one row per station and the columns stnid, latitude, longitude, obs, and one column per rainfall forecast
        value in mm.
Output: <OUT_DIR>/tp_<ACC>h/<dataset>/<YYYYMMDDHH>/rel_diag_<dataset>_<YYYYMMDD>_<HH>_<step:03d>.csv
        with one row per threshold and probability bin, and the columns base_date, base_time, step_s, step_f,
        threshold (mm), n_exceed (k), prob (k/M), n_fc, n_obs.
        <OUT_DIR>/tp_<ACC>h/rel_diag_by_lead_time_<dataset>_<BASE_DATE_START>_<BASE_DATE_END>.csv
        with the counts summed over all base dates and stations, one row per lead time, threshold and probability bin,
        and the columns lead_time_h, threshold (mm), n_exceed (k), prob (k/M), n_fc, n_obs, obs_freq.

Run on ECS with:
    module load python3
    python3 compute_rel_diag.py
"""

import os
import numpy as np
import pandas as pd

# ===========================================================
# INPUT PARAMETERS (defined in the module docstring)
# ===========================================================
ACC = 12
BASE_DATE_START = "20260601"
BASE_DATE_END = "20260831"
BASE_TIME = 0
STEP_END_LIST = list(range(12, 241, 6))
THRESHOLDS = [0.2, 5, 10, 25]
DATASETS = ["ens", "ecpoint", "aifs_ens"]
ROOT_DIR = "/home/gbr5213/ecpoint_dev/research/oxford/verif_africa"
IN_DIR = f"{ROOT_DIR}/data/pairs"
OUT_DIR = f"{ROOT_DIR}/data/rel_diag"
# ===========================================================

base_date_list = pd.date_range(f"{BASE_DATE_START} {BASE_TIME:02d}:00", f"{BASE_DATE_END} {BASE_TIME:02d}:00", freq="D")

print(f"Computing the reliability diagram data for {', '.join(DATASETS)} {ACC}-hourly rainfall forecasts")
print(f"Forecast base dates from {base_date_list[0]:%Y-%m-%d} to {base_date_list[-1]:%Y-%m-%d}. "
      f" Run time at {BASE_TIME:02d} UTC. "
      f"Lead times up to t+{STEP_END_LIST[-1]}, every {STEP_END_LIST[1]-STEP_END_LIST[0]} hours.")
print(f"Thresholds (mm): {THRESHOLDS}")
print(f"Input directory: {IN_DIR}")
print(f"Output directory: {OUT_DIR}\n")

# Compute the reliability diagram counts for each dataset, base date and time, lead time, and threshold
for dataset in DATASETS:

    n_members = None  # number of forecast values (M), read from the first valid file
    total_fc = {}   # (step_f, threshold) -> counts of forecasts per bin, summed over base dates
    total_obs = {}  # (step_f, threshold) -> counts of observed events per bin, summed over base dates

    for base_date in base_date_list:

        skipped = []  # Read only the files for the lead times that exist.
        print(" ")

        for step_f in STEP_END_LIST:

            print(f"Computing reliability diagram data for {dataset} - {base_date:%Y-%m-%d} at {base_date:%H} UTC, for end period t+{step_f} ...")

            path_in = (f"{IN_DIR}/tp_{ACC}h/{dataset}/{base_date:%Y%m%d%H}/pairs_{dataset}_{base_date:%Y%m%d}_{base_date:%H}_{step_f:03d}.parquet")
            if not os.path.exists(path_in):
                skipped.append(step_f)
                continue

            try:
                pairs = pd.read_parquet(path_in)
            except Exception as e:  # unreadable or corrupt file: skip this lead time
                print(f"{dataset:>8} {base_date:%Y-%m-%d %H}: t+{step_f} skipped, cannot read {path_in} ({e})")
                skipped.append(step_f)
                continue

            fc = pairs.drop(columns=["stnid", "latitude", "longitude", "obs"]).to_numpy(dtype=float)
            obs = pairs["obs"].to_numpy(dtype=float)
            if n_members is None:
                n_members = fc.shape[1]
            elif fc.shape[1] != n_members:
                print(f"{dataset:>8} {base_date:%Y-%m-%d %H}: t+{step_f} skipped, {fc.shape[1]} forecast values instead of {n_members}")
                skipped.append(step_f)
                continue

            # Discard the stations where the observation or any forecast value is missing
            valid = ~np.isnan(obs) & ~np.isnan(fc).any(axis=1)
            fc = fc[valid]
            obs = obs[valid]

            rows = []
            for thr in THRESHOLDS:
                # Number of forecast values >= threshold at each station (k = 0, ..., M), and observed event (rainfall >= threshold)
                k = np.sum(fc >= thr, axis=1)
                event = obs >= thr
                n_fc = np.bincount(k, minlength=n_members + 1)
                n_obs = np.bincount(k[event], minlength=n_members + 1)

                key = (step_f, thr)
                total_fc[key] = total_fc.get(key, 0) + n_fc
                total_obs[key] = total_obs.get(key, 0) + n_obs

                rows.append(pd.DataFrame({
                    "base_date": f"{base_date:%Y%m%d}", "base_time": f"{base_date:%H}", "step_s": step_f - ACC, "step_f": step_f,
                    "threshold": thr, "n_exceed": np.arange(n_members + 1), "prob": np.arange(n_members + 1) / n_members,
                    "n_fc": n_fc, "n_obs": n_obs,
                }))

            # Save the counts of each base date, lead time, threshold and probability bin
            out = pd.concat(rows, ignore_index=True)
            path_out = (f"{OUT_DIR}/tp_{ACC}h/{dataset}/{base_date:%Y%m%d%H}/"
                        f"rel_diag_{dataset}_{base_date:%Y%m%d}_{base_date:%H}_{step_f:03d}.csv")
            os.makedirs(os.path.dirname(path_out), exist_ok=True)
            out.to_csv(path_out, index=False, float_format="%.4f")

    if n_members is None:
        print(f"\nNo valid input files found for {dataset}, no aggregated table written.")
        continue

    # Save the counts summed over all base dates and stations
    rows = []
    for (step_f, thr), n_fc in total_fc.items():
        n_obs = total_obs[(step_f, thr)]
        rows.append(pd.DataFrame({
            "lead_time_h": step_f, "threshold": thr, "n_exceed": np.arange(n_members + 1), "prob": np.arange(n_members + 1) / n_members,
            "n_fc": n_fc, "n_obs": n_obs, "obs_freq": np.where(n_fc > 0, n_obs / np.maximum(n_fc, 1), np.nan),
        }))
    table = pd.concat(rows, ignore_index=True).sort_values(["lead_time_h", "threshold", "n_exceed"])
    path_table = f"{OUT_DIR}/tp_{ACC}h/rel_diag_by_lead_time_{dataset}_{BASE_DATE_START}_{BASE_DATE_END}.csv"
    os.makedirs(os.path.dirname(path_table), exist_ok=True)
    table.to_csv(path_table, index=False, float_format="%.4f")
    print(f"\nSaved {path_table}")
