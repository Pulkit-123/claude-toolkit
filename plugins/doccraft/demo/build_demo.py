"""Builds demo/example_report.md into demo/out/: the .docx, a PDF and page images.

    python demo/build_demo.py            (add --no-word on macOS to leave Word alone)
"""

from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

from build import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(
        main([str(HERE / "example_report.md"), "-o", str(HERE / "out" / "example_report.docx"), *sys.argv[1:]])
    )
