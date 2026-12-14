#!/bin/bash
#
# Description:
#   Submits one SLURM job per month on ECS. Each job runs pair_obs_fc.py for all
#   base dates of that month. The script pairs rainfall observations with forecasts
#   at the grid point nearest to each station. See pair_obs_fc.py for details.
#
# Usage:
#   bash submit_pair_obs_fc.sh  # edit the settings below first
#   squeue -u $USER # check the jobs
#
# Input parameters:
#   ACC (integer, in hours): accumulation period.
#   YEAR (integer, YYYY format): year of the forecast base dates.
#   MONTHS (string, MM format, comma-separated, no spaces): months to process, one job each (e.g. "09" or "06,07,08").
#   BASE_TIME (integer, 0-23, in UTC hours): forecast run time.
#   STEPS (string, first:last:disc, in hours): end steps of the accumulation periods (e.g. "12:240:6", from 12 to 240, every 6 hours).
#   FC_DATASETS (string, comma-separated, no spaces): forecast datasets in datasets.yaml (e.g. "ens,aifs_ens,ecpoint").
#   OBS_DATASET (string): observation dataset in datasets.yaml (e.g. "stvl").
#   CODE_DIR (string): directory containing pair_obs_fc.py and datasets.yaml.
#
# Output:
#   /ec/vol/ecpoint/verif/pairs_obs_fc/tp_<acc>h/<dataset>/<YYYYMMDDHH>/
#       pairs_<dataset>_<YYYYMMDD>_<HH>_<step:03d>.parquet
#   Logs: <CODE_DIR>/logs/pair_obs_fc/pair_<YYYYMM>_tp<acc>h.out
#
# Notes:
#   - Runtime: ~2-3 h per job.
#   - Pairs already computed are skipped, so a failed job can simply be resubmitted.

# --------------------------- #
# INPUT PARAMETERS #
# --------------------------- #
ACC=24
YEAR=2026 
MONTHS="11" 
BASE_TIME=0 
STEPS="24:360:24"
FC_DATASETS="ecpoint"
OBS_DATASET="stvl"
CODE_DIR="/home/gbr5213/code/verification"

# -------- #
# MAIN #
# -------- #

log_dir="${CODE_DIR}/logs/pair_obs_fc"
mkdir -p "${log_dir}"

for month in ${MONTHS//,/ }; do
    
    date_start="20261031"
    date_end="20261130"
    #date_start="${YEAR}${month}01"
    #date_end=$(date -d "${date_start} +1 month -1 day" +%Y%m%d)

    sbatch <<EOF
#!/bin/bash -l
#SBATCH --job-name=pair_${YEAR}${month}_${ACC}h
#SBATCH --qos=ef
#SBATCH --time=24:00:00
#SBATCH --mem=8G
#SBATCH --output=${log_dir}/pair_${YEAR}${month}_tp${ACC}h.out
module load python3 ecmwf-toolbox
cd ${CODE_DIR}
python3 pair_obs_fc.py ${CODE_DIR} ${date_start} ${date_end} ${BASE_TIME} ${ACC} ${STEPS} ${FC_DATASETS} ${OBS_DATASET}
EOF
done
