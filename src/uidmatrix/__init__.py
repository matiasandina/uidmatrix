"""Python interface for UID Mouse Matrix exports."""

from uidmatrix.__about__ import __version__ as __version__
from uidmatrix.activity import calculate_activity, downsample_activity
from uidmatrix.batch import process_all_uid_files
from uidmatrix.bouts import estimate_sampling_interval, quantify_temp_bouts
from uidmatrix.io import extract_base_name, find_raw_export_files, read_raw_uid_csv
from uidmatrix.post_processing import interpolate_gaps
from uidmatrix.temperature import (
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
