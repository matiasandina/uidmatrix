from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Literal

import polars as pl

from uidmatrix._time import Precision
from uidmatrix.io import extract_base_name, find_raw_export_files
from uidmatrix.temperature import clean_raw_uid

OverwritePolicy = Literal["error", "skip", "replace"]


def process_all_uid_files(
    raw_export_dir: str | Path = "temperature/raw_data",
    output_dir: str | Path = "temperature/data",
    n: int = 1,
    precision: Precision = "minute",
    outlier_threshold: float = 1,
    overwrite: OverwritePolicy = "error",
    flicker_correction: bool = True,
    flicker_dominant_two_thr: float = 0.65,
    flicker_alt_rate_thr: float = 0.40,
    flicker_contiguous_thr: float = 0.65,
) -> list[Path]:
    """Process all raw UID CSV exports in a directory into grouped output files.

    Parameters
    ----------
    raw_export_dir
        Directory containing raw UID ``.CSV`` exports.
    output_dir
        Directory where grouped cleaned CSV files are written.
    n
        Number of time units per downsampling bin.
    precision
        Time unit for downsampling.
    outlier_threshold
        Maximum allowed point-to-point temperature jump before outlier removal.
    overwrite
        Existing-output policy: ``"error"``, ``"skip"``, or ``"replace"``.
    flicker_correction
        Whether to apply zone flicker correction before computing activity.
    flicker_dominant_two_thr
        Minimum fraction of observations in the two dominant zones for flicker
        correction.
    flicker_alt_rate_thr
        Minimum ABAB alternation rate for flicker correction.
    flicker_contiguous_thr
        Minimum contiguous-transition fraction for flicker correction.

    Returns
    -------
    list[pathlib.Path]
        Paths to written CSV output files.
    """
    if overwrite not in {"error", "skip", "replace"}:
        raise ValueError("overwrite must be 'error', 'skip', or 'replace'")

    groups: dict[str, list[Path]] = defaultdict(list)
    for path in find_raw_export_files(raw_export_dir):
        groups[extract_base_name(path)].append(path)

    output = Path(output_dir)
    output.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for group_name, files in groups.items():
        output_path = output / f"{group_name}.csv"
        if output_path.exists():
            if overwrite == "skip":
                continue
            if overwrite == "error":
                raise FileExistsError(output_path)

        cleaned = [
            clean_raw_uid(
                path,
                n=n,
                precision=precision,
                outlier_threshold_celsius=outlier_threshold,
                output_dir=output,
                plot=False,
                flicker_correction=flicker_correction,
                flicker_dominant_two_thr=flicker_dominant_two_thr,
                flicker_alt_rate_thr=flicker_alt_rate_thr,
                flicker_contiguous_thr=flicker_contiguous_thr,
            )
            for path in files
        ]
        parts: list[pl.DataFrame] = []
        for result in cleaned:
            parts.append(
                result["temperature"]
                .with_columns(
                    pl.lit("temperature").alias("variable"),
                    pl.col("temperature").alias("value"),
                )
                .drop("temperature")
            )
            parts.append(
                result["activity"]
                .with_columns(
                    pl.lit("activity").alias("variable"),
                    pl.col("activity_index").alias("value"),
                )
                .drop("activity_index")
            )
        pl.concat(parts, how="diagonal_relaxed").write_csv(output_path)
        written.append(output_path)
    return written
