from __future__ import annotations

import polars as pl


def _linear_interpolate_short_gaps(
    values: list[float | None],
    max_gap: int,
) -> list[float | None]:
    out = list(values)
    i = 0
    n = len(out)
    while i < n:
        if out[i] is not None:
            i += 1
            continue
        start = i
        while i < n and out[i] is None:
            i += 1
        end = i - 1
        gap = end - start + 1
        if gap <= max_gap and start > 0 and end < n - 1:
            left = out[start - 1]
            right = out[end + 1]
            if left is not None and right is not None:
                step = (right - left) / (gap + 1)
                for j in range(gap):
                    out[start + j] = left + step * (j + 1)
    return out


def interpolate_gaps(
    df: pl.DataFrame,
    group_by: str | list[str],
    max_gap: int = 10,
    target_cols: str | list[str] | None = None,
    add_flag: bool = False,
) -> pl.DataFrame:
    """Linearly interpolate short null gaps within grouped time series.

    Parameters
    ----------
    df
        Downsampled UID data with ``common_dt`` and target columns.
    group_by
        Column name or names defining independent interpolation groups.
    max_gap
        Maximum consecutive null run length to interpolate.
    target_cols
        Column name or names to interpolate. When ``None``, uses
        ``["temperature", "activity_index"]``.
    add_flag
        Whether to add ``.interpolated`` indicating rows filled by interpolation.

    Returns
    -------
    polars.DataFrame
        Data with short bounded null gaps interpolated within each group.
    """
    groups = [group_by] if isinstance(group_by, str) else group_by
    targets = ["temperature", "activity_index"] if target_cols is None else target_cols
    targets = [targets] if isinstance(targets, str) else targets
    missing = [col for col in [*groups, "common_dt", *targets] if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required column(s): {', '.join(missing)}")

    frames: list[pl.DataFrame] = []
    for _, group_df in (
        df.sort([*groups, "common_dt"])
        .partition_by(
            groups,
            as_dict=True,
            maintain_order=True,
        )
        .items()
    ):
        output_group = group_df.clone()
        flag = [False] * output_group.height
        for col in targets:
            original = output_group[col].to_list()
            interpolated = _linear_interpolate_short_gaps(original, max_gap)
            flag = [
                was_flagged or (old is None and new is not None)
                for was_flagged, old, new in zip(
                    flag,
                    original,
                    interpolated,
                    strict=True,
                )
            ]
            output_group = output_group.with_columns(pl.Series(col, interpolated))
        if add_flag:
            output_group = output_group.with_columns(pl.Series(".interpolated", flag))
        frames.append(output_group)
    return pl.concat(frames) if frames else df
