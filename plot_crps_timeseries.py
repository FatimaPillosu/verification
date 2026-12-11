"""
Description:
  Plots the mean CRPS of rainfall forecasts as a function of lead time, over a lat/lon domain. For each dataset, it
  reads the CRPS files made by compute_crps.py (one per base date and lead time, one row per station), keeps the
  stations inside the domain, and averages the CRPS over all the stations and base dates, for each lead time. To
  compare the datasets fairly, only the (base date, lead time, station) cases with a CRPS for ALL the datasets are used.

Usage:
  python3.12 plot_crps_timeseries.py  # edit the settings below first

Input parameters:
  ACC (integer, in hours): accumulation period.
  BASE_DATE_START (string, YYYYMMDD format): first forecast base date.
  BASE_DATE_END (string, YYYYMMDD format): last forecast base date.
  BASE_TIME (integer, 0-23, in UTC hours): forecast run time.
  STEPS (string, first:last:disc, in hours): end steps of the accumulation periods (e.g. "12:240:6", from 12 to 240, every 6 hours).
  FC_LABELS (dictionary): forecast datasets to plot, as dataset: name in the plot (e.g. {"ens": "ECMWF IFS ENS"}). Their colours are in datasets.yaml.
  DOMAIN_NAME (string): name of the domain, used in the file names and the title of the plot.
  LAT_S (float, in degrees north): southern edge of the domain.
  LAT_N (float, in degrees north): northern edge of the domain.
  LON_W (float, in degrees east, between -180 and 180): western edge of the domain.
  LON_E (float, in degrees east, between -180 and 180): eastern edge of the domain.

Input:
  /ec/vol/ecpoint/verif/scores_vals/crps/tp_<ACC>h/<dataset>/<YYYYMMDDHH>/crps_<dataset>_<YYYYMMDD>_<HH>_<step:03d>.csv
      With the columns base_date, base_time, step_s, step_f, stnid, latitude, longitude, crps (mm).

Output:
  /ec/vol/ecpoint/verif/scores_vals/crps/tp_<ACC>h/crps_timeseries_tp<ACC>h_<domain>_<BASE_DATE_START>_<BASE_DATE_END>_<BASE_TIME:02d>utc.csv
      One row per lead time (lead_time_h), one column per dataset (mean CRPS, mm) and the number of cases (n_cases)
      used in the mean.
  /ec/vol/ecpoint/verif/scores_plots/crps/crps_timeseries_tp<ACC>h_<domain>_<BASE_DATE_START>_<BASE_DATE_END>_<BASE_TIME:02d>utc.png
      The plot of the mean CRPS against lead time.

Notes:
  - A (base date, lead time) is not used if the file of any dataset is missing or empty.
  - If the output table already exists with the same datasets and lead times, it is read instead of recomputed, and only
    the plot is made. Delete the table to recompute it (e.g. after new CRPS files are made).
"""

import os
import sys
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import yaml

# ===========================================================
# INPUT PARAMETERS
# ===========================================================
ACC = 24
BASE_DATE_START = "20260601"
BASE_DATE_END = "20260630"
BASE_TIME = 0
STEPS = "24:360:24"
FC_LABELS = {"ens": "ECMWF IFS ENS", "aifs_ens": "ECMWF AIFS ENS", "ecpoint": "ECPOINT"}
DOMAIN_NAME = "tropics"
LAT_S = -30
LAT_N = 30
LON_W = -180
LON_E = 180

# ===========================================================
# FUNCTIONS
# ===========================================================
def write_runs(ax, runs, xy, offset, fontsize):
    """Write the runs of text (text, weight) on one line, one after the other, starting at xy (axes fraction)
    shifted by offset (points). Used to mix bold and normal text on the same line. Returns the text of each run."""
    previous, texts = None, []
    for text, weight in runs:
        if previous is None:
            previous = ax.annotate(text, xy=xy, xycoords="axes fraction", xytext=offset, textcoords="offset points",
                                   ha="left", va="bottom", fontsize=fontsize, fontweight=weight)
        else:
            previous = ax.annotate(text, xy=(1, 0), xycoords=previous, xytext=(0, 0), textcoords="offset points",
                                   ha="left", va="bottom", fontsize=fontsize, fontweight=weight)
        texts.append(previous)
    return texts


