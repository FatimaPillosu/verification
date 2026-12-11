"""
Description:
  Pairs rainfall observations with forecasts at the stations. For each forecast
  dataset, base date and lead time, the script:
    - reads the rainfall observations accumulated over [step - acc, step] and keeps
      the stations with a valid observation;
    - reads the forecast rainfall for the same period at the grid point nearest to
      each station (for forecasts accumulated from t+0, as the difference of the two
      steps) and converts it to mm.
  The paths of the forecast and observation files, and how to read them, come from
  datasets.yaml in the code directory.

Usage:
  python3 pair_obs_fc.py <code_dir> <base_date_start> <base_date_end> <base_time> <acc> <steps> <fc_datasets> <obs_dataset>
  e.g. python3 pair_obs_fc.py /home/gbr5213/code/verification 20260401 20260430 0 24 24:360:24 ens,aifs_ens,ecpoint stvl
  Usually run one month per job through submit_pair_obs_fc.sh.

Input parameters (from the command line):
  code_dir (string): directory containing pair_obs_fc.py and datasets.yaml.
  base_date_start (string, YYYYMMDD format): first forecast base date.
  base_date_end (string, YYYYMMDD format): last forecast base date.
  base_time (integer, 0-23, in UTC hours): forecast run time.
  acc (integer, in hours): accumulation period.
  steps (string, first:last:disc, in hours): end steps of the accumulation periods (e.g. "24:360:24", from 24 to 360, every 24 hours).
  fc_datasets (string, comma-separated, no spaces): forecast datasets in datasets.yaml (e.g. "ens,aifs_ens,ecpoint").
  obs_dataset (string): observation dataset in datasets.yaml (e.g. "stvl").

Output:
  /ec/vol/ecpoint/verif/pairs_obs_fc/tp_<acc>h/<dataset>/<YYYYMMDDHH>/
      pairs_<dataset>_<YYYYMMDD>_<HH>_<step:03d>.parquet
  One file per dataset, base date and lead time, with one row per station and the
  columns stnid, latitude, longitude, obs, and one column per forecast value in mm,
  named by the dataset prefix in datasets.yaml and the member or percentile number
  (e.g. m0..m50 for ens, p1..p99 for ecpoint).

Notes:
  - A lead time is skipped if a file is missing or cannot be read.
  - Pairs already computed are skipped, so a failed run can simply be repeated.
"""
import os
import sys
import time
from datetime import timedelta
import numpy as np
import pandas as pd
import yaml
import metview as mv

# --------------------------- #
# INPUT PARAMETERS #
# --------------------------- #
usage = ("Usage: python3 pair_obs_fc.py <code_dir> <base_date_start> <base_date_end> <base_time> <acc> <steps> <fc_datasets> <obs_dataset>\n"
         "Example: python3 pair_obs_fc.py /home/gbr5213/code/verification 20260401 20260430 0 24 24:360:24 ens,aifs_ens,ecpoint stvl")
if len(sys.argv) != 9:
    sys.exit(usage)
code_dir = sys.argv[1]
base_date_start = sys.argv[2]
base_date_end = sys.argv[3]
steps = sys.argv[6]
fc_datasets = [d for d in sys.argv[7].split(",") if d]
obs_dataset = sys.argv[8]
try:
    base_time = int(sys.argv[4])
    acc = int(sys.argv[5])
    first, last, disc = (int(x) for x in steps.split(":"))
except ValueError:
    sys.exit("base_time and acc must be integers (hours) and the steps must be first:last:disc, e.g. 24:360:24\n" + usage)


# ----------- #
# FUNCTIONS #
# ----------- #
def make_dirs(path):
    """Create the directory path and any missing parent, each with 775 permissions.
    os.makedirs alone is not enough: its mode is reduced by the user's umask, so each new directory is chmod-ed."""
    if os.path.isdir(path):
        return
    make_dirs(os.path.dirname(path))
    try:
        os.mkdir(path)
    except FileExistsError:  # created at the same time by another job
        return
    os.chmod(path, 0o775)


def fc_groups(cfg, base, step_s, step_f):
    """Forecast file groups to add and to subtract to get the rainfall in [step_s, step_f]."""
    def group(**kw):
        files = cfg["fc_file"]
        files = [files] if isinstance(files, str) else files
        return [f.format(data_dir=data_dir, base=base, acc=acc, **kw) for f in files]
    if cfg.get("period_files"):  # one file per accumulation period
        return [group(start=step_s, end=step_f, step=step_f)], []
    plus = [group(step=step_f)]
    minus = [group(step=step_s)] if cfg["acc_from_t0"] and step_s > 0 else []
    return plus, minus


def get_numbers(fs, cfg):
    """Identifier of each field: the GRIB "number", the key given by number_key, or 1..N in storage order if number_key is "order"."""
    key = cfg.get("number_key", "number")
    if key == "order":  # no key in the GRIB: 1, 2, ... in the order the fields are stored
        return list(range(1, len(fs) + 1))
    if key == "number":
        return mv.grib_get_long(fs, "number")
    return [int(float(str(v).split(":")[0])) for v in mv.grib_get(fs, key)]


