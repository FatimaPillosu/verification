"""
Description:
  Computes the data for the reliability diagrams of rainfall forecasts against rain gauge observations, for each
  forecast dataset, base date, lead time and rainfall threshold. The event is defined as "rainfall >= threshold" (mm
  per ACC hours). At every station, the forecast probability of the event is the fraction of forecast values (ensemble
  members, or percentiles for ecpoint) that are >= threshold, so it can take M+1 values: 0/M, 1/M, ..., M/M. The
  probability bins are these M+1 values (one bin per number k of forecast values exceeding the threshold). For each bin
  the number of forecasts and the number of those for which the event was observed are counted. The observed relative
  frequency of the event in a bin is n_obs / n_fc. Stations where the observation or any forecast value is missing are
  discarded.

Usage:
  module load python3
  python3 compute_rel_diag.py  # edit the settings below first

Input parameters:
  ACC (integer, in hours): accumulation period.
  BASE_DATE_START (string, YYYYMMDD format): first forecast base date.
  BASE_DATE_END (string, YYYYMMDD format): last forecast base date.
  BASE_TIME (integer, 0-23, in UTC hours): forecast run time.
  STEPS (string, first:last:disc, in hours): end steps of the accumulation periods (e.g. "12:240:6", from 12 to 240, every 6 hours).
  THRESHOLDS (string, comma-separated, no spaces, in mm): rainfall thresholds defining the events (e.g. "0.2,5,10,25").
  FC_DATASETS (string, comma-separated, no spaces): forecast datasets to verify (e.g. "ens,ecpoint,aifs_ens").

Input:
  /ec/vol/ecpoint/verif/pairs_obs_fc/tp_<ACC>h/<dataset>/<YYYYMMDDHH>/pairs_<dataset>_<YYYYMMDD>_<HH>_<step:03d>.parquet
      One row per station, with the columns stnid, latitude, longitude, obs, and one column per forecast value in mm.

Output:
  /ec/vol/ecpoint/verif/scores_vals/rel_diag/tp_<ACC>h/<dataset>/<YYYYMMDDHH>/rel_diag_<dataset>_<YYYYMMDD>_<HH>_<step:03d>.csv
      One row per threshold and probability bin, with the columns base_date, base_time, step_s, step_f,
      threshold (mm), n_exceed (k), prob (k/M), n_fc, n_obs.
  /ec/vol/ecpoint/verif/scores_vals/rel_diag/tp_<ACC>h/rel_diag_by_lead_time_<dataset>_<BASE_DATE_START>_<BASE_DATE_END>.csv
      The counts summed over all base dates and stations, one row per lead time, threshold and probability bin,
      with the columns lead_time_h, threshold (mm), n_exceed (k), prob (k/M), n_fc, n_obs, obs_freq.

Notes:
  - A lead time is skipped if its pairs file is missing, cannot be read, or has a different number of forecast
    values from the first file read for that dataset.
"""

import os
import numpy as np
import pandas as pd

# ===========================================================
# INPUT PARAMETERS
# ===========================================================
ACC = 24
BASE_DATE_START = "20260901"
BASE_DATE_END = "20260901"
BASE_TIME = 0
STEPS = "24:360:24"
THRESHOLDS = "0.2,5,10,25"
FC_DATASETS = "ens,ecpoint,aifs_ens"

# ===========================================================
# FUNCTIONS
# ===========================================================
def count_events(fc, obs, thr):
    """Counts per probability bin k = 0, ..., M, where k is the number of forecast values >= thr at a station:
    the number of forecasts (n_fc) and the number of those with an observed event, obs >= thr (n_obs)."""
    n_members = fc.shape[1]
    k = np.sum(fc >= thr, axis=1)
    event = obs >= thr
    n_fc = np.bincount(k, minlength=n_members + 1)
    n_obs = np.bincount(k[event], minlength=n_members + 1)
    return n_fc, n_obs


# ===========================================================
# MAIN
# ===========================================================

