from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import polars as pl

from uidmatrix._time import Precision, every
from uidmatrix.activity import (
    _complete_time_grid,
    calculate_activity,
    downsample_activity,
    flicker_correct_zone_stream,
)
from uidmatrix.io import read_raw_uid_csv


def flag_temperature_outliers(
    df: pl.DataFrame,
    threshold: float = 1,
) -> pl.DataFrame:
    """Flag per-RFID temperature jumps larger than a threshold.

    Parameters
    ----------
    df
        UID data with ``datetime``, ``rfid``, and ``temperature`` columns.
    threshold
        Maximum allowed point-to-point temperature jump in degrees Celsius.

    Returns
    -------
    polars.DataFrame
        Input rows with ``temp_diff`` and ``outlier_global`` columns added.
    """
    return (
        df.sort(["rfid", "datetime"])
        .with_columns(
            (pl.col("temperature") - pl.col("temperature").shift(1).over("rfid"))
            .abs()
            .alias("temp_diff")
        )
        .with_columns((pl.col("temp_diff") > threshold).alias("outlier_global"))
    )


def downsample_temperature(
    df: pl.DataFrame,
    n: int = 1,
    precision: Precision = "minute",
) -> pl.DataFrame:
    """Summarize temperature by median in regular time bins.

    Parameters
    ----------
    df
        UID data with ``datetime``, ``rfid``, ``session_name``, ``matrix_name``,
        and ``temperature`` columns.
    n
        Number of time units per bin.
    precision
        Time unit for binning. Supported values are ``"second"``, ``"minute"``,
        ``"hour"``, and ``"day"``.

    Returns
    -------
    polars.DataFrame
        Downsampled temperature by ``session_name``, ``rfid``, ``matrix_name``,
        and ``common_dt``.
    """
    interval = every(n, precision)
    out = (
        df.with_columns(pl.col("datetime").dt.truncate(interval).alias("common_dt"))
        .group_by(["session_name", "rfid", "common_dt", "matrix_name"])
        .agg(pl.col("temperature").median().alias("temperature"))
    )
    return _complete_time_grid(out, value_columns={"temperature": None}).sort(
        ["session_name", "rfid", "matrix_name", "common_dt"]
    )


def plot_outliers(
    df_flagged: pl.DataFrame,
    output_dir: str | Path,
    filepath: str | Path,
) -> Path:
    """Write an outlier diagnostic plot and return the PNG path.

    Parameters
    ----------
    df_flagged
        Output from ``flag_temperature_outliers()``.
    output_dir
        Directory where ``clean_plots/`` will be created.
    filepath
        Original UID CSV path used to derive the plot file name.

    Returns
    -------
    pathlib.Path
        Path to the written PNG file.
    """
    return _plot_temperature(
        df_flagged,
        x_col="datetime",
        output_dir=output_dir,
        filepath=filepath,
        suffix="_outliers",
        highlight_outliers=True,
    )


def plot_downsampled_temperature(
    df_down: pl.DataFrame,
    output_dir: str | Path,
    filepath: str | Path,
) -> Path:
    """Write a downsampled temperature trace plot and return the PNG path.

    Parameters
    ----------
    df_down
        Output from ``downsample_temperature()``.
    output_dir
        Directory where ``clean_plots/`` will be created.
    filepath
        Original UID CSV path used to derive the plot file name.

    Returns
    -------
    pathlib.Path
        Path to the written PNG file.
    """
    return _plot_temperature(
        df_down,
        x_col="common_dt",
        output_dir=output_dir,
        filepath=filepath,
        suffix="_downsampled",
        highlight_outliers=False,
    )


def _plot_temperature(
    df: pl.DataFrame,
    *,
    x_col: str,
    output_dir: str | Path,
    filepath: str | Path,
    suffix: str,
    highlight_outliers: bool,
) -> Path:
    plot_dir = Path(output_dir) / "clean_plots"
    plot_dir.mkdir(parents=True, exist_ok=True)
    out = plot_dir / f"{Path(filepath).stem}{suffix}.png"

    rfids = df.select("rfid").unique().sort("rfid").to_series().to_list()
    fig, axes = plt.subplots(len(rfids), 1, figsize=(12, max(4, 2.5 * len(rfids))))
    if len(rfids) == 1:
        axes = [axes]
    for ax, rfid in zip(axes, rfids, strict=True):
        chunk = df.filter(pl.col("rfid") == rfid).sort(x_col)
        ax.plot(chunk[x_col], chunk["temperature"])
        if highlight_outliers and "outlier_global" in chunk.columns:
            outs = chunk.filter(pl.col("outlier_global"))
            ax.scatter(outs[x_col], outs["temperature"], color="red")
        ax.set_title(str(rfid))
    fig.tight_layout()
    fig.savefig(out)
    plt.close(fig)
    return out


def clean_raw_uid(
    filepath: str | Path,
    n: int = 1,
    precision: Precision = "minute",
    outlier_threshold_celsius: float = 1,
    output_dir: str | Path = "temperature/data",
    plot: bool = True,
    flicker_correction: bool = True,
    flicker_dominant_two_thr: float = 0.65,
    flicker_alt_rate_thr: float = 0.40,
    flicker_contiguous_thr: float = 0.65,
) -> dict[str, pl.DataFrame]:
    """Read, clean, downsample, and optionally plot one raw UID CSV export.

    Parameters
    ----------
    filepath
        Path to a raw UID CSV export.
    n
        Number of time units per downsampling bin.
    precision
        Time unit for downsampling.
    outlier_threshold_celsius
        Maximum allowed point-to-point temperature jump before a row is flagged
        as an outlier.
    output_dir
        Directory used for diagnostic plots when ``plot=True``.
    plot
        Whether to write outlier and downsampled-temperature diagnostic plots.
    flicker_correction
        Whether to apply minute-level zone flicker correction before computing
        activity.
    flicker_dominant_two_thr
        Minimum fraction of observations in the two dominant zones for flicker
        correction.
    flicker_alt_rate_thr
        Minimum ABAB alternation rate for flicker correction.
    flicker_contiguous_thr
        Minimum contiguous-transition fraction for flicker correction.

    Returns
    -------
    dict[str, polars.DataFrame]
        Dictionary with ``"temperature"`` and ``"activity"`` downsampled data
        frames.
    """
    df_flagged = flag_temperature_outliers(
        read_raw_uid_csv(filepath),
        threshold=outlier_threshold_celsius,
    )
    df_filtered = df_flagged.filter(~pl.col("outlier_global")).drop(
        ["temp_diff", "outlier_global"]
    )
    temperature = downsample_temperature(df_filtered, n=n, precision=precision)

    if flicker_correction:
        activity_input = flicker_correct_zone_stream(
            df_filtered,
            n=n,
            precision=precision,
            dominant_two_thr=flicker_dominant_two_thr,
            alt_rate_thr=flicker_alt_rate_thr,
            contiguous_thr=flicker_contiguous_thr,
        )
    else:
        activity_input = df_filtered.with_columns(
            pl.col("zone").alias("zone_corrected"),
            pl.lit(False).alias(".flicker_corrected"),
        )

    activity = downsample_activity(
        calculate_activity(
            activity_input.with_columns(pl.col("zone_corrected").alias("zone"))
        ),
        n=n,
        precision=precision,
    )

    if plot:
        plot_outliers(df_flagged, output_dir, filepath)
        plot_downsampled_temperature(temperature, output_dir, filepath)

    return {"temperature": temperature, "activity": activity}
