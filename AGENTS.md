# Coding conventions for this directory

These scripts verify rainfall forecasts against point observations on ECMWF's ECS (see README.md).
Follow these conventions when writing or editing any script here. `submit_pair_obs_fc.sh` is the reference example.

## Scope of changes

- A layout or style change must not change what the script does. Arguments, outputs and file names stay the same.
- Ask before changing anything scientific or methodological (scores, accumulations, interpolation, thresholds, datasets),
  even when it looks like an improvement.
- After editing, check the syntax: `bash -n script.sh` or `python3 -m py_compile script.py`.

## Header

Every script starts with a header: a comment block in shell, a module docstring in Python.
Use these sections, in this order, and leave out the ones that do not apply:

```
Description:
  What the script does, in two to four sentences. Point to the script that does the work instead of repeating it.

Usage:
  How to run it, and how to check it ran (e.g. squeue -u $USER).

Input parameters:
  NAME (type, format, in units): description (e.g. "example").

Input:
  The files read, as path patterns.

Output:
  The files written, as path patterns, with their content.

Notes:
  - Runtime, restarts, known limitations.
```

Keep the header concise. Detail about the method belongs in the script that does the work, not in the one that calls it.

## Input parameters

- Each parameter is described on one line, in the header, in the format:
  `NAME (type, format, in units): description (e.g. "example").`
  For example:
  ```
  ACC (integer, in hours): accumulation period.
  YEAR (integer, YYYY format): year of the forecast base dates.
  MONTHS (string, MM format, comma-separated, no spaces): months to process, one job each (e.g. "09" or "06,07,08").
  STEPS (string, first:last:disc, in hours): end steps of the accumulation periods (e.g. "12:240:6", from 12 to 240, every 6 hours).
  ```
- Give an example only when the format is not obvious from the type.
- List the parameters in the header in the same order as they are set in the code.
- Set the parameters in an INPUT PARAMETERS block at the top of the code, with no trailing comments:
  the header already describes them.
- Lists are comma-separated, with no spaces (e.g. `"ens,aifs_ens,ecpoint"`).
- Step ranges are written `first:last:disc`.

## Names

- UPPER_SNAKE_CASE for input parameters and constants (`ACC`, `BASE_TIME`, `CODE_DIR`).
- lower_snake_case for variables the script sets itself (`month`, `date_start`, `log_dir`).
- No CamelCase.
- Prefix forecast-related names with `FC_` and observation-related names with `OBS_` (`FC_DATASETS`, `OBS_DATASET`).
- Use the same name for the same quantity in every script (e.g. `CODE_DIR` in the shell script and in the Python script it calls).

## Layout

- Two sections after the header, each opened by a banner: INPUT PARAMETERS, then MAIN.
  In shell:
  ```bash
  # --------------------------- #
  # INPUT PARAMETERS #
  # --------------------------- #
  ```
  In Python:
  ```python
  # ===========================================================
  # INPUT PARAMETERS
  # ===========================================================
  ```
- In Python, functions go between INPUT PARAMETERS and MAIN.
- Comments explain why, in plain language. Do not repeat what the code or the header already says.

## Shell

- Quote variables that hold paths or settings: `"${log_dir}"`.
- Convert between formats where a value is used, not in the settings
  (e.g. `for month in ${MONTHS//,/ }` to loop over a comma-separated list).
