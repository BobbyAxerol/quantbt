"""Fixed public source workload and byte-pinned historical reference loader."""
import hashlib
from pathlib import Path
import subprocess

from .source import Row
from .units import MS

ROOT = Path(__file__).resolve().parents[3]
BASELINE = ROOT / ".maturin/q121-16-5/attempt-001/preparation-successor-03/historical/view.py"
BASELINE_SHA = "1c5190bbc22e3e1a65b3bc36689b440587fd1baadefdceb6604cae82b9719e3a"
BASELINE_BLOB = "b5a6bf49c653650bab9f4136cec68d46a5b5479b:tools/q121_runtime/limited165/view.py"


def historical_view():
    if BASELINE.exists() or BASELINE.is_symlink():
        raw = BASELINE.read_bytes()
        name = str(BASELINE)
    else:
        raw = subprocess.check_output(["git", "show", BASELINE_BLOB], cwd=ROOT)
        name = BASELINE_BLOB
    if hashlib.sha256(raw).hexdigest() != BASELINE_SHA:
        raise ValueError("HISTORICAL_REFERENCE_CHANGED")
    namespace = {"__name__": "historical_reference", "__package__": __package__}
    exec(compile(raw, name, "exec"), namespace)
    return namespace["ReferenceView"]


def tape(count=128):
    opening = tuple([(1, 10_000 - p, 1000) for p in range(400)]
                    + [(-1, 10_100 + p, 1000) for p in range(400)])
    result = [Row(1, 0, "snapshot", opening)]
    for i in range(1, count):
        p = 10_101 + (i - 1) // 2 % 300
        quantity = 0 if i % 2 else 1000 + i
        result.append(Row(i + 1, i * MS, "absolute", ((-1, p, quantity),)))
    return tuple(result)


def consume(view_type, rows):
    view = view_type()
    signature = []
    for row in rows:
        view.apply(row)
        signature.append((view.quote(row.at, 1, 1), view.quote(row.at, -1, 5), view.mid(row.at)))
    return signature, view.levels, view.blocked
