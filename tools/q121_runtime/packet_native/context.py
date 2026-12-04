"""Immutable Packet A paths, approved command roster and financial-work limits."""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import time

from .. import qualify as q

ROOT = Path(__file__).resolve().parents[3]
TOOLCHAIN = Path.home() / ".rustup/toolchains/stable-x86_64-unknown-linux-gnu/bin"
LIBPYTHON = Path("/usr/lib/x86_64-linux-gnu/libpython3.12.so.1.0")
ORDER = ("pure", "toolchain", "rust-engine", "rust-dependents", "rust-ffi", "native-build",
         "stage", "surface", "architecture")
TESTS = ("tests/tools/test_packet_native_context.py", "tests/tools/test_packet_native_surface.py",
         "tests/tools/test_dust164_qualification.py")


@dataclass(frozen=True)
class Context:
    root: Path = ROOT
    generation: str = "original"

    def __post_init__(self):
        if not self.root.is_absolute() or self.root.is_symlink() or self.root.resolve() != self.root:
            raise ValueError("canonical absolute Packet A repository required")
        if self.generation not in {"original","fixture-successor"}:
            raise ValueError("unregistered Packet A generation")

    @property
    def phase(self):
        return self.root / ".maturin/q121-16-5/attempt-001"

    @property
    def lane(self):
        return self.phase / ("packet-a-native-qualification-01" if self.generation == "original"
                             else "packet-a-native-qualification-02")

    @property
    def grant_path(self):
        return self.phase / "packet-a-native-qualification-01/grant.json"

    @property
    def order(self):
        return ORDER if self.generation == "original" else (
            "pure","rust-engine","rust-integrations","rust-dependents","rust-ffi",
            "native-build","stage","surface","architecture")

    @property
    def tests(self):
        return TESTS if self.generation == "original" else (
            TESTS[0],"tests/tools/test_packet_native_recovery.py")

    @property
    def wheels(self):
        return self.phase / "native-wheel-packet-a-v1"

    @property
    def python(self):
        return str(self.root / ".venv/bin/python")

    @property
    def roots(self):
        return tuple(self.phase / "scratch" / ("packet-a-native-" + name)
                     for name in ("cargo", "ffi-tests", "import", "pytest"))

    @property
    def candidate(self):
        return self.lane / "candidate.json"

    def grant(self):
        value = json.loads(self.grant_path.read_bytes())
        if (value["owner_approved"] is not True or value["started_at"] != 1794604170
                or value["deadline"] != 1794606870 or value["command_seconds"] != 1800
                or value["python_financial_calls_authorized"] != 0):
            raise ValueError("Packet A grant mismatch")
        return value

    def command(self, name):
        if name not in self.order:
            raise ValueError("unregistered Packet A command")
        rust = [str(TOOLCHAIN / "cargo"), "test", "--offline", "--locked",
                "--manifest-path", "rust/Cargo.toml"]
        worker = [self.python, "-B", "-m", "tools.q121_runtime.packet_native.worker"]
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
        if name not in table:
            if name != "rust-integrations" or self.generation != "fixture-successor":
                raise ValueError("unregistered Packet A command")
        if self.generation == "fixture-successor" and name in {"rust-engine","rust-integrations"}:
            reuse = json.loads((self.lane/"reuse.json").read_bytes())
            if name == "rust-integrations":
                return [*rust,"-p","quantbt-engine",*[arg for target in reuse["integration_targets"]
                    for arg in ("--test",target)],"--","--test-threads=1"]
            passed = reuse["passed_unit_nodes"]
            if len(passed) != len(set(passed)) or len(passed) != 476:
                raise ValueError("exact prior unit PASS roster required")
            return [*rust,"-p","quantbt-engine","--lib","--","--test-threads=1",
                    *[arg for node in passed for arg in ("--skip",node)]]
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
            NUMEXPR_NUM_THREADS="1", TMPDIR=str(self.roots[3]), MPLCONFIGDIR=str(self.roots[3]/"mpl"))
        env["Q121_PACKET_A_CONTEXT"] = self.generation
        if name == "rust-ffi":
            env["CARGO_TARGET_DIR"] = str(self.roots[1])
            env["RUSTFLAGS"] = "-C link-arg=" + str(LIBPYTHON)
            env.pop("CARGO_ENCODED_RUSTFLAGS")
        if name == "surface":
            env["PYTHONPATH"] = os.pathsep.join((str(self.roots[2]), str(self.root/"src"), str(self.root)))
        return env


def resources(context, *, entry=False, full=False):
    fs = os.statvfs(context.root)
    ram = next(int(row.split()[1])*1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    scratch = sum(q.scratch_bytes(root) for root in context.roots)
    retained = sum(q.scratch_bytes(context.phase/name) for name in (
        "packet-a-native-qualification-01","packet-a-native-qualification-02")) + q.scratch_bytes(context.wheels)
    floor = 5*1024**3
    if entry:
        floor += max(0, 4*1024**3-scratch) + max(0, 16*1024**2-retained)
    if (fs.f_bavail*fs.f_frsize < floor or fs.f_favail < 10000 or ram < 512*1024**2
            or scratch > 4*1024**3 or retained > 16*1024**2):
        raise ValueError("PACKET_A_NATIVE_RESOURCE_GUARD")
    nonraw = None
    if full:
        nonraw = q.retained_bytes(context.phase) - q.scratch_bytes(context.phase/"one-day-source-01/archives")
        if nonraw > 96*1024**2:
            raise ValueError("PACKET_A_PHASE_RETAINED_GUARD")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize,free_inodes=fs.f_favail,
                ram_available_bytes=ram,scratch_bytes=scratch,retained_bytes=retained,phase_nonraw_bytes=nonraw)


def spent(context, *, permit_failure=False):
    seconds = context.grant()["metadata_allowance_seconds"]
    if context.generation == "fixture-successor":
        seconds += json.loads((context.lane/"seal.json").read_bytes())["predecessor_actual_command_seconds"]
    for entry in (context.lane/"commands").glob("*/entry.json"):
        path = entry.with_name("receipt.json")
        if not path.is_file():
            raise ValueError("nonterminal command: no implicit retry")
        value = json.loads(path.read_bytes())
        seconds += value["wall_seconds"]
        if value["status"] != "PASS" and not permit_failure:
            raise ValueError("failure retained: successor approval required")
    return seconds


def available_seconds(context, *, now=None):
    grant = context.grant()
    current = time.time() if now is None else now
    return min(900, 1800-spent(context)-60, grant["deadline"]-current-60)


def current():
    return Context(generation=os.environ.get("Q121_PACKET_A_CONTEXT","original"))
