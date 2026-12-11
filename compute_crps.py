"""
Computes the CRPS (Continuous Ranked Probability Score) of rainfall forecasts against rain gauge observations. 
 
For each dataset in DATASETS, each forecast base date from BASE_DATE_START to BASE_DATE_END (at BASE_TIME) and each
lead time in STEP_END_LIST, the CRPS is computed at every station using the following equation:
    CRPS = 1/M * sum_i |x_i - y|  -  1/(2 M^2) * sum_i sum_j |x_i - x_j|
The first term is the mean absolute difference between the forecast values and the observation, the second is half the
mean absolute difference between all the pairs of forecast values. The CRPS is NaN where the observation or any
forecast value is missing.
 
Input parameters:
    ACC (integer, hours): accumulation period of the rainfall forecasts and observations.
    BASE_DATE_START (string, YYYYMMDD): first forecast base date.
    BASE_DATE_END (string, YYYYMMDD): last forecast base date.
    BASE_TIME (integer, 0 to 23, UTC): forecast base time.
    STEP_END_LIST (list of integers, hours): end steps of the accumulation periods.
    DATASETS (list of strings): name of the rainfall forecast datasets to verify. The names must match the column names in the input parquet files.
    ROOT_DIR (string, path): root directory.
    IN_DIR (string, path): relative path of the input directory.
    OUT_DIR (string, path): relative path of the output directory.
 
Input:  <IN_DIR>/tp_<ACC>h/<dataset>/<YYYYMMDDHH>/pairs_<dataset>_<YYYYMMDDHH>_<step:03d>.parquet
        with one row per station and the columns stnid, latitude, longitude, obs, and one column per rainfall forecast
        value in mm.
Output: <OUT_DIR>/tp_<ACC>h/<dataset>/<YYYYMMDDHH>/crps_<dataset>_<YYYYMMDD>_<HH>_<step:03d>.csv
        with one row per station and the columns base_date, base_time, step_s, step_f, stnid, latitude, longitude,
        crps (mm). 
 
Run on ECS with:
    module load python3
    python3 crps_by_lead_time.py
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
DATASETS = ["ecpoint", "ens", "aifs_ens"]
ROOT_DIR = "/home/gbr5213/ecpoint_dev/research/oxford/verif_africa"
IN_DIR = f"{ROOT_DIR}/data/pairs"
OUT_DIR = f"{ROOT_DIR}/data/crps"
# ===========================================================

base_date_list = pd.date_range(f"{BASE_DATE_START} {BASE_TIME:02d}:00", f"{BASE_DATE_END} {BASE_TIME:02d}:00", freq="D")

print(f"Computing the CRPS for {', '.join(DATASETS)} {ACC}-hourly rainfall forecasts")
print(f"Forecast base dates from {base_date_list[0]:%Y-%m-%d} to {base_date_list[-1]:%Y-%m-%d}. "
      f" Run time at {BASE_TIME:02d} UTC. "
      f"Lead times up to t+{STEP_END_LIST[-1]}, every {STEP_END_LIST[1]-STEP_END_LIST[0]} hours.")
print(f"Input directory: {IN_DIR}")
print(f"Output directory: {OUT_DIR}\n")

path_table = f"{OUT_DIR}/tp_{ACC}h/crps_by_lead_time_{BASE_DATE_START}_{BASE_DATE_END}.csv"
mean_crps = pd.DataFrame(index=pd.Index(STEP_END_LIST, name="lead_time_h"))  # one row per lead time, one column per dataset

# Compute the CRPS for each dataset, base date and time, and lead time
for dataset in DATASETS:
    
    crps_sum = pd.Series(0.0, index=STEP_END_LIST)
    crps_count = pd.Series(0, index=STEP_END_LIST)
 
    for base_date in base_date_list:
        
        skipped = [] # Read only the files for the lead times that exist.
        print(" ")
        
        for step_f in STEP_END_LIST:
            
            print(f"Computing CRPS for {dataset} - {base_date:%Y-%m-%d} at {base_date:%H} UTC, for end period t+{step_f} ...")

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

            # Compute the CRPS for each station (NaN if the observation or any member is NaN)
            # CRPS = (1/M) * sum_i |x_i - y|  -  (1/(2*M^2)) * sum_i sum_j |x_i - x_j|
            fc = pairs.drop(columns=["stnid", "latitude", "longitude", "obs"]).to_numpy(dtype=float)
            obs = pairs["obs"].to_numpy(dtype=float)
            n_members = fc.shape[1]
            term1 = np.mean(np.abs(fc - obs[:, None]), axis=1) # First term: mean absolute difference between the members and the observation
            term2 = np.sum(np.abs(fc[:, :, None] - fc[:, None, :]), axis=(1, 2)) / (2 * n_members * n_members) # Second term: half the mean absolute difference over all pairs of members (i, j), using an array (stations, M, M) of the differences between members (NaN if any member is NaN)
            crps = term1 - term2  # (stations,), mm; NaN where the observation or a member is missing

            # Save the CRPS of each station, base date, lead time, and lead times
            out = pd.DataFrame({
                "base_date": f"{base_date:%Y%m%d}", "base_time": f"{base_date:%H}", "step_s": step_f - ACC, "step_f": step_f,
                "stnid": pairs["stnid"], "latitude": pairs["latitude"], "longitude": pairs["longitude"],
                "crps": crps,
            })
            path_out = (f"{OUT_DIR}/tp_{ACC}h/{dataset}/{base_date:%Y%m%d%H}/"
                        f"crps_{dataset}_{base_date:%Y%m%d}_{base_date:%H}_{step_f:03d}.csv")
            os.makedirs(os.path.dirname(path_out), exist_ok=True)
            out.to_csv(path_out, index=False, float_format="%.4f")