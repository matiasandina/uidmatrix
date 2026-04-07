from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Literal

import polars as pl

Direction = Literal["below", "above"]
DurationMode = Literal["strict", "inclusive"]


def _fill_bouts_greedy(cond: list[bool | None], max_gap: int = 2) -> list[bool]:
    bout = [False] * len(cond)
    i = 0
    while i < len(cond):
        if cond[i] is not True:
            i += 1
            continue
        start = i
        i += 1
        na_count = 0
        while i < len(cond) and (
            cond[i] is True or (cond[i] is None and na_count < max_gap)
        ):
            if cond[i] is None:
                na_count += 1
            else:
                na_count = 0
            i += 1
        for j in range(start, i):
            bout[j] = True
    return bout


def estimate_sampling_interval(df: pl.DataFrame, group_by: str | list[str]) -> float:
    """Estimate a shared sampling interval in minutes across grouped time series."""
    groups = [group_by] if isinstance(group_by, str) else group_by
    intervals: set[float] = set()
    for group in df.sort([*groups, "common_dt"]).partition_by(
        groups,
        maintain_order=True,
    ):
        vals = group["common_dt"].to_list()
        diffs = {
            (vals[i] - vals[i - 1]).total_seconds() / 60 for i in range(1, len(vals))
        }
        if len(diffs) != 1:
            raise ValueError("Multiple sampling intervals detected in some groups.")
        intervals.update(diffs)
    if len(intervals) != 1:
        raise ValueError("Groups have different sampling intervals.")
    return intervals.pop()


def _resolve_sampling_interval(
    df: pl.DataFrame,
    sampling_interval: float | Callable[[pl.DataFrame], float],
) -> float:
    if callable(sampling_interval):
        return float(sampling_interval(df))
    if isinstance(sampling_interval, int | float):
        return float(sampling_interval)
    raise ValueError("sampling_interval must be a numeric value or function")


def quantify_temp_bouts(  # noqa: PLR0912
    df: pl.DataFrame,
    threshold: float,
    *,
    group_by: str | list[str] = "rfid",
    sampling_interval: float | Callable[[pl.DataFrame], float] = 1,
    direction: Direction = "below",
    greedy: bool = False,
    max_gap: int = 10,
    duration_mode: DurationMode = "strict",
    drop_single_point_bouts: bool = False,
    fill_undetected_groups: bool = True,
) -> pl.DataFrame:
    """Quantify contiguous temperature bouts above or below a threshold."""
    required = {"rfid", "common_dt", "variable", "value"}
    missing = sorted(required.difference(df.columns))
    if missing:
        raise ValueError(f"Missing required column(s): {', '.join(missing)}")
    if df.filter(pl.col("variable") != "temperature").height:
        raise ValueError("The 'variable' column must be entirely 'temperature'.")
    if direction not in {"below", "above"}:
        raise ValueError("direction must be 'below' or 'above'")
    if duration_mode not in {"strict", "inclusive"}:
        raise ValueError("duration_mode must be 'strict' or 'inclusive'")

    groups = [group_by] if isinstance(group_by, str) else group_by
    interval = _resolve_sampling_interval(df, sampling_interval)
    grouping_keys = df.select(groups).unique()
    out: list[dict[str, object]] = []

    for keys, group in (
        df.sort([*groups, "common_dt"])
        .partition_by(
            groups,
            as_dict=True,
            maintain_order=True,
        )
        .items()
    ):
        key_tuple = keys if isinstance(keys, tuple) else (keys,)
        key_dict = dict(zip(groups, key_tuple, strict=True))
        values = group["value"].to_list()
        times: list[datetime] = group["common_dt"].to_list()
        cond: list[bool | None] = []
        for value in values:
            if value is None:
                cond.append(None)
            elif direction == "below":
                cond.append(value <= threshold)
            else:
                cond.append(value >= threshold)
        use_cond = _fill_bouts_greedy(cond, max_gap=max_gap) if greedy else cond

        i = 0
        while i < len(use_cond):
            if use_cond[i] is not True:
                i += 1
                continue
            start = i
            while i < len(use_cond) and use_cond[i] is True:
                i += 1
            end = i - 1
            duration = (times[end] - times[start]).total_seconds() / 60
            if duration_mode == "inclusive":
                duration += interval
            if not drop_single_point_bouts or duration > 0:
                out.append(
                    {
                        **key_dict,
                        "start": times[start],
                        "end": times[end],
                        "duration_minutes": duration,
                    }
                )

    schema = {
        **{g: df.schema[g] for g in groups},
        "start": pl.Datetime,
        "end": pl.Datetime,
        "duration_minutes": pl.Float64,
    }
    bouts = pl.DataFrame(out) if out else pl.DataFrame(schema=schema)
    if fill_undetected_groups:
        bouts = grouping_keys.join(bouts, on=groups, how="left", coalesce=True)
        bouts = bouts.with_columns(pl.col("duration_minutes").fill_null(0))
    return bouts
