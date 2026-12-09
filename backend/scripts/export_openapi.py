"""Write the OpenAPI spec to docs/openapi.json (run from the backend directory).

uv run python scripts/export_openapi.py          # write
uv run python scripts/export_openapi.py --check  # exit 1 if docs/openapi.json is stale
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import REPO_ROOT  # noqa: E402
from app.main import create_app  # noqa: E402

TARGET = REPO_ROOT / "docs" / "openapi.json"


def render() -> str:
    spec = create_app().openapi()
    return json.dumps(spec, indent=2, ensure_ascii=False, sort_keys=True) + "\n"


def main() -> int:
    content = render()
    if "--check" in sys.argv:
        current = TARGET.read_text(encoding="utf-8") if TARGET.exists() else ""
        if current != content:
            print(f"{TARGET} is out of date; run scripts/export_openapi.py", file=sys.stderr)
            return 1
        print("docs/openapi.json is up to date")
        return 0
    TARGET.write_text(content, encoding="utf-8")
    print(f"Wrote {TARGET}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