def read_group(paths):
    """Read one or more GRIB files as a single fieldset."""
    fs = [mv.read(p) for p in paths]
    return fs[0] if len(fs) == 1 else mv.merge(*fs)


# -------- #
# MAIN #
# -------- #

# Lead times and base dates
step_end_list = list(range(first, last + 1, disc))
if not step_end_list:
    sys.exit(f"Empty list of steps from '{steps}'")
base_date_list = pd.date_range(f"{base_date_start} {base_time:02d}:00", f"{base_date_end} {base_time:02d}:00", freq="D")

# Where the data are and how to read them
with open(f"{code_dir}/datasets.yaml") as f:
    config = yaml.safe_load(f)
unknown = [d for d in fc_datasets if d not in config["datasets"]]
if unknown:
    sys.exit(f"Unknown dataset(s) {', '.join(unknown)}. Available: {', '.join(config['datasets'])}")
if obs_dataset not in config["observations"]:
    sys.exit(f"Unknown observation dataset '{obs_dataset}'. Available: {', '.join(config['observations'])}")
data_dir = config["data_dir"]
dataset_config = config["datasets"]
obs_config = config["observations"][obs_dataset]
if obs_config["type"] != "point":
    sys.exit(f"Observation dataset {obs_dataset} is of type {obs_config['type']}: only point observations are supported")
obs_file = obs_config["obs_file"]

# Where the outputs will be stored
out_dir = "/ec/vol/ecpoint/verif/pairs_obs_fc"
print(f"Pairing {', '.join(fc_datasets)} {acc}-hourly rainfall forecasts with the {obs_dataset} observations")
print(f"Forecast base dates from {base_date_list[0]:%Y-%m-%d} to {base_date_list[-1]:%Y-%m-%d}. "
      f"Run time at {base_time:02d} UTC. "
      f"Lead times up to t+{step_end_list[-1]}, every {disc} hours.")
print(f"Output directory: {out_dir}/tp_{acc}h/\n")

# Pair the forecasts and the observations for each dataset, base date and lead time
for dataset in fc_datasets:

    cfg = dataset_config[dataset]

    for base_date in base_date_list:

        t0 = time.time()
        done, skipped = 0, []

        for step_f in step_end_list:

            step_s = step_f - acc
            path_out = (f"{out_dir}/tp_{acc}h/{dataset}/{base_date:%Y%m%d%H}/"
                        f"pairs_{dataset}_{base_date:%Y%m%d}_{base_date:%H}_{step_f:03d}.parquet")
            if os.path.exists(path_out):
                continue

            # Input files: the observations and the forecast groups to add (+) and subtract (-).
            # A group is the list of GRIB files holding one set of fields (e.g. control + perturbed members).
            path_obs = obs_file.format(data_dir=data_dir, acc=acc, vt=base_date + timedelta(hours=step_f))
            plus, minus = fc_groups(cfg, base_date, step_s, step_f)
            paths = [path_obs] + [p for g in plus + minus for p in g]
            if not all(os.path.exists(p) for p in paths):
                skipped.append(step_f)
                continue

            try:
                # Stations with a valid observation (missing values are 3e+38 in the geopoints files)
                obs = mv.remove_missing_values(mv.read(path_obs))
                lats, lons = obs.latitudes(), obs.longitudes()

                # Forecast fields at the nearest grid points: (fields, stations)
                fc_f = read_group(plus[0])
                numbers = cfg["fixed_numbers"] if "fixed_numbers" in cfg else get_numbers(fc_f, cfg)
                tp = np.atleast_2d(mv.nearest_gridpoint(fc_f, lats, lons))
                for sign, groups in ((1, plus[1:]), (-1, minus)):
                    for g in groups:
                        fc_o = read_group(g)
                        if "fixed_numbers" not in cfg and get_numbers(fc_o, cfg) != numbers:
                            raise ValueError("the forecast files do not contain the same fields")
                        tp = tp + sign * np.atleast_2d(mv.nearest_gridpoint(fc_o, lats, lons))
            except Exception as e:  # unreadable or inconsistent file: skip this lead time
                print(f"{dataset:>12} {base_date:%Y-%m-%d %H}: t+{step_f} skipped ({e})")
                skipped.append(step_f)
                continue

            # Small negative values can appear from the GRIB packing of the two accumulated fields
            tp = np.maximum(tp * cfg["factor"], 0)

            # Save the pairs: one row per station, one column per forecast field
            pairs = obs.to_dataframe()[["stnid", "latitude", "longitude", "value_0"]].rename(columns={"value_0": "obs"})
            fields = pd.DataFrame(tp.T, columns=[f"{cfg['prefix']}{int(n)}" for n in numbers])
            make_dirs(os.path.dirname(path_out))  # new directories with 775 permissions
            pd.concat([pairs, fields], axis=1).to_parquet(path_out, index=False)
            os.chmod(path_out, 0o775)  # same permissions as the directories
            done += 1

        msg = f"{dataset:>12} {base_date:%Y-%m-%d %H}: {done} lead times paired, {time.time() - t0:.0f} s"
        if skipped:
            msg += f" (lead times skipped for missing or unreadable files: {skipped})"
        print(msg, flush=True)
