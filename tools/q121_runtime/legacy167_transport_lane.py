"""Scoped target work transport qualification; no wheel or Python finance."""
from datetime import datetime, timezone
from importlib.metadata import distribution
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from . import qualify as q
from . import carry167_coordinator_lane as base
from .legacy167_target_lane import Context as OwnerContext, available
from .controller_controls_source import allocated
from .controller_ingress_native import spent
from .final166_visual_lane import verify
from .packet_native.context import TOOLCHAIN, LIBPYTHON

ROOT = base.ROOT
PREIMAGES = ROOT / ".maturin/q121-16-7/attempt-001/legacy-target-transport-preimages-01"
ORDER = ("pure", "architecture", "rust-ffi", "verify-rust")
TESTS = ("tests/q12116/test_legacy167_transport_lane.py",)
TEST_IMPORTS = ("tests/q12116/__init__.py",)
ADMISSION = "docs/upgrades/q121-16/LEGACY_TARGET_TRANSPORT_ADMISSION.md"
DEADLINE = datetime(2026, 11, 15, 18, 42, 21, tzinfo=timezone.utc).timestamp()
SOURCE = {"native-lib.rs": ("rust/native_event/src/lib.rs", "c7c3b4e1bc5d17b91ff17f6ae0d6ade23afff5ed05fae0292614bdc4373463ff"),
    "prepared_evaluation.rs": ("rust/native_event/src/prepared_evaluation.rs", "32edd940ca1435cdcca50264c781851fdd8f7b9e1130b2dfe3befcd7e9e01bbe")}
WITNESS_FILES = {"rust/native_event/src/execution_work_capture_tests.rs": "execution_work_capture::tests::",
    "rust/native_event/src/prepared_work_tests.rs": "prepared_evaluation::work_tests::"}


class Context(OwnerContext):
    @property
    def lane(self): return ROOT / ".maturin/q121-16-7/attempt-001/legacy-target-transport-01"
    @property
    def tests(self): return TESTS
    @property
    def order(self): return ORDER
    def command(self, name):
        if name not in ORDER: raise ValueError("registered target transport command required")
        if name == "architecture": return [self.python, "-B", "tools/check_module_architecture.py"]
        return [self.python, "-B", "-m", "tools.q121_runtime.legacy167_transport_lane", "worker", name]
    def environment(self, name, inherited=None):
        env = super().environment(name, inherited)
        env.update(RUSTFLAGS="", CARGO_ENCODED_RUSTFLAGS="",
            PYTHONPYCACHEPREFIX=str(self.roots[2] / "pycache"))
        return env
    def compile_command(self):
        return [str(TOOLCHAIN / "cargo"), "rustc", "--offline", "--locked", "--manifest-path", "rust/Cargo.toml",
            "-p", "quantbt-native", "--tests", "--profile", "test", "--message-format=json", "-vv",
            "--", "-C", "link-arg=" + str(LIBPYTHON)]


def python_dependencies():
    pins, versions, pending = {}, {}, ["numpy", "pytest"]
    while pending:
        name = canonicalize_name(pending.pop())
        if name in versions: continue
        dist = distribution(name)
        if not dist.files: raise ValueError("installed qualification dependency has no file manifest: " + name)
        versions[name] = dist.version
        for entry in dist.files:
            if "__pycache__" in entry.parts or entry.suffix == ".pyc": continue
            path = dist.locate_file(entry).resolve(strict=True)
            if path.is_file(): pins[str(path)] = q.digest(path)
        for value in dist.requires or ():
            requirement = Requirement(value)
            if requirement.marker is not None and not requirement.marker.evaluate({"extra": ""}): continue
            dependency = distribution(requirement.name)
            if requirement.url or dependency.version not in requirement.specifier:
                raise ValueError("installed qualification dependency does not meet declared requirement")
            pending.append(requirement.name)
    return dict(pins=pins, versions=versions)


def resources(context, *, entry=False):
    fs = os.statvfs(ROOT)
    ram = next(int(r.split()[1]) * 1024 for r in Path("/proc/meminfo").read_text().splitlines() if r.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane / "scratch"), q.retained_bytes(context.lane) + allocated(PREIMAGES)
    forecast = max(0, 2 * 1024**3 - scratch) + max(0, 32 * 1024**2 - retained)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000 or ram < 512 * 1024**2
            or scratch > 2 * 1024**3 or retained > 32 * 1024**2):
        raise ValueError("LEGACY_TARGET_TRANSPORT_RESOURCE_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
        ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained)


def rust_witnesses():
    rows = {}
    for name, prefix in WITNESS_FILES.items():
        source = (ROOT / name).read_text()
        functions = re.findall(r"#\[test\]\s*(?:#\[[^\n]+\]\s*)*fn\s+(\w+)\s*\(", source)
        if not functions or len(functions) != len(set(functions)) or "#[ignore" in source:
            raise ValueError("nonempty exact nonignored Rust transport witnesses required: " + name)
        rows[name] = [prefix + fn for fn in functions]
    return rows


