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
        if self.key not in {"fx-v1", "fx-public-v2", "fx-owner-v3", "fx-n13-v4", "fx-guard-v5"}:
            raise ValueError("unregistered FX qualification context")

    @property
    def lane(self):
        return PHASE / {"fx-v1": "fx-native-qualification-01",
                        "fx-public-v2": "fx-public-successor-01",
                        "fx-owner-v3": "fx-owner-successor-01",
                        "fx-n13-v4": "fx-n13-cold-successor-01",
                        "fx-guard-v5": "fx-regression-guard-successor-01"}[self.key]

    @property
    def wheels(self):
        return PHASE / "native-wheel-fx-v1"

    @property
    def candidate(self):
        return PHASE / ("native-candidate-" + self.key + ".json")

    @property
    def roots(self):
        names = ("cargo", "import", "pytest") if self.key == "fx-v1" else ("import", "pytest")
        prefix = {"fx-v1": "fx-native-", "fx-public-v2": "fx-public-", "fx-owner-v3": "fx-owner-",
                  "fx-n13-v4": "fx-n13-", "fx-guard-v5": "fx-guard-"}[self.key]
        return tuple(PHASE / "scratch" / (prefix + n) for n in names)

    @property
    def target(self):
        return self.roots[-2]

    @property
    def pytest_root(self):
        return self.roots[-1]

    @property
    def order(self):
        if self.key == "fx-guard-v5":
            return ("pure", "stage", "identity", "regression", "architecture")
        if self.key == "fx-n13-v4":
            return ("pure", "cold", "stage", "identity", "regression", "architecture")
        return (("pure", "rust-engine", "rust-dependents", "native-build", "stage", "identity", "fx", "regression", "architecture")
                if self.key == "fx-v1" else ("pure", "collect", "stage", "identity", "fx", "regression", "architecture"))

    @property
    def build_receipt(self):
        return PHASE / "fx-native-qualification-01/commands/native-build/receipt.json"

    @property
    def scratch_cap(self):
        return 4 * 1024**3 if self.key == "fx-v1" else 512 * 1024**2

    @property
    def previous_calls(self):
        return {"fx-owner-v3": 24, "fx-n13-v4": 45, "fx-guard-v5": 45}.get(self.key, 0)

    @property
    def fx_targets(self):
        public = "tests/liquidity_q121165/test_fxnative165_public.py"
        if self.key == "fx-owner-v3":
            public += "::test_n07_n14_financial_owner_rejects_legacy_rewind_and_owns_output"
        return (public, "tests/liquidity_q121165/test_fxnative165_packages.py")


CONTEXT = Context(os.environ.get(ENV, "fx-v1"))
REGISTRATION = ROOT / "docs/upgrades/q121-16-5" / {
    "fx-v1": "FX_NATIVE_EXECUTION_REGISTRATION.md",
    "fx-public-v2": "FX_PUBLIC_SUCCESSOR_REGISTRATION.md",
    "fx-owner-v3": "FX_OWNER_SUCCESSOR_REGISTRATION.md",
    "fx-n13-v4": "FX_N13_SUCCESSOR_REGISTRATION.md",
    "fx-guard-v5": "FX_REGRESSION_GUARD_REGISTRATION.md"}[CONTEXT.key]


def source_pins():
    values = q.pins()
    if CONTEXT.key in {"fx-n13-v4", "fx-guard-v5"}:
        name = "tests/tools/test_fxnative165_n13_oracle.py"
        values[name] = q.digest(ROOT / name)
    if CONTEXT.key == "fx-guard-v5":
        name = "tests/tools/test_fxnative165_read_guard.py"
        values[name] = q.digest(ROOT / name)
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
