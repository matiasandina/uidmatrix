# uidmatrix

Python interface for UID Mouse Matrix exports.

This is a Polars-first port of the R `uid` package. See `PORT_SPEC.md` for the
translation contract and remaining parity work.

## Development

```bash
uv sync --group dev
uv run pytest
uv run ruff check .
uv run ruff format .
```

The package intentionally does not depend on pandas.
