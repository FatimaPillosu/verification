"""
Plots the mean CRPS for different forecasts as a function of lead time, over a lat/lon domain.

For each dataset, it reads the CRPS files (one per base date and lead time, one row per station), keeps only the
stations inside the domain [LatS, LatN] x [LonW, LonE], and averages the CRPS over all the stations and base dates,
for each lead time. To compare the datasets fairly, only the (base date, lead time, station) cases with a CRPS for
ALL the datasets are used.

Input:  <InDir>/<dataset>/<YYYYMMDDHH>/crps_<dataset>_<YYYYMMDD>_<HH>_<step:03d>.csv
        with the columns base_date, base_time, step_s, step_f, stnid, latitude, longitude, crps (mm).
Output: <OutTable>, with one row per lead time (lead_time_h), one column per dataset (mean CRPS, mm) and the number
        of cases (n_cases) used in the mean.
        <PlotFile>, the plot of the mean CRPS against lead time.

Run with: python3.12 plot_crps_leadtime.py
"""

import os
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt

# INPUT PARAMETERS
Acc = 12
BaseDateStart = "20260601"
BaseDateEnd = "20260831"
BaseTime = 0
StepEndList = list(range(12, 241, 6))
#Labels = {"ens": ("IFS ENS", "#2a78d6"), "ecpoint": ("ecPoint", "#eb6834"), "aifs_ens": ("aifs_ens", "#90EE90")}
Labels = {"ens": ("IFS ENS", "#2a78d6"), "ecpoint": ("ecPoint", "#eb6834")}
DomainName = "global"
LatS, LatN = -90, 90   # degrees north
LonW, LonE = -180, 180   # degrees east, between -180 and 180 (as in the CRPS files)
RootDir = "/home/gbr5213/ecpoint_dev/research/oxford/verif_africa"
InDir = f"{RootDir}/data/crps/tp_{Acc}h"
OutTable = f"{RootDir}/data/crps/tp_{Acc}h/{DomainName}/crps_by_lead_time_tp_{Acc}h_{BaseDateStart}_{BaseDateEnd}.csv"
PlotFile = f"{RootDir}/plots/crps/crps_leadtime_tp_{Acc}h_{DomainName}_{BaseDateStart}_{BaseDateEnd}.png"
###########################################################################################

base_date_list = pd.date_range(f"{BaseDateStart} {BaseTime:02d}:00", f"{BaseDateEnd} {BaseTime:02d}:00", freq="D")
print(f"Domain '{DomainName}': latitude {LatS} to {LatN}, longitude {LonW} to {LonE}")

# Memory-light approach: process one (base date, lead time) at a time. The files of all the datasets are read, restricted
# to the domain, merged (inner join on station) and only the running sum and count of the CRPS per lead time are kept.
datasets = list(Labels)
sum_crps = {step_f: pd.Series(0.0, index=datasets) for step_f in StepEndList}
n_cases = {step_f: 0 for step_f in StepEndList}
stations = set()
n_missing_files = {dataset: 0 for dataset in datasets}

for base_date in base_date_list:
    for step_f in StepEndList:

        print(f"{base_date:%Y-%m-%d} at {base_date:%H} UTC, end period t+{step_f}")
        merged = None
        for dataset in datasets:
            path_in = f"{InDir}/{dataset}/{base_date:%Y%m%d%H}/crps_{dataset}_{base_date:%Y%m%d}_{base_date:%H}_{step_f:03d}.csv"
            if not os.path.exists(path_in) or os.path.getsize(path_in) == 0:  # missing or empty file
                n_missing_files[dataset] += 1
                merged = None
                break

            crps = pd.read_csv(path_in, usecols=["stnid", "latitude", "longitude", "crps"],
                               dtype={"stnid": str, "latitude": "float32", "longitude": "float32", "crps": "float64"})
            in_domain = crps["latitude"].between(LatS, LatN) & crps["longitude"].between(LonW, LonE)
            crps = crps.loc[in_domain, ["stnid", "crps"]].rename(columns={"crps": dataset})
            merged = crps if merged is None else merged.merge(crps, on="stnid", how="inner")

        if merged is None:  # a file is missing for at least one dataset: no case for this base date and lead time
            continue

        merged = merged.dropna()
        sum_crps[step_f] += merged[datasets].sum()
        n_cases[step_f] += len(merged)
        stations.update(merged["stnid"])
        del merged

print(f"Missing or empty files: {n_missing_files}")
print(f"Cases with a CRPS for all the datasets: {sum(n_cases.values())} ({len(stations)} stations)")

# Mean CRPS over all the stations and base dates, for each lead time
mean = pd.DataFrame({step_f: sum_crps[step_f] / n_cases[step_f] if n_cases[step_f] else float("nan")
                     for step_f in StepEndList}).T
mean["n_cases"] = pd.Series(n_cases)
mean.index.name = "lead_time_h"

os.makedirs(os.path.dirname(OutTable), exist_ok=True)
mean.to_csv(OutTable, float_format="%.4f")
print(f"Mean CRPS saved in {OutTable}")

# Plot
names = {ds: name for ds, (name, _) in Labels.items()}
colours = {name: colour for name, colour in Labels.values()}
mean_plot = mean[list(Labels)].rename(columns=names)

sns.set_theme(style="whitegrid", context="notebook")
fig, ax = plt.subplots(figsize=(16, 9))
sns.lineplot(data=mean_plot, palette=colours, marker="o", dashes=False, ax=ax)
ax.set(ylim=(0, None), xlabel=f"Lead time: end of the {Acc}-hour period (h)", ylabel="Mean CRPS (mm)")
ax.set_title(f"{DomainName.capitalize()} (lat {LatS} to {LatN}, lon {LonW} to {LonE}), "
             f"{base_date_list[0]:%Y-%m-%d} to {base_date_list[-1]:%Y-%m-%d}, {BaseTime:02d} UTC")
ax.set_xticks(mean_plot.index)
ax.legend(title=None, frameon=False)
sns.despine()
fig.tight_layout()

os.makedirs(os.path.dirname(PlotFile), exist_ok=True)
fig.savefig(PlotFile, dpi=150)
print(f"Plot saved in {PlotFile}")
plt.show()
