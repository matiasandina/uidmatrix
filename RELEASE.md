# Release Checklist

1. Update `CHANGELOG.md`.
2. Update `src/uidmatrix/__about__.py`.
3. Run local checks:

   ```bash
   uv sync --group dev --group docs
   uv run pytest
   uv run ruff check .
   uv run ruff format --check .
   uv run great-docs lint
   uv run great-docs build
   uv build
   ```

4. Commit the release changes.
5. Create and push a signed version tag:

   ```bash
   git tag -s v0.1.0 -m "uidmatrix 0.1.0"
   git push origin main v0.1.0
   ```

6. Create a GitHub release from the tag.
7. If publishing to PyPI, configure PyPI trusted publishing for
   `matiasandina/uidmatrix` before relying on the release workflow.
