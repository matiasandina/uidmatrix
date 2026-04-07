from __future__ import annotations

from datetime import datetime, timedelta

import polars as pl

from uidmatrix import interpolate_gaps


def test_interpolate_gaps_interpolates_only_short_gaps():
    common_dt = [datetime(2023, 1, 1, 8) + timedelta(minutes=i) for i in range(12)]
    df = pl.DataFrame(
        {
            "rfid": ["A"] * 12,
            "session_name": ["s1"] * 12,
            "matrix_name": ["m1"] * 12,
            "common_dt": common_dt,
            "temperature": [
                1.0,
                2.0,
                None,
                None,
                5.0,
                None,
                None,
                None,
                None,
                10.0,
                11.0,
                12.0,
            ],
        }
    )
    out = interpolate_gaps(
        df,
        group_by=["rfid", "session_name", "matrix_name"],
        max_gap=2,
        target_cols="temperature",
        add_flag=True,
    )
    assert out["temperature"][2] == 3.0
    assert out["temperature"][3] == 4.0
    assert out["temperature"][5] is None
    assert out[".interpolated"][2] is True
    assert out[".interpolated"][5] is False
