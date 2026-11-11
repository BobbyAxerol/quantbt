"""Fixed public source workload and byte-pinned historical reference loader."""
import hashlib
from pathlib import Path

from .source import Row
from .units import MS

ROOT = Path(__file__).resolve().parents[3]
BASELINE = ROOT / ".maturin/q121-16-5/attempt-001/preparation-successor-03/historical/view.py"
BASELINE_SHA = "1c5190bbc22e3e1a65b3bc36689b440587fd1baadefdceb6604cae82b9719e3a"


def historical_view():
    raw = BASELINE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != BASELINE_SHA:
        raise ValueError("HISTORICAL_REFERENCE_CHANGED")
    namespace = {"__name__": "historical_reference", "__package__": __package__}
    exec(compile(raw, str(BASELINE), "exec"), namespace)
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
