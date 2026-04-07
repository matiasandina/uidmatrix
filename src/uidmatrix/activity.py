from __future__ import annotations

import polars as pl

from uidmatrix._time import Precision, every

_FLOAT_TOLERANCE = 1e-8
_TOP_ZONE_COUNT = 2

_ZONE_COORDS = {
    1: (0 * 3.625, 0 * 3.16),
    2: (1 * 3.625, 0 * 3.16),
    3: (2 * 3.625, 0 * 3.16),
    4: (3 * 3.625, 0 * 3.16),
    5: (3 * 3.625, 1 * 3.16),
    6: (2 * 3.625, 1 * 3.16),
    7: (1 * 3.625, 1 * 3.16),
    8: (0 * 3.625, 1 * 3.16),
}

_TRANSITION_DISTANCES = pl.DataFrame(
    [
        {
            "from": from_zone,
            "zone": to_zone,
            "activity_index": (
                (to_xy[0] - from_xy[0]) ** 2 + (to_xy[1] - from_xy[1]) ** 2
            )
            ** 0.5,
        }
        for from_zone, from_xy in _ZONE_COORDS.items()
        for to_zone, to_xy in _ZONE_COORDS.items()
    ]
)

_MIN_NONZERO_TRANSITION_DISTANCE = (
    _TRANSITION_DISTANCES.filter(pl.col("activity_index") > 0)
    .select(pl.col("activity_index").min())
    .item()
)


def _complete_time_grid(
    df: pl.DataFrame,
    *,
    value_columns: dict[str, object],
) -> pl.DataFrame:
    groups = df.select(["session_name", "rfid", "matrix_name"]).unique()
    times = df.select("common_dt").unique()
    grid = groups.join(times, how="cross")
    return grid.join(
        df,
        on=["session_name", "rfid", "matrix_name", "common_dt"],
        how="left",
        coalesce=True,
    ).with_columns(
        [
            pl.when(pl.col(name).is_null())
            .then(pl.lit(value))
            .otherwise(pl.col(name))
            .alias(name)
            for name, value in value_columns.items()
        ]
    )


def calculate_activity(df: pl.DataFrame) -> pl.DataFrame:
    """Compute UID Mouse Matrix transition distance between sequential zone visits.

    Parameters
    ----------
    df
        UID data with ``rfid``, ``datetime``, and ``zone`` columns.

    Returns
    -------
    polars.DataFrame
        Input rows sorted by ``rfid`` and ``datetime`` with ``prev_zone`` and
        ``activity_index`` columns added.
    """
    return (
        df.sort(["rfid", "datetime"])
        .with_columns(pl.col("zone").shift(1).over("rfid").alias("prev_zone"))
        .join(
            _TRANSITION_DISTANCES,
            left_on=["prev_zone", "zone"],
            right_on=["from", "zone"],
            how="left",
            coalesce=True,
        )
    )


def downsample_activity(
    df: pl.DataFrame,
    n: int = 1,
    precision: Precision = "minute",
) -> pl.DataFrame:
    """Sum activity index values into regular time bins.

    Parameters
    ----------
    df
        Data with ``datetime``, ``rfid``, ``session_name``, ``matrix_name``, and
        ``activity_index`` columns.
    n
        Number of time units per bin.
    precision
        Time unit for binning. Supported values are ``"second"``, ``"minute"``,
        ``"hour"``, and ``"day"``.

    Returns
    -------
    polars.DataFrame
        Downsampled activity with ``common_dt``, summed ``activity_index``, and
        a ``.flicker_corrected`` flag.
    """
    if ".flicker_corrected" not in df.columns:
        df = df.with_columns(pl.lit(False).alias(".flicker_corrected"))

    interval = every(n, precision)
    out = (
        df.with_columns(pl.col("datetime").dt.truncate(interval).alias("common_dt"))
        .group_by(["session_name", "rfid", "common_dt", "matrix_name"])
        .agg(
            pl.when(pl.col("activity_index").is_null().all())
            .then(None)
            .otherwise(pl.col("activity_index").sum())
            .alias("activity_index"),
            pl.col(".flicker_corrected").any().alias(".flicker_corrected"),
        )
    )
    return _complete_time_grid(
        out,
        value_columns={"activity_index": None, ".flicker_corrected": False},
    ).sort(["session_name", "rfid", "matrix_name", "common_dt"])


