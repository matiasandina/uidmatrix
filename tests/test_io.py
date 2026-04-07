from __future__ import annotations

import pytest

from uidmatrix import extract_base_name, read_raw_uid_csv


def test_read_raw_uid_csv_parses_datetime_and_returns_columns(tmp_path):
    path = tmp_path / "raw.csv"
    path.write_text(
        "\n".join(
            [
                "Date,RFID,Temperature,Session Name,Matrix Name,Zone",
                "2025/05/24 11:15:25,ABC123,37.5,session1,matrix1,1",
            ]
        )
    )
    df = read_raw_uid_csv(path)
    assert {
        "datetime",
        "rfid",
        "temperature",
        "session_name",
        "matrix_name",
        "zone",
    }.issubset(df.columns)
    assert df["rfid"][0] == "ABC123"


def test_read_raw_uid_csv_errors_on_missing_columns(tmp_path):
    path = tmp_path / "raw.csv"
    path.write_text(
        "\n".join(
            [
                "Date,RFID,Temperature,Session Name,Matrix Name",
                "2025/05/24 11:15:25,ABC123,37.5,session1,matrix1",
            ]
        )
    )
    with pytest.raises(ValueError, match="Missing required"):
        read_raw_uid_csv(path)


def test_read_raw_uid_csv_errors_on_bad_datetime(tmp_path):
    path = tmp_path / "raw.csv"
    path.write_text(
        "\n".join(
            [
                "Date,RFID,Temperature,Session Name,Matrix Name,Zone",
                "bad-date,ABC123,37.5,session1,matrix1,1",
            ]
        )
    )
    with pytest.raises(ValueError, match="Failed to parse datetime"):
        read_raw_uid_csv(path)


def test_extract_base_name_strips_uid_suffix():
    assert extract_base_name("exp_1_of_3.CSV") == "exp"
    assert extract_base_name("/tmp/exp_2_of_3.CSV") == "exp"
    assert (
        extract_base_name("session_2024_01_01_99_10_of_12.CSV")
        == "session_2024_01_01_99"
    )
    assert extract_base_name("exp_1_of_3.csv") == "exp_1_of_3.csv"
