from __future__ import annotations

from datetime import datetime, timedelta

import polars as pl

from uidmatrix import estimate_sampling_interval, quantify_temp_bouts


def test_estimate_sampling_interval_returns_shared_interval():
    df = pl.DataFrame(
        {
            "id": ["A"] * 4 + ["B"] * 4,
            "common_dt": [datetime(2024, 1, 1) + timedelta(minutes=i) for i in range(4)]
            * 2,
        }
    )
    assert estimate_sampling_interval(df, group_by="id") == 1


def test_quantify_temp_bouts_strict_and_inclusive():
    df = pl.DataFrame(
        {
            "rfid": ["A"] * 5,
            "common_dt": [
                datetime(2025, 1, 1) + timedelta(minutes=i) for i in range(5)
            ],
            "variable": ["temperature"] * 5,
            "value": [34.0, 34.0, 37.0, 34.0, 34.0],
        }
    )
    strict = quantify_temp_bouts(
        df,
        threshold=35,
        sampling_interval=1,
        duration_mode="strict",
    )
    inclusive = quantify_temp_bouts(
        df,
        threshold=35,
        sampling_interval=1,
        duration_mode="inclusive",
    )
    assert strict["duration_minutes"].to_list() == [1.0, 1.0]
    assert inclusive["duration_minutes"].to_list() == [2.0, 2.0]


def test_quantify_temp_bouts_fills_undetected_groups():
    df = pl.DataFrame(
        {
            "rfid": ["A", "A", "B", "B"],
            "common_dt": [datetime(2025, 1, 1), datetime(2025, 1, 1, 0, 1)] * 2,
            "variable": ["temperature"] * 4,
            "value": [37.0, 37.0, 37.0, 37.0],
        }
    )
    out = quantify_temp_bouts(df, threshold=20, sampling_interval=1)
    assert sorted(out["rfid"].to_list()) == ["A", "B"]
    assert out["duration_minutes"].to_list() == [0.0, 0.0]
