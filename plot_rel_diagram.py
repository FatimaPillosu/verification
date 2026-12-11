"""
Plots the reliability diagrams of rainfall forecasts, one figure per lead time.

For each lead time in STEP_END_LIST, one figure is made with one row per rainfall threshold: the left panel shows the
full diagram (0 to 1 on both axes) and the right panel a zoomed-in version (0 to ZOOM_MAX on both axes). In each panel, the
observed relative frequency of the event (rainfall >= threshold) is plotted against the forecast probability, with one
line per dataset (ens, aifs_ens, ecpoint). The perfect-reliability diagonal is drawn as a thick grey line, thicker
than the lines of the datasets. The probability bins are those of each dataset (one per number of forecast values
exceeding the threshold), so ecpoint (99 percentiles) has more bins than ens and aifs_ens (51 members).

Input:  <IN_DIR>/tp_<ACC>h/rel_diag_by_lead_time_<dataset>_<BASE_DATE_START>_<BASE_DATE_END>.csv
        made by compute_rel_diag.py, with the columns lead_time_h, threshold (mm), n_exceed, prob, n_fc, n_obs,
        obs_freq.
Output: <OUT_DIR>/rel_diagram_tp_<ACC>h_<BASE_DATE_START>_<BASE_DATE_END>_<step:03d>.png
        one file per lead time.

Run with: python3.12 plot_rel_diagram.py
"""

import os
import pandas as pd
import seaborn as sns
import matplotlib.pyplot as plt

# INPUT PARAMETERS
ACC = 24
BASE_DATE_START = "20260601"
BASE_DATE_END = "20260831"
BASE_TIME = 0
STEP_END_LIST = list(range(24, 361, 24))
THRESHOLDS = [0.2, 5, 10, 25]
ZOOM_MAX = 0.2  # upper limit of both axes in the zoomed-in panels
LABELS = {"ens": ("IFS ENS", "#2a78d6"), "ecpoint": ("ecPoint", "#eb6834"), "aifs_ens": ("aifs_ens", "#90EE90")}
ROOT_DIR = "/home/gbr5213/ecpoint_dev/research/oxford/verif_africa"
IN_DIR = f"{ROOT_DIR}/data/rel_diag/tp_{ACC}h"
OUT_DIR = f"{ROOT_DIR}/plots/rel_diag"
###########################################################################################

# Read the reliability diagram counts of each dataset
tables = {}
for dataset in LABELS:
    path_in = f"{IN_DIR}/rel_diag_by_lead_time_{dataset}_{BASE_DATE_START}_{BASE_DATE_END}.csv"
    tables[dataset] = pd.read_csv(path_in)
    print(f"Read {path_in}")

sns.set_theme(style="whitegrid", context="notebook")
os.makedirs(OUT_DIR, exist_ok=True)

# Panel layout: one row per threshold, with the full diagram (left) and the zoomed-in diagram (right)
VIEWS = [("", 1.0), (" (zoom)", ZOOM_MAX)]
n_rows = len(THRESHOLDS)
n_cols = len(VIEWS)

for step_f in STEP_END_LIST:

    fig, axes = plt.subplots(n_rows, n_cols, figsize=(6 * n_cols, 6 * n_rows), squeeze=False)

    for row, thr in enumerate(THRESHOLDS):
        for ax, (suffix, lim) in zip(axes[row], VIEWS):

            # Perfect reliability: thick grey diagonal, drawn below the datasets
            ax.plot([0, 1], [0, 1], color="grey", linewidth=5, alpha=0.6, label="Perfect reliability", zorder=1)

            for dataset, (name, colour) in LABELS.items():
                table = tables[dataset]
                sel = table[(table["lead_time_h"] == step_f) & (table["threshold"] == thr) & (table["n_fc"] > 0)]
                ax.plot(sel["prob"], sel["obs_freq"], color=colour, marker="o", markersize=3, linewidth=1.5,
                        label=name, zorder=2)

            ax.set(xlim=(0, lim), ylim=(0, lim), xlabel="Forecast probability", ylabel="Observed relative frequency",
                   title=f"Rainfall >= {thr} mm/{ACC}h{suffix}")
            ax.set_aspect("equal")

    axes[0, 0].legend(frameon=False, loc="upper left")
    fig.suptitle(f"Reliability diagram, t+{step_f - ACC} to t+{step_f}, "
                 f"{BASE_DATE_START} to {BASE_DATE_END}, {BASE_TIME:02d} UTC")
    sns.despine(fig)
    fig.tight_layout()

    path_out = f"{OUT_DIR}/rel_diagram_tp_{ACC}h_{BASE_DATE_START}_{BASE_DATE_END}_{step_f:03d}.png"
    fig.savefig(path_out, dpi=150)
    plt.close(fig)
    print(f"Plot saved in {path_out}")
