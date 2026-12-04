"""Source-bound local qualification; never a market-pilot admission."""
from .. import qualify as q
from .context import CONTEXT

ROOT = q.ROOT
PARENT = ROOT / ".maturin/q121-16-4/attempt-001"
LANE = PARENT / CONTEXT.lane
WHEELS = PARENT / ("native-wheel-" + CONTEXT.prefix)
CANDIDATE = PARENT / ("native-candidate-" + CONTEXT.prefix + ".json")
ADMISSION = ROOT / "docs/upgrades/q121-16-4" / CONTEXT.admission
PYTHON = "/root/bobby/pool_alpha/.venv/bin/python"
ROOTS = tuple(PARENT / "scratch" / (CONTEXT.prefix + "-" + n) for n in ("cargo", "import", "pytest"))
TARGET = ROOTS[1]


def pins(*, rust_only=False, owner_only=False):
    values = q.pins(rust_only=rust_only, tools_only=owner_only)
    if owner_only:
        for name in ("test_dust164_qualification.py", "test_riskprice164_qualification.py",
                     "test_carry_price_fee164_context.py"):
            path = ROOT / "tests/tools" / name
            values[str(path.relative_to(ROOT))] = q.digest(path)
    values[str(ADMISSION.relative_to(ROOT))] = q.digest(ADMISSION)
    folder = ROOT / "tools/q121_runtime/riskprice164"
    paths = (folder / name for name in ("__init__.py", "run.py", "context.py")) if rust_only else folder.glob("*.py")
    for path in paths:
        values[str(path.relative_to(ROOT))] = q.digest(path)
    return values
