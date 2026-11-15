"""Offline Rust owner qualification; no wheel, Python finance or optimizer."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from . import qualify as q
from . import carry167_coordinator_lane as base
from .controller_controls_source import allocated
from .controller_ingress_native import spent
from .final166_visual_lane import verify
from .packet_native.context import TOOLCHAIN

ROOT = base.ROOT
PREIMAGES = ROOT / ".maturin/q121-16-7/attempt-001/legacy-target-owner-preimages-01"
ORDER = ("pure", "architecture", "rust-owners", "rust-regression", "verify-rust")
TESTS = ("tests/q12116/test_legacy167_target_lane.py",)
TEST_IMPORTS = ("tests/q12116/__init__.py",)
ADMISSION = "docs/upgrades/q121-16/LEGACY_TARGET_OWNER_ADMISSION.md"
DEADLINE = datetime(2026, 11, 15, 18, 19, 11, tzinfo=timezone.utc).timestamp()
SOURCE = {"domain-lib.rs": ("rust/crates/quantbt-domain/src/lib.rs", "27a2c5a8e6aaff3e761092835429fb6f80350b44105974d415162cf475acc62f"),
    "target.rs": ("rust/crates/quantbt-execution/src/target.rs", "6f5dc451b19891f9b4988cb14ffff06435314bb81e9c6dbe139df3065e2e9453")}
WITNESS_FILES = {"rust/crates/quantbt-domain/src/execution_work_tests.rs": "execution_work::tests::",
    "rust/crates/quantbt-execution/src/target_work_tests.rs": "target::work_tests::"}


class Context(base.Context):
    @property
    def lane(self): return ROOT / ".maturin/q121-16-7/attempt-001/legacy-target-owner-01"
    @property
    def tests(self): return TESTS
    @property
    def order(self): return ORDER
    def command(self, name):
        if name not in ORDER: raise ValueError("registered legacy native-owner command required")
        if name == "architecture": return [self.python, "-B", "tools/check_module_architecture.py"]
        if name.startswith("rust-"):
            crates = ("domain", "execution") if name == "rust-owners" else ("engine", "strategy-ir", "batch", "portfolio", "package")
            return [str(TOOLCHAIN / "cargo"), "test", "--offline", "--locked", "--manifest-path", "rust/Cargo.toml",
                *[arg for crate in crates for arg in ("-p", "quantbt-" + crate)], "--lib", "--", "--test-threads=1"]
        return [self.python, "-B", "-m", "tools.q121_runtime.legacy167_target_lane", "worker", name]
    def environment(self, name, inherited=None):
        env = super().environment(name, inherited)
        env.update(CARGO_PROFILE_DEV_DEBUG="0", CARGO_PROFILE_TEST_DEBUG="0")
        return env
    def rss_limit(self, name): return (2048 if name.startswith("rust-") else 512) * 1024**2


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1]) * 1024 for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane / "scratch"), q.retained_bytes(context.lane) + allocated(PREIMAGES)
    forecast = max(0, 2 * 1024**3 - scratch) + max(0, 32 * 1024**2 - retained)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000 or ram < 512 * 1024**2
            or scratch > 2 * 1024**3 or retained > 32 * 1024**2):
        raise ValueError("LEGACY_TARGET_OWNER_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
        ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def rust_witnesses():
    rows = {}
    for name, prefix in WITNESS_FILES.items():
        text = (ROOT / name).read_text()
        functions = re.findall(r"#\[test\]\s*(?:#\[[^\n]+\]\s*)*fn\s+(\w+)\s*\(", text)
        if not functions or len(functions) != len(set(functions)) or "#[ignore" in text:
            raise ValueError("nonempty exact nonignored Rust owner witnesses required: " + name)
        rows[name] = [prefix + fn for fn in functions]
    return rows


def seal(context, *, writers_done=False):
    if not writers_done or context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("finished writers and fresh unexpired native-owner lane required")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools", *TESTS, *TEST_IMPORTS, ADMISSION, "contracts/module_ownership.json", "pyproject.toml", "uv.lock"], cwd=ROOT).decode().split("\0")
    pins = {n: q.digest(ROOT / n) for n in names if n and (ROOT / n).is_file()}
    if not all(n in pins for n in (*TESTS, *TEST_IMPORTS, *WITNESS_FILES)): raise ValueError("complete owner source/test roster required")
    for name, (_original, expected) in SOURCE.items():
        path = PREIMAGES / name
        if path.is_symlink() or q.digest(path) != expected: raise ValueError("old native source preimage differs")
        pins[str(path.relative_to(ROOT))] = expected
    for path in (Path(context.python).resolve(), TOOLCHAIN / "cargo", TOOLCHAIN / "rustc", TOOLCHAIN / "rustdoc"):
        pins[str(path)] = q.digest(path)
    before, witnesses = resources(context, entry=True), rust_witnesses()
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.legacy_target_owner_lane.v1", pins=pins,
        commands={n: context.command(n) for n in ORDER}, tests=TESTS, rust_witnesses=witnesses,
        start=time.time(), deadline=DEADLINE, first_main_read="2026-11-15T16:19:11Z", all_writers_done=True,
        resources=before, runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        python_financial_calls=0, optimizer_proposals=0, wheel_builds=0, rust_fixture_execution="EXPLICITLY_ADMITTED",
        limits=dict(command_seconds=1800, per_rust_command_seconds=900, source_seconds=600, source_rss_bytes=512 * 1024**2,
            compiler_rss_bytes=2 * 1024**3, scratch_bytes=2 * 1024**3, retained_bytes=32 * 1024**2)))
    return dict(status="SEALED_LEGACY_TARGET_NATIVE_OWNER_SOURCE_AND_RUST", pins=len(pins), named_witnesses=sum(map(len, witnesses.values())))


def rust_logs(context):
    logs = {}
    for name in ("rust-owners", "rust-regression"):
        folder = context.lane / "commands" / name
        receipt = json.loads((folder / "receipt.json").read_bytes())
        log = folder / "command.log"
        if (receipt["status"] != "PASS" or receipt["exit_code"] != 0 or not receipt["source_unchanged"]
                or receipt["command"] != context.command(name) or log.is_symlink()
                or q.digest(log) != receipt["log_sha256"]):
            raise ValueError("Rust verification requires unchanged successful receipted logs: " + name)
        logs[name] = log.read_text()
    return logs


def available(context, name):
    source_spent = sum(json.loads(p.read_bytes())["wall_seconds"]
        for p in (context.lane / "commands").glob("*/receipt.json") if not p.parent.name.startswith("rust-"))
    remaining = min(900, 1800 - spent(context) - 30, verify(context)["deadline"] - time.time() - 30)
    return remaining if name.startswith("rust-") else min(remaining, 180, 600 - source_spent - 30)


def worker(context, name):
    if name == "pure":
        base.DEADLINE = DEADLINE
        return base.worker(context, name)
    verify(context)
    owner = json.loads((ROOT / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (name != "verify-rust" or time.time() >= DEADLINE or not (context.lane / "commands" / name / "entry.json").is_file()
            or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("registered cold Rust verification required")
    from .packet_native.run import rust_results
    logs = rust_logs(context)
    text = logs["rust-owners"]
    matched = {}
    for file, names in verify(context)["rust_witnesses"].items():
        for fn in names:
            if len(re.findall(r"^test " + re.escape(fn) + r"(?: - should panic)? \.\.\. ok$", text, re.M)) != 1:
                raise ValueError("named owner Rust witness missing/duplicate: " + fn)
        matched[file] = len(names)
    reports = {name: rust_results(text) for name, text in logs.items()}
    if any(v["failed"] or not v["passed"] for v in reports.values()): raise ValueError("complete Rust successful summaries required")
    q.save(context.lane / "rust-verification.json", dict(status="PASS_NAMED_OWNER_AND_EXISTING_RUST_SUITES",
        named_witnesses=matched, rust=reports, python_financial_calls=0, native_python_qualified=False,
        remaining_legacy_routes_qualified=False, whole_phase_qualified=False))
    return 0


if __name__ == "__main__":
    context, name = Context(), sys.argv[1]
    if name == "seal": value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "worker": raise SystemExit(worker(context, sys.argv[2]))
    elif name == "cleanup":
        from .controller_native.cleanup import cleanup
        value = cleanup(context, verify_seal=verify, resource_state=resources, debit=spent)
    else:
        from .controller_native import run
        from .domains166_signal import run_guarded
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = ORDER, (), verify, resources, spent
        run.available_seconds = lambda c: available(c, name)
        value = run_guarded(lambda: run.run(name, context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
