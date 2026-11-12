"""Immutable paths for separately approved qualification generations."""
from dataclasses import dataclass
import os
from pathlib import Path

from .. import qualify as q

ROOT = Path(__file__).resolve().parents[3]
PHASE = ROOT / ".maturin/q121-16-5/attempt-001"
PYTHON = "/root/bobby/pool_alpha/.venv/bin/python"
ENV = "Q121_FX_NATIVE_CONTEXT"


@dataclass(frozen=True)
class Context:
    key: str = "fx-v1"

    def __post_init__(self):
        if self.key not in {"fx-v1", "fx-public-v2"}:
            raise ValueError("unregistered FX qualification context")

    @property
    def lane(self):
        return PHASE / ("fx-native-qualification-01" if self.key == "fx-v1" else "fx-public-successor-01")

    @property
    def wheels(self):
        return PHASE / "native-wheel-fx-v1"

    @property
    def candidate(self):
        return PHASE / ("native-candidate-fx-v1.json" if self.key == "fx-v1" else "native-candidate-fx-public-v2.json")

    @property
    def roots(self):
        names = ("cargo", "import", "pytest") if self.key == "fx-v1" else ("import", "pytest")
        prefix = "fx-native-" if self.key == "fx-v1" else "fx-public-"
        return tuple(PHASE / "scratch" / (prefix + n) for n in names)

    @property
    def target(self):
        return self.roots[-2]

    @property
    def pytest_root(self):
        return self.roots[-1]

    @property
    def order(self):
        return (("pure", "rust-engine", "rust-dependents", "native-build", "stage", "identity", "fx", "regression", "architecture")
                if self.key == "fx-v1" else ("pure", "collect", "stage", "identity", "fx", "regression", "architecture"))

    @property
    def build_receipt(self):
        return PHASE / "fx-native-qualification-01/commands/native-build/receipt.json"

    @property
    def scratch_cap(self):
        return 4 * 1024**3 if self.key == "fx-v1" else 512 * 1024**2


CONTEXT = Context(os.environ.get(ENV, "fx-v1"))
REGISTRATION = ROOT / "docs/upgrades/q121-16-5" / ("FX_NATIVE_EXECUTION_REGISTRATION.md"
    if CONTEXT.key == "fx-v1" else "FX_PUBLIC_SUCCESSOR_REGISTRATION.md")


def source_pins():
    values = q.pins()
    for folder in ("tools/q121_runtime/fxnative165", "tests/liquidity_q121165"):
        for path in (ROOT / folder).glob("*.py"):
            values[str(path.relative_to(ROOT))] = q.digest(path)
    for name in ("tests/tools/test_fxnative165_qualification.py",
                 "tests/tools/test_dust164_qualification.py", "tests/conftest.py",
                 "tools/check_module_architecture.py", "contracts/module_ownership.json",
                 "pyproject.toml", "rust-toolchain.toml",
                 "docs/upgrades/q121-16-5/FX_NATIVE_ACCEPTANCE_PLAN.md",
                 str(REGISTRATION.relative_to(ROOT))):
        values[name] = q.digest(ROOT / name)
    return dict(sorted(values.items()))


def resources(*, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    scratch = sum(q.scratch_bytes(p) for p in CONTEXT.roots)
    nonraw = q.retained_bytes(PHASE) - q.scratch_bytes(PHASE / "one-day-source-01/archives")
    retained = q.scratch_bytes(CONTEXT.lane)
    floor = 5 * 1024**3
    if entry:
        floor += max(0, CONTEXT.scratch_cap - scratch) + max(0, 16 * 1024**2 - retained)
    if (fs.f_bavail * fs.f_frsize < floor or fs.f_favail < 10000 or ram < 512 * 1024**2
            or scratch > CONTEXT.scratch_cap or retained > 16 * 1024**2 or nonraw > 96 * 1024**2):
        raise ValueError("FX_QUALIFICATION_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=ram, scratch_bytes=scratch,
                retained_bytes=retained, phase_nonraw_bytes=nonraw)