data_dir = "/ec/vol/ecpoint/verif"
fc_datasets = FC_DATASETS.split(",")
thresholds = [float(x) for x in THRESHOLDS.split(",")]
first, last, disc = (int(x) for x in STEPS.split(":"))
step_end_list = list(range(first, last + 1, disc))
base_date_list = pd.date_range(f"{BASE_DATE_START} {BASE_TIME:02d}:00", f"{BASE_DATE_END} {BASE_TIME:02d}:00", freq="D")
in_dir = f"{data_dir}/pairs_obs_fc"
out_dir = f"{data_dir}/scores_vals/rel_diag"

print(f"Computing the reliability diagram data for {', '.join(fc_datasets)} {ACC}-hourly rainfall forecasts")
print(f"Forecast base dates from {base_date_list[0]:%Y-%m-%d} to {base_date_list[-1]:%Y-%m-%d}. "
      f"Run time at {BASE_TIME:02d} UTC. "
      f"Lead times up to t+{step_end_list[-1]}, every {disc} hours.")
print(f"Thresholds (mm): {thresholds}")
print(f"Input directory: {in_dir}")
print(f"Output directory: {out_dir}\n")

for dataset in fc_datasets:

    n_members = None  # number of forecast values (M), read from the first valid file
    total_fc = {}   # (step_f, threshold) -> counts of forecasts per bin, summed over base dates
    total_obs = {}  # (step_f, threshold) -> counts of observed events per bin, summed over base dates

    for base_date in base_date_list:

        done, skipped = 0, []

        for step_f in step_end_list:

            path_in = (f"{in_dir}/tp_{ACC}h/{dataset}/{base_date:%Y%m%d%H}/"
                       f"pairs_{dataset}_{base_date:%Y%m%d}_{base_date:%H}_{step_f:03d}.parquet")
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
            for thr in thresholds:
                n_fc, n_obs = count_events(fc, obs, thr)

                key = (step_f, thr)
                total_fc[key] = total_fc.get(key, 0) + n_fc
                total_obs[key] = total_obs.get(key, 0) + n_obs

                rows.append(pd.DataFrame({
                    "base_date": f"{base_date:%Y%m%d}", "base_time": f"{base_date:%H}", "step_s": step_f - ACC, "step_f": step_f,
                    "threshold": thr, "n_exceed": np.arange(n_members + 1), "prob": np.arange(n_members + 1) / n_members,
                    "n_fc": n_fc, "n_obs": n_obs,
                }))

            out = pd.concat(rows, ignore_index=True)
            path_out = (f"{out_dir}/tp_{ACC}h/{dataset}/{base_date:%Y%m%d%H}/"
                        f"rel_diag_{dataset}_{base_date:%Y%m%d}_{base_date:%H}_{step_f:03d}.csv")
            os.makedirs(os.path.dirname(path_out), exist_ok=True)
            out.to_csv(path_out, index=False, float_format="%.4f")
            done += 1

        msg = f"{dataset:>8} {base_date:%Y-%m-%d %H}: reliability diagram data computed for {done} lead times"
        if skipped:
            msg += f" (lead times skipped for missing or unreadable files: {skipped})"
        print(msg, flush=True)

    if n_members is None:
        print(f"\nNo valid input files found for {dataset}, no aggregated table written.")
        continue

    # Counts summed over all base dates and stations
    rows = []
    for (step_f, thr), n_fc in total_fc.items():
        n_obs = total_obs[(step_f, thr)]
        rows.append(pd.DataFrame({
            "lead_time_h": step_f, "threshold": thr, "n_exceed": np.arange(n_members + 1), "prob": np.arange(n_members + 1) / n_members,
            "n_fc": n_fc, "n_obs": n_obs, "obs_freq": np.where(n_fc > 0, n_obs / np.maximum(n_fc, 1), np.nan),
        }))
    table = pd.concat(rows, ignore_index=True).sort_values(["lead_time_h", "threshold", "n_exceed"])
    path_table = f"{out_dir}/tp_{ACC}h/rel_diag_by_lead_time_{dataset}_{BASE_DATE_START}_{BASE_DATE_END}.csv"
    os.makedirs(os.path.dirname(path_table), exist_ok=True)
    table.to_csv(path_table, index=False, float_format="%.4f")
    print(f"\nSaved {path_table}")
