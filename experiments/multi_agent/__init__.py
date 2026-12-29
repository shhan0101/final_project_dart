"""Load shared DART helpers only for experimental entry points."""
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
SHARED = HERE.parents[1] / "revenue_extraction"
# Production modules still use flat imports when run through run.cmd.
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))


def script_hashes():
    return {p.relative_to(HERE.parents[1]).as_posix(): sha256(p.read_bytes()).hexdigest()
            for folder in (SHARED, HERE) for p in folder.glob("*.py")}
