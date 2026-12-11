#!/bin/bash
# Submits one ECS batch job per month to run pair_obs_fc.py, so that all the months are computed at the same time.
# Each job pairs all the base dates of its month, with the settings below (passed to pair_obs_fc.py on the
# command line, CodeDir first).
#
# What pair_obs_fc.py does: for each forecast dataset, base date and lead time, it reads the rainfall observations
# accumulated over the period [step - Acc, step] and keeps the stations with a valid observation. It reads the
# forecast rainfall for the same period, at the grid point nearest to each station (for forecasts accumulated from
# t+0, as the difference of the two steps). It converts the forecasts to mm. The paths of the forecast and
# observation files, and how to read them, are taken from datasets.yaml in CodeDir. A lead time is skipped if a file
# is missing or cannot be read.
#
# Output files, in /ec/vol/ecpoint/verif/pairs_obs_fc/ (OUT_DIR in pair_obs_fc.py):
#   /ec/vol/ecpoint/verif/pairs_obs_fc/tp_<Acc>h/<dataset>/<YYYYMMDDHH>/pairs_<dataset>_<YYYYMMDD>_<HH>_<step:03d>.parquet
#   with one row per station and the columns stnid, latitude, longitude, obs, and one column per forecast value
#   in mm, named by the dataset prefix in datasets.yaml and the member or percentile number (e.g. m0..m50 for ens,
#   p1..p99 for ecpoint).
# Log files (one per job): <CodeDir>/logs/pair_obs_fc/pair_<YYYYMM>_tp<Acc>h.out
#
# A job takes about 10 hours (about 20 minutes per base date, mostly reading the ens files). The pairs already
# computed are not recomputed, so a job that fails can simply be submitted again.
#
# Run on ECS with: bash submit_pair_obs_fc.sh
# Check the jobs with: squeue -u $USER

# INPUT PARAMETERS
Year=2026  # year of the forecast base dates
Months="09"  # months to submit, one job each
BaseTime=0  # forecast run time (UTC hour)
Acc=12  # accumulation period (hours)
Steps=12:240:6  # end of the accumulation periods, as first:last:by (hours)
Datasets=aifs_ens  # forecast datasets, comma-separated, no spaces (e.g. ens,aifs_ens,ecpoint)
ObsDataset=stvl  # observation dataset
CodeDir=/home/gbr5213/code/verif
###########################################################################################


# Set the directory for the logs
LogDir=${CodeDir}/logs/pair_obs_fc  # one log file per job
mkdir -p ${LogDir}

for Month in ${Months}; do

    # First and last day of the month
    DateS=${Year}${Month}01
    DateF=$(date -d "${DateS} +1 month -1 day" +%Y%m%d)

    # The job script is given to sbatch between the two EOF lines
    sbatch <<EOF
#!/bin/bash -l
#SBATCH --job-name=pair_${Year}${Month}_${Acc}h
#SBATCH --qos=ef
#SBATCH --time=24:00:00
#SBATCH --mem=8G
#SBATCH --output=${LogDir}/pair_${Year}${Month}_tp${Acc}h.out
module load python3 ecmwf-toolbox
cd ${CodeDir}
python3 pair_obs_fc.py ${CodeDir} ${DateS} ${DateF} ${BaseTime} ${Acc} ${Steps} ${Datasets} ${ObsDataset}
EOF

done
