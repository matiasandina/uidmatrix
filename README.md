# uidmatrix

[![Lifecycle: experimental](https://img.shields.io/badge/lifecycle-experimental-orange.svg)](https://lifecycle.r-lib.org/articles/stages.html#experimental)
[![CI](https://github.com/matiasandina/uidmatrix/actions/workflows/ci.yml/badge.svg)](https://github.com/matiasandina/uidmatrix/actions/workflows/ci.yml)
[![Docs](https://github.com/matiasandina/uidmatrix/actions/workflows/docs.yml/badge.svg)](https://github.com/matiasandina/uidmatrix/actions/workflows/docs.yml)

`uidmatrix` streamlines preprocessing of temperature and zone data exported from
UID Mouse Matrix software. It provides Python functions for reading raw UID CSV
exports, flagging temperature outliers, downsampling temperature and activity,
interpolating short gaps, and quantifying threshold-defined temperature bouts.

This package is a Python port of the R package [`uid`](https://matiasandina.github.io/uid/).

## Installation

Install the development version from GitHub:

```bash
uv add "uidmatrix @ git+https://github.com/matiasandina/uidmatrix"
```

For local development:

```bash
git clone git@github.com:matiasandina/uidmatrix.git
cd uidmatrix
uv sync --group dev --group docs
```

## Directory Structure

The batch workflow follows the same layout as the R package:

```text
temperature/
├── raw_data/   # raw UID .CSV exports
└── data/       # cleaned, downsampled outputs
```

## Batch Processing

```python
from uidmatrix import process_all_uid_files

process_all_uid_files(
    raw_export_dir="temperature/raw_data",
    output_dir="temperature/data",
    overwrite="error",
)
```

This will:

- group split files by shared base name, such as `_1_of_n.CSV`
- read and validate UID export columns
- remove temperature outliers
- downsample temperature and activity to 1-minute bins by default
- write one cleaned CSV per grouped UID export

## Custom Workflow

Use the lower-level functions when you want to inspect or customize each step.

```python
import polars as pl

from uidmatrix import (
    calculate_activity,
    downsample_activity,
    downsample_temperature,
    flag_temperature_outliers,
    read_raw_uid_csv,
)

raw = read_raw_uid_csv("temperature/raw_data/session_1_of_1.CSV")

flagged = flag_temperature_outliers(raw, threshold=1)
clean = flagged.filter(~pl.col("outlier_global")).drop(
    ["temp_diff", "outlier_global"]
)

with_activity = calculate_activity(clean)
temperature = downsample_temperature(with_activity, n=1, precision="minute")
activity = downsample_activity(with_activity, n=1, precision="minute")
```

## Interpolation

Downsampled UID data can contain short gaps. Interpolate within subject/session
groups and keep an audit flag for values that were filled.

```python
from uidmatrix import interpolate_gaps

merged = temperature.join(
    activity,
    on=["session_name", "rfid", "matrix_name", "common_dt"],
    how="left",
)

interpolated = interpolate_gaps(
    merged,
    group_by=["rfid", "session_name", "matrix_name"],
    max_gap=10,
    target_cols=["temperature", "activity_index"],
    add_flag=True,
)
```

## Temperature Bouts

```python
from uidmatrix import quantify_temp_bouts

bouts = quantify_temp_bouts(
    interpolated.select(
        "rfid",
        "common_dt",
        pl.lit("temperature").alias("variable"),
        pl.col("temperature").alias("value"),
    ),
    threshold=35,
    direction="below",
    sampling_interval=1,
    duration_mode="strict",
)
```

## Documentation

- Python docs: <https://matiasandina.github.io/uidmatrix/>
- R package docs: <https://matiasandina.github.io/uid/>

## Development

```bash
uv run pytest
uv run ruff check .
uv run ruff format --check .
uv run great-docs lint
uv run great-docs build
```
