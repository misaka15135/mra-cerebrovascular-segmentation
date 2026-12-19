"""Keep synthetic test cases short enough for Windows version directories."""

import os
from pathlib import Path
from tempfile import gettempdir


if os.name == "nt" and "PYTEST_DEBUG_TEMPROOT" not in os.environ:
    # Pytest adds a long test name before the M4 run ID and full SHA-256 version.
    workspace = Path(__file__).resolve().parents[1] / "outputs"
    root = min((workspace, Path(gettempdir()) / "mra-tests"), key=lambda path: len(str(path)))
    root.mkdir(exist_ok=True)
    os.environ["PYTEST_DEBUG_TEMPROOT"] = str(root)
