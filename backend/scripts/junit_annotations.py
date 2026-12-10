"""Print failed tests from a JUnit XML file as GitHub Actions error annotations (CI helper)."""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def main(path: str) -> None:
    if not Path(path).exists():
        return
    for case in ET.parse(path).getroot().iter("testcase"):
        for tag in ("failure", "error"):
            node = case.find(tag)
            if node is not None:
                text = f"{node.get('message', '')}\n{node.text or ''}"[-6000:]
                text = text.replace("%", "%25").replace("\r", "").replace("\n", "%0A")
                print(f"::error title={case.get('name')}::{text}")


if __name__ == "__main__":
    main(sys.argv[1])
