"""
Description:
  Plots the reliability diagrams of rainfall forecasts, one figure per lead time, from the data made by
  compute_rel_diag.py. Each figure has one row per rainfall threshold: the left panel shows the full diagram (0 to 1
  on both axes) and the right panel a zoomed-in version (0 to ZOOM_MAX on both axes). In each panel, the observed
  relative frequency of the event (rainfall >= threshold) is plotted against the forecast probability, with one line
  per dataset. The perfect-reliability diagonal is drawn as a thick grey line, thicker than the lines of the datasets.
  The probability bins are those of each dataset (one per number of forecast values exceeding the threshold), so
  ecpoint (99 percentiles) has more bins than ens and aifs_ens (51 members).

Usage:
  python3.12 plot_rel_diagram.py  # edit the settings below first

Input parameters:
  ACC (integer, in hours): accumulation period.
  BASE_DATE_START (string, YYYYMMDD format): first forecast base date.
  BASE_DATE_END (string, YYYYMMDD format): last forecast base date.
  BASE_TIME (integer, 0-23, in UTC hours): forecast run time.
  STEPS (string, first:last:disc, in hours): end steps of the accumulation periods (e.g. "24:360:24", from 24 to 360, every 24 hours).
  THRESHOLDS (string, comma-separated, no spaces, in mm): rainfall thresholds defining the events (e.g. "0.2,5,10,25").
  ZOOM_MAX (float, between 0 and 1): upper limit of both axes in the zoomed-in panels.
  FC_LABELS (dictionary): forecast datasets to plot, as dataset: (name in the plot, colour).

Input:
  /ec/vol/ecpoint/verif/scores_vals/rel_diag/tp_<ACC>h/rel_diag_by_lead_time_<dataset>_<BASE_DATE_START>_<BASE_DATE_END>.csv
      Made by compute_rel_diag.py, with the columns lead_time_h, threshold (mm), n_exceed, prob, n_fc, n_obs, obs_freq.

Output:
  /ec/vol/ecpoint/verif/scores_plots/rel_diag/rel_diagram_tp_<ACC>h_<BASE_DATE_START>_<BASE_DATE_END>_<step:03d>.png
      One file per lead time.
"""

import os
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt

# ===========================================================
# INPUT PARAMETERS
# ===========================================================
ACC = 24
BASE_DATE_START = "20260901"
BASE_DATE_END = "20260901"
BASE_TIME = 0
STEPS = "24:360:24"
THRESHOLDS = "0.2,5,10,25"
ZOOM_MAX = 0.2
FC_LABELS = {"ens": ("IFS ENS", "#2a78d6"), "ecpoint": ("ecPoint", "#eb6834"), "aifs_ens": ("aifs_ens", "#90EE90")}

# ===========================================================
# MAIN
# ===========================================================

data_dir = "/ec/vol/ecpoint/verif"
fc_datasets = list(FC_LABELS)
thresholds = [float(x) for x in THRESHOLDS.split(",")]
first, last, disc = (int(x) for x in STEPS.split(":"))
step_end_list = list(range(first, last + 1, disc))
in_dir = f"{data_dir}/scores_vals/rel_diag"
out_dir = f"{data_dir}/scores_plots/rel_diag"

print(f"Plotting the reliability diagrams of {', '.join(fc_datasets)} {ACC}-hourly rainfall forecasts")
print(f"Forecast base dates from {BASE_DATE_START} to {BASE_DATE_END}. Run time at {BASE_TIME:02d} UTC.")
print(f"Input directory: {in_dir}")
print(f"Output directory: {out_dir}\n")

# Read the reliability diagram counts of each dataset
tables = {}
for dataset in fc_datasets:
    path_in = f"{in_dir}/tp_{ACC}h/rel_diag_by_lead_time_{dataset}_{BASE_DATE_START}_{BASE_DATE_END}.csv"
    tables[dataset] = pd.read_csv(path_in)
    print(f"Read {path_in}")

sns.set_theme(style="whitegrid", context="notebook")
os.makedirs(out_dir, exist_ok=True)

# One row of panels per threshold: the full diagram (left) and the zoomed-in diagram (right)
views = [("", 1.0), (" (zoom)", ZOOM_MAX)]
n_rows = len(thresholds)
n_cols = len(views)

for step_f in step_end_list:

    fig, axes = plt.subplots(n_rows, n_cols, figsize=(6 * n_cols, 6 * n_rows), squeeze=False)

    for row, thr in enumerate(thresholds):
        for ax, (suffix, lim) in zip(axes[row], views):

            # Perfect reliability: thick grey diagonal, drawn below the datasets
            ax.plot([0, 1], [0, 1], color="grey", linewidth=5, alpha=0.6, label="Perfect reliability", zorder=1)

            for dataset, (name, colour) in FC_LABELS.items():
                table = tables[dataset]
                sel = table[(table["lead_time_h"] == step_f) & (table["threshold"] == thr) & (table["n_fc"] > 0)]
                ax.plot(sel["prob"], sel["obs_freq"], color=colour, marker="o", markersize=3, linewidth=1.5,
                        label=name, zorder=2)

            ax.set(xlim=(0, lim), ylim=(0, lim), xlabel="Forecast probability", ylabel="Observed relative frequency",
                   title=f"Rainfall >= {thr:g} mm/{ACC}h{suffix}")
            ax.set_aspect("equal")

    axes[0, 0].legend(frameon=False, loc="upper left")
    fig.suptitle(f"Reliability diagram, t+{step_f - ACC} to t+{step_f}, "
                 f"{BASE_DATE_START} to {BASE_DATE_END}, {BASE_TIME:02d} UTC")
    sns.despine(fig)
    fig.tight_layout()

    path_out = f"{out_dir}/rel_diagram_tp_{ACC}h_{BASE_DATE_START}_{BASE_DATE_END}_{step_f:03d}.png"
    fig.savefig(path_out, dpi=150)
    plt.close(fig)
    print(f"Plot saved in {path_out}")
