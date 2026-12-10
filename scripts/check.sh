#!/usr/bin/env bash
# Run every automated check for the repository. Exit code != 0 if anything fails.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export NEXT_TELEMETRY_DISABLED=1

echo "== backend: ruff ==";        (cd "$ROOT/backend" && uv run ruff check . && uv run ruff format --check .)
echo "== backend: mypy ==";        (cd "$ROOT/backend" && uv run mypy app tests)
echo "== backend: pytest ==";      (cd "$ROOT/backend" && uv run pytest -q -rfEs)
echo "== backend: openapi ==";     (cd "$ROOT/backend" && uv run python scripts/export_openapi.py --check)
echo "== frontend: lint ==";       (cd "$ROOT/frontend" && npm run lint)
echo "== frontend: unit tests ==";  (cd "$ROOT/frontend" && npm test)
echo "== frontend: typecheck ==";  (cd "$ROOT/frontend" && npm run typecheck)
echo "== frontend: build ==";      (cd "$ROOT/frontend" && npm run build)
echo "ALL CHECKS PASSED"
