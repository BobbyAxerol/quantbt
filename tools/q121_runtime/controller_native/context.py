"""Fixed qualification identity and conservative resource/command limits."""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import time

from .. import qualify as q
from ..packet_native.context import LIBPYTHON, TOOLCHAIN

ROOT = Path(__file__).resolve().parents[3]
START = 1794661699
DEADLINE = START + 2700
ORDER = ("pure", "toolchain", "rust-engine", "rust-dependents", "rust-ffi",
         "native-build", "stage", "surface", "architecture")
TESTS = ("tests/tools/test_controller_native_context.py", "tests/tools/test_controller_native_surface.py")
WITNESSES = (
    "literal_levels_round_only_final_prices_after_native_binary_boundary",
    "entry_is_next_open_actual_basis_and_terminal_exposure_is_not_flattened",
    "favorable_open_gap_then_stop_touch_uses_stop_at_range_availability",
    "partial_reversal_blocks_opposite_and_full_reversal_shares_one_capacity",
    "partial_entry_exit_and_source_retries_never_replenish_capacity",
    "native_currency_shortfall_is_not_hidden_by_entry_budget",
    "audit_capacity_rejects_before_controller_or_financial_mutation",
    "non_audit_retention_is_explicitly_unavailable_not_truncated",
    "legacy_none_and_failure_reports_retain_controller_state_when_present",
)


@dataclass(frozen=True)
class Context:
    root: Path = ROOT
    generation: str = "controller-v1"

    def __post_init__(self):
        if not self.root.is_absolute() or self.root.is_symlink() or self.root.resolve() != self.root:
            raise ValueError("canonical repository required")
        if self.generation != "controller-v1":
            raise ValueError("unregistered generation")

    @property
    def lane(self):
        return self.root / ".maturin/q121-16-6/attempt-001/controller-native-01"

    @property
    def wheels(self):
        return self.lane / "wheels"

    @property
    def roots(self):
        return tuple(self.lane / "scratch" / name for name in ("cargo", "ffi-tests", "import", "pytest"))

    @property
    def python(self):
        return str(self.root / ".venv/bin/python")

    @property
    def candidate(self):
        return self.lane / "candidate.json"

    @property
    def tests(self):
        return TESTS

    def command(self, name):
        if name not in ORDER:
            raise ValueError("unregistered command")
        rust = [str(TOOLCHAIN / "cargo"), "test", "--offline", "--locked", "--manifest-path", "rust/Cargo.toml"]
        worker = [self.python, "-B", "-m", "tools.q121_runtime.controller_native.worker"]
        table = {
            "pure": [*worker, "pure"], "toolchain": [*worker, "toolchain"],
            "rust-engine": [*rust, "-p", "quantbt-engine", "--", "--test-threads=1"],
            "rust-dependents": [*rust, *[arg for part in ("domain", "execution", "strategy-ir", "batch", "portfolio", "package")
                                       for arg in ("-p", "quantbt-" + part)], "--", "--test-threads=1"],
            "rust-ffi": [*rust, "-p", "quantbt-native", "--lib", "--", "--test-threads=1"],
            "native-build": [self.python, "-m", "maturin", "build", "--offline", "--locked", "--release",
                             "--manifest-path", "rust/native_event/Cargo.toml", "--interpreter", self.python,
                             "--out", str(self.wheels.relative_to(self.root))],
            "stage": [*worker, "stage"], "surface": [*worker, "surface"],
            "architecture": [self.python, "-B", "tools/check_module_architecture.py"],
        }
        return table[name]

    def environment(self, name, inherited=None):
        self.command(name)
        env = {k: v for k, v in (os.environ if inherited is None else inherited).items()
               if not k.startswith(("CARGO_", "RUST", "PYO3_", "PYTEST_", "Q121_", "QUANTBT_"))
               and k not in {"PYTHONPATH", "PYTHONHOME", "LD_PRELOAD", "LD_LIBRARY_PATH"}}
        env.update(PATH=str(TOOLCHAIN) + os.pathsep + env.get("PATH", "/usr/bin:/bin"),
            PYTHONPATH=str(self.root), PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
            PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", CARGO_BUILD_JOBS="1", CARGO_INCREMENTAL="0",
            CARGO_NET_OFFLINE="true", CARGO_TARGET_DIR=str(self.roots[0]), PYO3_PYTHON=self.python,
            RUSTFLAGS="", CARGO_ENCODED_RUSTFLAGS="", RUSTDOCFLAGS="", RUST_TEST_THREADS="1",
            OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1",
            NUMEXPR_NUM_THREADS="1", TMPDIR=str(self.roots[3]), MPLCONFIGDIR=str(self.roots[3] / "mpl"))
        if name == "rust-ffi":
            env["CARGO_TARGET_DIR"] = str(self.roots[1])
            env["RUSTFLAGS"] = "-C link-arg=" + str(LIBPYTHON)
            env.pop("CARGO_ENCODED_RUSTFLAGS")
        if name == "surface":
            env["PYTHONPATH"] = os.pathsep.join((str(self.roots[2]), str(self.root / "src"), str(self.root)))
        return env


def resources(context, *, entry=False):
    fs = os.statvfs(context.root)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    scratch = q.scratch_bytes(context.lane / "scratch")
    retained = q.retained_bytes(context.lane)
    floor = 5 * 1024**3
    if entry:
        floor += max(0, 4 * 1024**3 - scratch) + max(0, 32 * 1024**2 - retained)
    if (fs.f_bavail * fs.f_frsize < floor or fs.f_favail < 10000 or ram < 512 * 1024**2
            or scratch > 4 * 1024**3 or retained > 32 * 1024**2):
        raise ValueError("CONTROLLER_NATIVE_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def spent(context, *, permit_failure=False):
    seconds = 30.0
    for entry in (context.lane / "commands").glob("*/entry.json"):
        path = entry.with_name("receipt.json")
        if not path.is_file():
            raise ValueError("nonterminal command: no implicit retry")
        value = json.loads(path.read_bytes())
        seconds += value["wall_seconds"]
        if value["status"] != "PASS" and not permit_failure:
            raise ValueError("failure retained: successor approval required")
    return seconds


def available_seconds(context, *, now=None):
    return min(900, 1800 - spent(context) - 60, DEADLINE - (time.time() if now is None else now) - 60)