# ===========================================================
# MAIN
# ===========================================================

data_dir = "/ec/vol/ecpoint/verif"
fc_datasets = list(FC_LABELS)
with open(f"{os.path.dirname(os.path.abspath(__file__))}/datasets.yaml") as f:
    dataset_config = yaml.safe_load(f)["datasets"]
missing = [d for d in fc_datasets if "colour" not in dataset_config.get(d, {})]
if missing:
    sys.exit(f"No colour for {', '.join(missing)} in datasets.yaml")
first, last, disc = (int(x) for x in STEPS.split(":"))
step_end_list = list(range(first, last + 1, disc))
base_date_list = pd.date_range(f"{BASE_DATE_START} {BASE_TIME:02d}:00", f"{BASE_DATE_END} {BASE_TIME:02d}:00", freq="D")
in_dir = f"{data_dir}/scores_vals/crps"
plots_dir = f"{data_dir}/scores_plots"
path_table = f"{in_dir}/tp_{ACC}h/crps_timeseries_tp{ACC}h_{DOMAIN_NAME}_{BASE_DATE_START}_{BASE_DATE_END}_{BASE_TIME:02d}utc.csv"
path_plot = f"{plots_dir}/crps/crps_timeseries_tp{ACC}h_{DOMAIN_NAME}_{BASE_DATE_START}_{BASE_DATE_END}_{BASE_TIME:02d}utc.png"

print(f"Plotting the mean CRPS of {', '.join(fc_datasets)} {ACC}-hourly rainfall forecasts")
print(f"Domain '{DOMAIN_NAME}': latitude {LAT_S} to {LAT_N}, longitude {LON_W} to {LON_E}")
print(f"Forecast base dates from {base_date_list[0]:%Y-%m-%d} to {base_date_list[-1]:%Y-%m-%d}. "
      f"Run time at {BASE_TIME:02d} UTC. "
      f"Lead times up to t+{step_end_list[-1]}, every {disc} hours.")
print(f"Input directory: {in_dir}\n")

if os.path.exists(path_table):
    # Reuse the table only if it has the same datasets and lead times, otherwise the means would not be comparable
    mean = pd.read_csv(path_table, index_col="lead_time_h")
    if set(mean.columns) == set(fc_datasets) | {"n_cases"} and list(mean.index) == step_end_list:
        print(f"Mean CRPS already computed, read from {path_table} (delete it to recompute)")
    else:
        mean = None
        print(f"{path_table} has other datasets or lead times: recomputing")
else:
    mean = None

if mean is None:
    # Memory-light approach: process one (base date, lead time) at a time. The files of all the datasets are read, restricted
    # to the domain, merged (inner join on station) and only the running sum and count of the CRPS per lead time are kept.
    sum_crps = {step_f: pd.Series(0.0, index=fc_datasets) for step_f in step_end_list}
    n_cases = {step_f: 0 for step_f in step_end_list}
    stations = set()
    n_missing_files = {dataset: 0 for dataset in fc_datasets}

    for base_date in base_date_list:

        done = 0

        for step_f in step_end_list:

            merged = None
            for dataset in fc_datasets:
                path_in = (f"{in_dir}/tp_{ACC}h/{dataset}/{base_date:%Y%m%d%H}/"
                           f"crps_{dataset}_{base_date:%Y%m%d}_{base_date:%H}_{step_f:03d}.csv")
                if not os.path.exists(path_in) or os.path.getsize(path_in) == 0:  # missing or empty file
                    n_missing_files[dataset] += 1
                    merged = None
                    break

                crps = pd.read_csv(path_in, usecols=["stnid", "latitude", "longitude", "crps"],
                                   dtype={"stnid": str, "latitude": "float32", "longitude": "float32", "crps": "float64"})
                in_domain = crps["latitude"].between(LAT_S, LAT_N) & crps["longitude"].between(LON_W, LON_E)
                crps = crps.loc[in_domain, ["stnid", "crps"]].rename(columns={"crps": dataset})
                merged = crps if merged is None else merged.merge(crps, on="stnid", how="inner")

            if merged is None:  # a file is missing for at least one dataset: no case for this base date and lead time
                continue

            merged = merged.dropna()
            sum_crps[step_f] += merged[fc_datasets].sum()
            n_cases[step_f] += len(merged)
            stations.update(merged["stnid"])
            done += 1
            del merged

        print(f"{base_date:%Y-%m-%d %H}: {done} lead times with a CRPS for all the datasets", flush=True)

    print(f"\nMissing or empty files: {n_missing_files}")
    print(f"Cases with a CRPS for all the datasets: {sum(n_cases.values())} ({len(stations)} stations)")

    # Mean CRPS over all the stations and base dates, for each lead time
    mean = pd.DataFrame({step_f: sum_crps[step_f] / n_cases[step_f] if n_cases[step_f] else float("nan")
                         for step_f in step_end_list}).T
    mean["n_cases"] = pd.Series(n_cases)
    mean.index.name = "lead_time_h"

    os.makedirs(os.path.dirname(path_table), exist_ok=True)
    mean.to_csv(path_table, float_format="%.4f")
    print(f"Mean CRPS saved in {path_table}")