def seal(context, *, writers_done=False):
    if not writers_done or context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("finished writers and fresh unexpired transport lane required")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools", *TESTS, *TEST_IMPORTS, ADMISSION, "contracts/module_ownership.json", "pyproject.toml", "uv.lock"], cwd=ROOT).decode().split("\0")
    pins = {n: q.digest(ROOT / n) for n in names if n and (ROOT / n).is_file()}
    if not all(n in pins for n in (*TESTS, *TEST_IMPORTS, *WITNESS_FILES)):
        raise ValueError("complete transport source/test roster required")
    for name, (_original, expected) in SOURCE.items():
        path = PREIMAGES / name
        if path.is_symlink() or q.digest(path) != expected: raise ValueError("old transport source preimage differs")
        pins[str(path.relative_to(ROOT))] = expected
    for path in (Path(context.python).resolve(), TOOLCHAIN / "cargo", TOOLCHAIN / "rustc", TOOLCHAIN / "rustdoc", LIBPYTHON):
        pins[str(path)] = q.digest(path)
    dependencies = python_dependencies()
    pins.update(dependencies["pins"])
    before, witnesses = resources(context, entry=True), rust_witnesses()
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.legacy_target_transport_lane.v1", pins=pins,
        commands={n: context.command(n) for n in ORDER}, tests=TESTS, rust_witnesses=witnesses,
        rust_test_compile_command=context.compile_command(), rust_test_args=["--test-threads=1"],
        python_dependencies=dependencies["versions"],
        start=time.time(), deadline=DEADLINE, first_main_read="2026-11-15T16:42:21Z", all_writers_done=True,
        resources=before, runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        python_financial_calls=0, optimizer_proposals=0, wheel_builds=0, rust_fixture_execution="EXPLICITLY_ADMITTED",
        limits=dict(command_seconds=1800, per_rust_command_seconds=900, source_seconds=600, source_rss_bytes=512 * 1024**2,
            compiler_rss_bytes=2 * 1024**3, scratch_bytes=2 * 1024**3, retained_bytes=32 * 1024**2)))
    return dict(status="SEALED_LEGACY_TARGET_TRANSPORT_SOURCE_AND_OFFLINE_FFI", pins=len(pins), named_witnesses=sum(map(len, witnesses.values())))


def authenticated_ffi_log(context):
    folder = context.lane / "commands/rust-ffi"
    receipt = json.loads((folder / "receipt.json").read_bytes())
    log = folder / "command.log"
    if (receipt["status"] != "PASS" or receipt["exit_code"] != 0 or not receipt["source_unchanged"]
            or receipt["command"] != context.command("rust-ffi") or log.is_symlink()
            or q.digest(log) != receipt["log_sha256"]):
        raise ValueError("transport requires unchanged successful receipted FFI log")
    return log.read_text()


def test_artifact(context, transcript):
    artifacts = []
    for line in transcript.splitlines():
        row = json.loads(line)
        if (row.get("reason") == "compiler-artifact" and row.get("target", {}).get("name") == "_quantbt_native"
                and row.get("profile", {}).get("test") is True and row.get("executable")):
            artifacts.append(row)
    if len(artifacts) != 1: raise ValueError("one Cargo-authenticated native test executable required")
    artifact = artifacts[0]
    binary = Path(artifact["executable"])
    if (not binary.is_absolute() or binary.is_symlink() or binary.resolve() != binary
            or not binary.is_file() or not os.access(binary, os.X_OK) or not binary.is_relative_to(context.roots[1])
            or Path(artifact["target"]["src_path"]) != ROOT / "rust/native_event/src/lib.rs"):
        raise ValueError("native test executable origin differs")
    return artifact, binary


def ffi_tests(context, seal):
    if seal["rust_test_compile_command"] != context.compile_command(): raise ValueError("FFI test command drift")
    folder = context.lane / "commands/rust-ffi"
    output = folder / "compile.jsonl"
    with output.open("xb") as stream:
        result = subprocess.run(context.compile_command(), cwd=ROOT, stdout=stream, check=False)
    transcript = output.read_text()
    print(transcript, flush=True)
    if result.returncode: return result.returncode
    artifact, binary = test_artifact(context, transcript)
    digest = q.digest(binary)
    command = [str(binary), *seal["rust_test_args"]]
    q.save(folder / "test-binary.json", dict(path=str(binary), sha256=digest, cargo_artifact=artifact, command=command))
    result = subprocess.run(command, cwd=ROOT, check=False)
    if q.digest(binary) != digest: raise ValueError("native test executable changed during unit tests")
    return result.returncode


def worker(context, name):
    if name == "pure":
        base.DEADLINE = DEADLINE
        return base.worker(context, name)
    seal = verify(context)
    owner = json.loads((ROOT / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (name not in {"rust-ffi", "verify-rust"} or time.time() >= DEADLINE or not (context.lane / "commands" / name / "entry.json").is_file()
            or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("registered cold transport verification required")
    if name == "rust-ffi": return ffi_tests(context, seal)
    from .packet_native.run import rust_results
    source = authenticated_ffi_log(context)
    matched = {}
    for file, names in seal["rust_witnesses"].items():
        for fn in names:
            if len(re.findall(r"^test " + re.escape(fn) + r"(?: - should panic)? \.\.\. ok$", source, re.M)) != 1:
                raise ValueError("named transport Rust witness missing/duplicate: " + fn)
        matched[file] = len(names)
    report = rust_results(source)
    if report["failed"] or report["ignored"] or not report["passed"]: raise ValueError("complete successful FFI summaries required")
    q.save(context.lane / "rust-verification.json", dict(status="PASS_NAMED_TRANSPORT_AND_EXISTING_FFI_UNIT_SUITE",
        named_witnesses=matched, rust=report, python_financial_calls=0, exact_wheel_qualified=False,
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
