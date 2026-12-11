"""
Description:
  Computes the CRPS (Continuous Ranked Probability Score) of rainfall forecasts against rain gauge observations, at
  every station, for each forecast dataset, base date and lead time. The CRPS is computed from the forecast values
  (ensemble members, or percentiles for ecpoint) as:
      CRPS = 1/M * sum_i |x_i - y|  -  1/(2 M^2) * sum_i sum_j |x_i - x_j|
  The CRPS is NaN where the observation or any forecast value is missing.

Usage:
  module load python3
  python3 compute_crps.py  # edit the settings below first

Input parameters:
  ACC (integer, in hours): accumulation period.
  BASE_DATE_START (string, YYYYMMDD format): first forecast base date.
  BASE_DATE_END (string, YYYYMMDD format): last forecast base date.
  BASE_TIME (integer, 0-23, in UTC hours): forecast run time.
  STEPS (string, first:last:disc, in hours): end steps of the accumulation periods (e.g. "12:240:6", from 12 to 240, every 6 hours).
  FC_DATASETS (string, comma-separated, no spaces): forecast datasets to verify (e.g. "ecpoint,ens,aifs_ens").

Input:
  /ec/vol/ecpoint/verif/pairs_obs_fc/tp_<ACC>h/<dataset>/<YYYYMMDDHH>/pairs_<dataset>_<YYYYMMDD>_<HH>_<step:03d>.parquet
      One row per station, with the columns stnid, latitude, longitude, obs, and one column per forecast value in mm.

Output:
  /ec/vol/ecpoint/verif/scores_vals/crps/tp_<ACC>h/<dataset>/<YYYYMMDDHH>/crps_<dataset>_<YYYYMMDD>_<HH>_<step:03d>.csv
      One row per station, with the columns base_date, base_time, step_s, step_f, stnid, latitude, longitude, crps (mm).

Notes:
  - A lead time is skipped if its pairs file is missing or cannot be read.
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
FC_DATASETS = "ecpoint,ens,aifs_ens"

# ===========================================================
# FUNCTIONS
# ===========================================================
def crps_ensemble(fc, obs):
    """CRPS (mm) of each station from the forecast values fc (stations, M) and the observations obs (stations,).
    NaN where the observation or any forecast value is NaN."""
    n_members = fc.shape[1]
    # Mean absolute difference between the forecast values and the observation
    term1 = np.mean(np.abs(fc - obs[:, None]), axis=1)
    # Half the mean absolute difference over all the pairs of forecast values (i, j)
    term2 = np.sum(np.abs(fc[:, :, None] - fc[:, None, :]), axis=(1, 2)) / (2 * n_members * n_members)
    return term1 - term2


# ===========================================================
# MAIN
# ===========================================================

data_dir = "/ec/vol/ecpoint/verif"
fc_datasets = FC_DATASETS.split(",")
first, last, disc = (int(x) for x in STEPS.split(":"))
step_end_list = list(range(first, last + 1, disc))
base_date_list = pd.date_range(f"{BASE_DATE_START} {BASE_TIME:02d}:00", f"{BASE_DATE_END} {BASE_TIME:02d}:00", freq="D")
in_dir = f"{data_dir}/pairs_obs_fc"
out_dir = f"{data_dir}/scores_vals/crps"

print(f"Computing the CRPS for {', '.join(fc_datasets)} {ACC}-hourly rainfall forecasts")
print(f"Forecast base dates from {base_date_list[0]:%Y-%m-%d} to {base_date_list[-1]:%Y-%m-%d}. "
      f"Run time at {BASE_TIME:02d} UTC. "
      f"Lead times up to t+{step_end_list[-1]}, every {disc} hours.")
print(f"Input directory: {in_dir}")
print(f"Output directory: {out_dir}\n")

for dataset in fc_datasets:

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
            crps = crps_ensemble(fc, obs)

            out = pd.DataFrame({
                "base_date": f"{base_date:%Y%m%d}", "base_time": f"{base_date:%H}", "step_s": step_f - ACC, "step_f": step_f,
                "stnid": pairs["stnid"], "latitude": pairs["latitude"], "longitude": pairs["longitude"],
                "crps": crps,
            })
            path_out = (f"{out_dir}/tp_{ACC}h/{dataset}/{base_date:%Y%m%d%H}/"
                        f"crps_{dataset}_{base_date:%Y%m%d}_{base_date:%H}_{step_f:03d}.csv")
            os.makedirs(os.path.dirname(path_out), exist_ok=True)
            out.to_csv(path_out, index=False, float_format="%.4f")
            done += 1

        msg = f"{dataset:>8} {base_date:%Y-%m-%d %H}: CRPS computed for {done} lead times"
        if skipped:
            msg += f" (lead times skipped for missing or unreadable files: {skipped})"
        print(msg, flush=True)