# Plot
colours = {FC_LABELS[dataset]: dataset_config[dataset]["colour"] for dataset in fc_datasets}
mean_plot = mean[fc_datasets].rename(columns=FC_LABELS)

sns.set_theme(style="whitegrid", context="notebook")
fig, ax = plt.subplots(figsize=(16, 9))
sns.lineplot(data=mean_plot, palette=colours, marker="o", markersize=9, linewidth=3.5, dashes=False, ax=ax)
# The y-axis does not start at 0: it goes from 15% of the range of the values below the lowest value to 15% above the
# highest, so the lines do not touch the frame (the CRPS cannot be negative, so the lower limit is at least 0)
y_min, y_max = mean_plot.min().min(), mean_plot.max().max()
y_pad = 0.15 * (y_max - y_min) if y_max > y_min else 0.15 * y_max
ax.set(ylim=(max(0, y_min - y_pad), y_max + y_pad), xlim=(step_end_list[0] - ACC, step_end_list[-1] + ACC))
ax.set_xlabel(f"End step of the {ACC}-hourly accumulation periods", fontsize=20, labelpad=16)
ax.set_ylabel("Mean CRPS (mm)", fontsize=20, labelpad=16)
ax.tick_params(labelsize=18)
ax.set_xticks(mean_plot.index)

# Above the plot, from the top down: the title and the legend in one line. The title is the accumulation period and the domain name (large)
# followed by its coordinates (not bold), and the dates and time on a separate line, with a thick black vertical line
# on its left. Heights are in points above the top of the plot.
ax.legend(title=None, frameon=False, fontsize=18, ncol=len(fc_datasets), loc="lower left",
          bbox_to_anchor=(0, 1), borderpad=0.2, borderaxespad=0.3)
text_x, dates_y = 16, 46
dates = write_runs(ax, [("Basedates: ", "normal"), (f"{base_date_list[0]:%Y-%m-%d}", "bold"), (" to ", "normal"),
                        (f"{base_date_list[-1]:%Y-%m-%d}", "bold"), (", Basetime: ", "normal"),
                        (f"{BASE_TIME:02d} UTC", "bold")], (0, 1), (text_x, dates_y), 18)[0]
title = write_runs(ax, [(f"{ACC}h TP", "bold"), (" - ", "normal"), (DOMAIN_NAME.upper(), "bold")],
                   (0, 1), (text_x, dates_y + 28), 26)
ax.annotate(f"(lat: {LAT_S} to {LAT_N}, lon: {LON_W} to {LON_E})", xy=(1, 0), xycoords=title[-1], xytext=(12, 0),
            textcoords="offset points", ha="left", va="bottom", fontsize=18)
fig.tight_layout()

# The vertical line covers the title and the dates (known once the figure is laid out)
fig.canvas.draw()
to_axes = ax.transAxes.inverted()
y_bottom = dates.get_window_extent().transformed(to_axes).y0
y_top = title[0].get_window_extent().transformed(to_axes).y1
ax.add_line(Line2D([0, 0], [y_bottom, y_top], color="black", linewidth=7, solid_capstyle="butt", clip_on=False,
                   transform=ax.transAxes))

os.makedirs(os.path.dirname(path_plot), exist_ok=True)
fig.savefig(path_plot, dpi=150)
print(f"Plot saved in {path_plot}")
plt.show()