def flicker_correct_zone_stream(
    df: pl.DataFrame,
    n: int = 1,
    precision: Precision = "minute",
    dominant_two_thr: float = 0.65,
    alt_rate_thr: float = 0.40,
    contiguous_thr: float = 0.65,
) -> pl.DataFrame:
    if df.is_empty():
        return df.with_columns(
            pl.col("zone").alias("zone_corrected"),
            pl.lit(False).alias(".flicker_corrected"),
        )

    interval = every(n, precision)
    dist = _TRANSITION_DISTANCES.rename({"from": "prev_zone"})
    events = (
        df.sort(["session_name", "rfid", "matrix_name", "datetime"])
        .with_columns(
            pl.col("zone")
            .shift(1)
            .over(["session_name", "rfid", "matrix_name"])
            .alias("prev_zone"),
            pl.col("zone")
            .shift(2)
            .over(["session_name", "rfid", "matrix_name"])
            .alias("prev2_zone"),
            pl.col("datetime").dt.truncate(interval).alias("common_dt"),
        )
        .with_columns(
            (
                (pl.col("zone") == pl.col("prev2_zone"))
                & (pl.col("zone") != pl.col("prev_zone"))
            ).alias("alt_abab")
        )
        .join(dist, on=["prev_zone", "zone"], how="left", coalesce=True)
        .rename({"activity_index": "transition_distance"})
        .with_columns(
            (pl.col("zone") != pl.col("prev_zone")).alias("changed"),
            (
                (pl.col("zone") != pl.col("prev_zone"))
                & pl.col("transition_distance").is_not_null()
                & (
                    (
                        pl.col("transition_distance") - _MIN_NONZERO_TRANSITION_DISTANCE
                    ).abs()
                    < _FLOAT_TOLERANCE
                )
            ).alias("contiguous_change"),
        )
    )

    keys = ["session_name", "rfid", "matrix_name", "common_dt"]
    top_two = (
        events.group_by([*keys, "zone"])
        .len("n")
        .sort([*keys, "n"], descending=True)
        .with_columns(
            pl.col("n").rank(method="ordinal", descending=True).over(keys).alias("rank")
        )
        .group_by(keys)
        .agg(
            pl.col("zone").first().alias("mode_zone"),
            pl.when(pl.col("rank") <= _TOP_ZONE_COUNT)
            .then(pl.col("n"))
            .otherwise(0)
            .sum()
            .alias("top_two"),
            pl.col("n").sum().alias("total"),
        )
        .with_columns((pl.col("top_two") / pl.col("total")).alias("dominant_two_frac"))
    )
    stats = (
        events.group_by(keys)
        .agg(
            pl.col("alt_abab").mean().alias("alt_rate"),
            pl.col("contiguous_change").mean().alias("contiguous_change_frac"),
        )
        .join(top_two, on=keys)
        .with_columns(
            (
                (pl.col("dominant_two_frac") >= dominant_two_thr)
                & (pl.col("alt_rate") >= alt_rate_thr)
                & (pl.col("contiguous_change_frac") >= contiguous_thr)
            ).alias(".flicker_corrected")
        )
        .select([*keys, "mode_zone", ".flicker_corrected"])
    )
    return (
        events.join(stats, on=keys, how="left", coalesce=True)
        .with_columns(
            pl.col(".flicker_corrected").fill_null(False),
            pl.when(pl.col(".flicker_corrected"))
            .then(pl.col("mode_zone"))
            .otherwise(pl.col("zone"))
            .alias("zone_corrected"),
        )
        .drop(
            [
                "mode_zone",
                "transition_distance",
                "changed",
                "contiguous_change",
                "alt_abab",
                "prev2_zone",
                "prev_zone",
            ]
        )
    )
