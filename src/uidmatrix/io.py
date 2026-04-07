from __future__ import annotations

import re
from pathlib import Path

import polars as pl

_REQUIRED_RAW_COLUMNS = {
    "date",
    "rfid",
    "temperature",
    "session_name",
    "matrix_name",
    "zone",
}


def _clean_name(name: str) -> str:
    out = re.sub(r"[^0-9a-zA-Z]+", "_", name.strip()).strip("_").lower()
    return re.sub(r"_+", "_", out)


def read_raw_uid_csv(
    filepath: str | Path,
    dt_format: str = "%Y/%m/%d %H:%M:%S",
) -> pl.DataFrame:
    """Read a raw UID CSV export and add a parsed ``datetime`` column.

    Parameters
    ----------
    filepath
        Path to a raw UID CSV export.
    dt_format
        Datetime format used to parse the UID ``date`` column.

    Returns
    -------
    polars.DataFrame
        Raw UID data with cleaned column names and a parsed ``datetime`` column.

    Raises
    ------
    ValueError
        If required UID columns are missing or any datetime values fail to parse.
    """
    df = pl.read_csv(filepath)
    df = df.rename({name: _clean_name(name) for name in df.columns})

    missing = sorted(_REQUIRED_RAW_COLUMNS.difference(df.columns))
    if missing:
        raise ValueError(f"Missing required column(s): {', '.join(missing)}")

    df = df.with_columns(
        pl.col("date")
        .str.strptime(pl.Datetime, format=dt_format, strict=False)
        .alias("datetime")
    )
    if df.select(pl.col("datetime").is_null().any()).item():
        raise ValueError("Failed to parse datetime with provided format")
    return df


def extract_base_name(filename: str | Path) -> str:
    """Remove a UID split-file suffix such as ``_1_of_3.CSV`` from a file name.

    Parameters
    ----------
    filename
        File path or file name to normalize.

    Returns
    -------
    str
        Base name without the uppercase UID split-file suffix.
    """
    return re.sub(r"_\d+_of_\d+\.CSV$", "", Path(filename).name)


def find_raw_export_files(raw_export_dir: str | Path) -> list[Path]:
    """Return raw UID export files with an uppercase ``.CSV`` extension.

    Parameters
    ----------
    raw_export_dir
        Directory containing raw UID exports.

    Returns
    -------
    list[pathlib.Path]
        Sorted paths matching ``*.CSV``.
    """
    return sorted(Path(raw_export_dir).glob("*.CSV"))
