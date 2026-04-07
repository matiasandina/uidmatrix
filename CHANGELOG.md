# Changelog

All notable changes to `uidmatrix` will be documented in this file.

The project follows semantic versioning. Releases are created from Git tags such
as `v0.1.0`.

## 0.1.0 - Unreleased

- Initial Python package scaffold using `uv`, Ruff, pytest, and Great Docs.
- Ported core preprocessing functions from the R `uid` package:
  `read_raw_uid_csv`, `flag_temperature_outliers`, `downsample_temperature`,
  `calculate_activity`, `downsample_activity`, `interpolate_gaps`,
  `quantify_temp_bouts`, and `process_all_uid_files`.
- Added GitHub Pages documentation workflow.
