"""Python interface for UID Mouse Matrix exports."""

from pyuid.activity import calculate_activity, downsample_activity
from pyuid.batch import process_all_uid_files
from pyuid.bouts import estimate_sampling_interval, quantify_temp_bouts
from pyuid.io import extract_base_name, find_raw_export_files, read_raw_uid_csv
from pyuid.post_processing import interpolate_gaps
from pyuid.temperature import (
    clean_raw_uid,
    downsample_temperature,
    flag_temperature_outliers,
    plot_downsampled_temperature,
    plot_outliers,
)

__all__ = [
    "calculate_activity",
    "clean_raw_uid",
    "downsample_activity",
    "downsample_temperature",
    "estimate_sampling_interval",
    "extract_base_name",
    "find_raw_export_files",
    "flag_temperature_outliers",
    "interpolate_gaps",
    "plot_downsampled_temperature",
    "plot_outliers",
    "process_all_uid_files",
    "quantify_temp_bouts",
    "read_raw_uid_csv",
]
