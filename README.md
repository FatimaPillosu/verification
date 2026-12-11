# Verification of rainfall forecasts against point observations

The scripts in this directory should be run in the following order.

## 1. `datasets.yaml`: where the data are

`datasets.yaml` holds the paths of the forecasts and observations to verify, and says how to read them. A forecast or observation dataset has to be listed here before it can be paired. To verify a new dataset, add an entry under `datasets` (forecasts) or `observations`.

## 2. `submit_pair_obs_fc.sh`: pair forecasts with observations

`submit_pair_obs_fc.sh` sends jobs to the HPC (one job per month) that run `pair_obs_fc.py`. That script pairs each forecast with the observations at the stations. Set the INPUT PARAMETERS at the top of `submit_pair_obs_fc.sh` (year, months, base time, accumulation period, steps, forecast and observation datasets), then run on ECS:

```bash
cd $CODEDIR
./submit_pair_obs_fc.sh
squeue -u $USER   # check the jobs
```

The output is one parquet file of forecast-observation pairs for each dataset, base date and lead time. Pairs that already exist are not computed again, so a failed job can simply be submitted again.

## 3. `compute_[score].py`: compute the scores

Run `compute_[score].py` for the score you want, after setting the INPUT PARAMETERS at the top of the script. Each script reads the pairs from step 2.

| Script | Score |
|---|---|
| `compute_crps.py` | CRPS (Continuous Ranked Probability Score) |
| `compute_rel_diag.py` | Data for the reliability diagrams |

```bash
module load python3
python3 compute_[score].py
```

## 4. `plot_[score]_[plot-type].py`: plot the results

To plot the verification results, run `plot_[score]_[plot-type].py` for the score and type of plot you want, after setting the INPUT PARAMETERS at the top of the script. Each script reads the output of the `compute_[score].py` script for the same score.

| Script | Plot |
|---|---|
| `plot_crps_leadtime.py` | Mean CRPS against lead time, over a lat/lon domain |
| `plot_rel_diagram.py` | Reliability diagrams, one figure per lead time |

```bash
python3.12 plot_[score]_[plot-type].py
```
