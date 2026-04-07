# uidmatrix Port Spec

This package is a Python port of the sibling R package at `../uid`.

## Scope

The first-class public API should preserve the R package's preprocessing names where
that helps users migrate scripts:

- `read_raw_uid_csv`
- `flag_temperature_outliers`
- `downsample_temperature`
- `clean_raw_uid`
- `calculate_activity`
- `downsample_activity`
- `interpolate_gaps`
- `quantify_temp_bouts`
- `process_all_uid_files`

Internal helpers may use Python naming and implementation details, but exported
functions should remain recognizable.

## Dataframe Backend

Use Polars for tabular processing. Do not add pandas as a dependency and do not
return pandas objects. PyArrow can be added later for Arrow-native interchange or
dataset scanning if the batch workflow needs it.

All exported dataframe functions accept and return `polars.DataFrame`.

## Behavioral Parity

The port should match these R behaviors:

- Clean CSV headers with snake_case names.
- Require raw UID columns: `date`, `rfid`, `temperature`, `session_name`,
  `matrix_name`, and `zone`.
- Parse raw `date` into `datetime`, erroring if any rows fail.
- Flag temperature jumps per `rfid` after sorting by `datetime`.
- Downsample temperature by median and activity by summed transition distance.
- Complete missing time bins over observed `session_name`/`rfid`/`matrix_name`
  groups.
- Preserve the 8-zone UID Mouse Matrix coordinate model and inch-based transition
  distances from the R package.
- Quantify temperature bouts with strict and inclusive duration modes.
- Keep `greedy=True` bout filling semantics for short null gaps.

## Pythonic Adjustments

- Use `pathlib.Path` inputs anywhere a path is accepted.
- Replace interactive overwrite prompts with an explicit `overwrite` policy in
  batch processing: `"error"`, `"skip"`, or `"replace"`.
- Plotting functions return the output path after writing PNG files.
- Raise `ValueError` or `FileExistsError` for user-correctable data and file
  problems.

## Docs

Docs are scaffolded with Posit's `great-docs`, which generates a Quarto site and
GitHub Pages workflow for Python package API documentation. If that ends up too
immature for this package, the source layout is still compatible with a typical
Quarto/`quartodoc`, MkDocs, or Sphinx setup.

## Remaining Work

- Add real raw UID fixture files from the R package or lab exports.
- Validate Polars outputs against the R package on the same fixture CSVs.
- Port Excel export helpers if they are still used.
- Decide whether plotting should be core or an optional dependency extra.
- Publish only after the package name and GitHub repository name are confirmed.
