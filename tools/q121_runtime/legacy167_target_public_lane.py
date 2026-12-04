"""Prospective exact-native target qualification; sealing requires finished writers."""
from datetime import datetime, timezone
from importlib.metadata import distribution
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time

from . import qualify as q
from .controller_native.context import Context as Base, LIBPYTHON, TOOLCHAIN
from .controller_controls_source import allocated

ROOT = Path(__file__).resolve().parents[2]
BASE = Path(".maturin/q121-16-7/attempt-001")
ADMISSION = "docs/upgrades/q121-16/LEGACY_TARGET_PUBLIC_ADMISSION.md"
RESOURCE_RECONCILIATION = "docs/upgrades/q121-16/COMPLETION_RETAINED_RECONCILIATION_2026_11_15.md"
WORKER = "tools.q121_runtime.legacy167_target_public_worker"
CASES = ("direct-score", "direct-compact", "direct-audit", "direct-default",
         "prepared-cold", "prepared-columns", "public-unit", "public-adaptation-error")
MAX_ACCOUNT_SLOTS = {case: 3 if case.startswith("prepared-") else 1 for case in CASES}
ORDER = ("pure", "architecture", "native-build", "stage", "surface",
         *("control-" + case for case in CASES), "reconcile")
TESTS = ("tests/q12116/test_legacy167_target_public_controls.py",
         "tests/q12116/test_legacy167_target_public_lane.py",
         "tests/q12116/test_legacy_native_work.py", "tests/q12116/test_legacy_native_bridge.py")
SOURCE_SCOPE = ("src", "rust", "tools", "tests", ADMISSION, RESOURCE_RECONCILIATION, "contracts/module_ownership.json",
                "pyproject.toml", "uv.lock", "rust-toolchain.toml", "AGENTS.md", "docs/BUILD_TEST_CLEANUP.md")
DEADLINE = datetime(2026, 11, 15, 20, 5, 46, tzinfo=timezone.utc).timestamp()
LIMITS = dict(command_seconds=1800, per_build_seconds=900, per_control_seconds=120,
              source_command_seconds=600, source_rss_bytes=512 * 1024**2,
              runtime_rss_bytes=2 * 1024**3, scratch_bytes=3 * 1024**3,
              retained_bytes=64 * 1024**2, global_retained_bytes=5 * 1024**3 // 4,
              financial_attempt_slots=12, execution_crossings=8)


class Context(Base):
    @property
    def lane(self): return self.root / BASE / "legacy-target-public-01"
    @property
    def order(self): return ORDER
    @property
    def tests(self): return TESTS

    def command(self, name):
        if name not in ORDER: raise ValueError("registered legacy target public command required")
        if name in {"native-build", "architecture"}: return super().command(name)
        return [self.python, "-B", "-m", "tools.q121_runtime.legacy167_target_public_lane", "worker", name]

    def environment(self, name, inherited=None):
        env = super().environment(name, inherited)
        env.update(RAYON_NUM_THREADS="1", OMP_THREAD_LIMIT="1", BLIS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="1")
        if name not in {"pure", "architecture", "native-build", "stage"}:
            env["PYTHONPATH"] = os.pathsep.join(map(str, (self.roots[2], self.root / "src", self.root)))
        return env

    def rss_limit(self, name):
        return LIMITS["source_rss_bytes" if name in {"pure", "architecture"} else "runtime_rss_bytes"]


def max_account_slots(name):
    case = name.removeprefix("control-")
    if case not in CASES: raise ValueError("registered target case required")
    return MAX_ACCOUNT_SLOTS[case]


def retained_allocation(roots, *, exclude=None):
    seen, total = set(), 0
    for root in roots:
        if root.is_symlink() or root.resolve() != root or root.exists() and not root.is_dir():
            raise ValueError("canonical non-symlink retained root required")
        for directory, folders, files in os.walk(root, followlinks=False):
            parent = Path(directory)
            folders[:] = [name for name in folders if name != "scratch" and parent / name != exclude]
            for path in (parent, *(parent / name for name in (*folders, *files))):
                if path == exclude or "scratch" in path.relative_to(root).parts: continue
                try:
                    info = path.stat(follow_symlinks=False)
                except FileNotFoundError:
                    continue
                identity = info.st_dev, info.st_ino
                if identity not in seen:
                    seen.add(identity)
                    total += info.st_blocks * 512
    return total


def global_retained(context, *, exclude_current=False):
    roots = tuple(context.root / ".maturin" / phase for phase in ("q121-16-6", "q121-16-7", "q121-16-8"))
    return retained_allocation(roots, exclude=context.lane if exclude_current else None)


def resources(context, *, entry=False):
    fs = os.statvfs(context.root)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    scratch, retained = allocated(context.lane / "scratch"), retained_allocation((context.lane,))
    if entry: global_bytes = global_retained(context)
    else:
        sealed = json.loads((context.lane / "seal.json").read_bytes())
        global_bytes = sealed["global_other_retained_bytes"] + retained
    forecast = max(0, LIMITS["scratch_bytes"] - scratch) + max(0, LIMITS["retained_bytes"] - retained)
    if (fs.f_bavail * fs.f_frsize < 5 * 1024**3 + forecast or fs.f_favail < 10000
            or ram < 512 * 1024**2 or scratch > LIMITS["scratch_bytes"] or retained > LIMITS["retained_bytes"]):
        raise ValueError("LEGACY_TARGET_PUBLIC_RESOURCE_GUARD")
    if global_bytes > LIMITS["global_retained_bytes"]:
        raise ValueError("LEGACY_TARGET_PUBLIC_GLOBAL_RETAINED_GUARD")
    return dict(free_bytes=fs.f_bavail * fs.f_frsize, free_inodes=fs.f_favail,
                ram_available_bytes=ram, scratch_bytes=scratch, retained_bytes=retained,
                remaining_forecast_bytes=forecast, global_retained_bytes=global_bytes,
                global_retained_fresh_scan=entry)


def file_pin(path):
    if path.is_symlink() or path.resolve(strict=True) != path or not path.is_file():
        raise ValueError("canonical regular qualification file required: " + str(path))
    return q.digest(path)


def source_inventory(context):
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z",
                                     "--", *SOURCE_SCOPE], cwd=context.root).decode().split("\0")
    return {name: file_pin(context.root / name) for name in sorted(set(names)) if name}


def python_dependencies():
    from .legacy167_native_bridge_lane import python_dependencies as previous_dependencies
    value = previous_dependencies()
    frontend = distribution("maturin")
    if not frontend.files: raise ValueError("maturin frontend file manifest required")
    for entry in frontend.files:
        if "__pycache__" in entry.parts or entry.suffix == ".pyc": continue
        path = frontend.locate_file(entry).resolve(strict=True)
        if path.is_file(): value["pins"][str(path)] = file_pin(path)
    value["versions"]["maturin"] = frontend.version
    value["maturin_requirements"] = list(frontend.requires or ())
    return value


def authenticated_rust(folder, name, command, count):
    from .packet_native.run import rust_results
    out = folder / "commands" / name
    row = json.loads((out / "receipt.json").read_bytes())
    if (row["status"] != "PASS" or row["exit_code"] != 0 or row["source_unchanged"] is not True
            or row["command"] != command or file_pin(out / "command.log") != row["log_sha256"]
            or file_pin(out / "rust-pins.json") != row["rust_pins_sha256"]):
        raise ValueError("authenticated successful Rust receipt/log required: " + name)
    text = (out / "command.log").read_text()
    result = rust_results(text)
    if result != row["result"] or result["passed"] != count or result["failed"] or result["ignored"]:
        raise ValueError("exact reusable Rust test population required")
    return json.loads((out / "rust-pins.json").read_bytes()), text


def check_source_subset(historical, current, *, owners=False):
    def relevant(name):
        return not owners or name.startswith("rust/crates/") or name in {"rust/Cargo.lock", "rust/Cargo.toml"}
    old, new = ({k: v for k, v in pins.items() if relevant(k)} for pins in (historical, current))
    if not new or old != new: raise ValueError("reusable Rust proof source/dependency identity changed")
    return new


def reuse_rust(context, current):
    root = context.root
    owner, original, transport = (root / BASE / name for name in
        ("legacy-target-owner-01", "legacy-target-transport-01", "legacy-target-transport-02"))
    docs = root / "docs/upgrades/q121-16"
    owner_index = json.loads((docs / "legacy_target_owner_result.json").read_bytes())
    ffi_index = json.loads((docs / "legacy_target_transport_result.json").read_bytes())
    identities = ((owner, owner_index["lane"], owner_index["seal_sha256"], owner_index["receipt_sha256"]),
        (original, ffi_index["original_lane"], ffi_index["original_seal_sha256"], ffi_index["original_receipt_sha256"]),
        (transport, ffi_index["successor_lane"], ffi_index["successor_seal_sha256"], ffi_index["successor_receipt_sha256"]))
    for folder, declared, sha, receipts in identities:
        if folder != root / declared or file_pin(folder / "seal.json") != sha:
            raise ValueError("reused lane/index identity differs")
        for name, expected in receipts.items():
            if file_pin(folder / name) != expected: raise ValueError("indexed Rust evidence changed: " + name)
        if json.loads((folder / "cleanup/receipt.json").read_bytes())["status"] != "PASS_HOST_VERIFIED_CLEANUP":
            raise ValueError("reused Rust lane host cleanup required")
    owner_seal = json.loads((owner / "seal.json").read_bytes())
    ffi_seal = json.loads((original / "seal.json").read_bytes())
    recovery_seal = json.loads((transport / "seal.json").read_bytes())
    cargo = [str(TOOLCHAIN / "cargo"), "test", "--offline", "--locked", "--manifest-path", "rust/Cargo.toml"]
    logs, owner_subset = {}, None
    for name, crates, count in (("rust-owners", ("domain", "execution"), 82),
            ("rust-regression", ("engine", "strategy-ir", "batch", "portfolio", "package"), 538)):
        argv = [*cargo, *[arg for crate in crates for arg in ("-p", "quantbt-" + crate)], "--lib", "--", "--test-threads=1"]
        old, logs[name] = authenticated_rust(owner, name, argv, count)
        owner_subset = check_source_subset(old, current, owners=True)
        if check_source_subset(owner_seal["pins"], current, owners=True) != owner_subset:
            raise ValueError("owner command/seal source mismatch")
    argv = [context.python, "-B", "-m", "tools.q121_runtime.legacy167_transport_recovery", "worker", "rust-ffi"]
    recovered, ffi_text = authenticated_rust(transport, "rust-ffi", argv, 74)
    compiled = json.loads((original / "commands/rust-ffi/rust-pins.json").read_bytes())
    ffi_subset = check_source_subset(compiled, current)
    if recovered != compiled or {k: ffi_seal["pins"].get(k) for k in compiled} != compiled:
        raise ValueError("FFI execution must reuse original compile-source pins")
    failed = json.loads((original / "commands/rust-ffi/receipt.json").read_bytes())
    original_log = original / "commands/rust-ffi/command.log"
    binary = json.loads((transport / "commands/rust-ffi/test-binary.json").read_bytes())
    if (failed["status"] != "FAIL_RETAINED" or failed["exit_code"] != 1 or not failed["source_unchanged"]
            or file_pin(original_log) != failed["log_sha256"]
            or file_pin(original / "commands/rust-ffi/rust-pins.json") != failed["rust_pins_sha256"]
            or re.search(r"^running \d+ tests$|^test result:", original_log.read_text(), re.M)
            or binary["path"] != str(original / "artifacts/native-unit-test")
            or binary["sha256"] != ffi_index["retained_test_binary_sha256"]
            or file_pin(Path(binary["path"])) != binary["sha256"]
            or binary["original_seal_sha256"] != ffi_index["original_seal_sha256"]
            or binary["command"] != [binary["path"], "--test-threads=1"]):
        raise ValueError("original compile failure/recovered binary custody differs")
    from .legacy167_transport_recovery import cargo_events, lock_packages
    events = cargo_events((original / "commands/rust-ffi/compile.jsonl").read_text(), lock_packages())
    artifacts = [row for row in events if row["reason"] == "compiler-artifact"
        and row.get("target", {}).get("name") == "_quantbt_native"
        and row.get("profile", {}).get("test") is True and row.get("executable")]
    if artifacts != [binary["original_cargo_artifact"]]:
        raise ValueError("recovered test executable must match the original Cargo artifact")
    for seal, text in ((owner_seal, logs["rust-owners"]), (ffi_seal, ffi_text)):
        for names in seal["rust_witnesses"].values():
            for name in names:
                if len(re.findall(r"^test " + re.escape(name) + r"(?: - should panic)? \.\.\. ok$", text, re.M)) != 1:
                    raise ValueError("reused named Rust witness missing/duplicate: " + name)
    for path in (TOOLCHAIN / "cargo", TOOLCHAIN / "rustc", TOOLCHAIN / "rustdoc", LIBPYTHON):
        if ffi_seal["pins"].get(str(path)) != file_pin(path):
            raise ValueError("reused FFI compiler/libpython identity changed")
        if path != LIBPYTHON and owner_seal["pins"].get(str(path)) != file_pin(path):
            raise ValueError("reused owner compiler identity changed")
    evidence = {}
    folders = (owner, original, transport, owner.with_name("legacy-target-owner-preimages-01"),
               original.with_name("legacy-target-transport-preimages-01"))
    for folder in folders:
        for path in folder.rglob("*"):
            if path.is_file() and not path.is_relative_to(folder / "scratch"):
                name, sha = str(path.relative_to(root)), file_pin(path)
                if name in recovery_seal["pins"] and recovery_seal["pins"][name] != sha:
                    raise ValueError("recovery-sealed historical evidence changed: " + name)
                evidence[name] = sha
    for stem in ("LEGACY_TARGET_OWNER_REPORT.md", "LEGACY_TARGET_TRANSPORT_REPORT.md",
                 "LEGACY_TARGET_OWNER_ADMISSION.md", "LEGACY_TARGET_TRANSPORT_ADMISSION.md",
                 "LEGACY_TARGET_TRANSPORT_SUCCESSOR.md", "legacy_target_owner_result.json", "legacy_target_transport_result.json"):
        path = docs / stem
        evidence[str(path.relative_to(root))] = file_pin(path)
    return dict(pins=evidence, owner_nodes=620, ffi_nodes=74, fresh=False, installed_proof=False,
        owner_source_scope=["rust/crates", "rust/Cargo.lock", "rust/Cargo.toml"],
        owner_whole_rust_unchanged=False, owner_source_pins=owner_subset,
        ffi_source_pins=ffi_subset, ffi_source_origin=str(original.relative_to(root)))


def verify(context):
    value = json.loads((context.lane / "seal.json").read_bytes())
    if (value["commands"] != {name: context.command(name) for name in ORDER}
            or value["tests"] != list(TESTS) or value["cases"] != list(CASES)
            or value["max_account_slots"] != MAX_ACCOUNT_SLOTS or value["limits"] != LIMITS
            or value["deadline"] != DEADLINE or not value["all_writers_done"]
            or value["historical_aggregate_limit_qualified"] is not False
            or not 0 <= value["global_other_retained_bytes"] <= LIMITS["global_retained_bytes"]):
        raise ValueError("legacy target public registration drift")
    if (value["runtime"]["interpreter"] != str(Path(context.python).resolve())
            or value["runtime"]["python_version"] != sys.version):
        raise ValueError("legacy target public interpreter drift")
    if source_inventory(context) != value["source_pins"]:
        raise ValueError("legacy target public source inventory drift")
    for name, expected in value["pins"].items():
        if file_pin(context.root / name) != expected: raise ValueError("legacy target public pin drift: " + name)
    return value


def seal(context, *, writers_done=False):
    if not writers_done or context.lane.exists() or time.time() + 60 >= DEADLINE:
        raise ValueError("finished writers and fresh unexpired target public lane required")
    if Path(sys.prefix) != context.root / ".venv":
        raise ValueError("seal with the active existing .venv interpreter/dependencies")
    source = source_inventory(context)
    if not all(name in source for name in (*TESTS, ADMISSION, RESOURCE_RECONCILIATION,
                                         "tools/q121_runtime/legacy167_target_public_worker.py")):
        raise ValueError("complete prospective target public source/test roster required")
    reused = reuse_rust(context, {k: v for k, v in source.items() if k.startswith("rust/")})
    dependencies = python_dependencies()
    pins = dict(source)
    pins.update(reused.pop("pins"))
    pins.update(dependencies["pins"])
    for path in (Path(context.python).resolve(), TOOLCHAIN / "cargo", TOOLCHAIN / "rustc", TOOLCHAIN / "rustdoc", LIBPYTHON,
                 context.root / ".venv/pyvenv.cfg"):
        pins[str(path)] = file_pin(path)
    before = resources(context, entry=True)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(context.root))], cwd=context.root, check=True)
    revision = hashlib.sha256(json.dumps({k: v for k, v in source.items() if k.startswith("src/")},
        sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    context.lane.mkdir(parents=True, exist_ok=False)
    other_retained = global_retained(context, exclude_current=True)
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.legacy_target_public.v1", pins=pins, source_pins=source,
        commands={name: context.command(name) for name in ORDER}, tests=TESTS, cases=CASES, max_account_slots=MAX_ACCOUNT_SLOTS,
        start=time.time(), deadline=DEADLINE, first_main_read="2026-11-15T18:05:46Z", all_writers_done=True,
        runtime=dict(interpreter=str(Path(context.python).resolve()), python_version=sys.version), resources=before,
        python_dependencies=dependencies["versions"], maturin_requirements=dependencies["maturin_requirements"],
        global_other_retained_bytes=other_retained, historical_aggregate_limit_qualified=False,
        retained_resource_exception=dict(reconciliation=RESOURCE_RECONCILIATION,
            original_incremental_allowance_bytes=256 * 1024**2, retrospective_pass=False),
        python_producer_revision=revision, reused_rust=reused, limits=LIMITS,
        cleanup_inventory=[str(path.relative_to(context.root)) for path in context.roots],
        financial_attempt_slots=12, execution_crossings=8, wheel_builds_authorized=1,
        optimizer_proposals=0, installed_core_proof=False, whole_phase_qualified=False))
    return dict(status="SEALED_LEGACY_TARGET_EXACT_WHEEL_AND_EIGHT_CONTROLS", pins=len(pins), resources=before)


def authorize_worker(context, name):
    if name not in ORDER or name in {"architecture", "native-build"}: raise ValueError("registered target worker required")
    sealed = verify(context)
    out = context.lane / "commands" / name
    entry = json.loads((out / "entry.json").read_bytes())
    owner = json.loads((context.root / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (time.time() >= sealed["deadline"] or (out / "receipt.json").exists()
            or entry["command"] != context.command(name)
            or (name != "pure" and entry["source_seal_sha256"] != q.digest(context.lane / "seal.json"))
            or (name == "pure" and entry["python_financial_calls_authorized"] != 0)
            or (name != "pure" and (entry["financial_attempt_slots_debited"] !=
                (max_account_slots(name) if name.startswith("control-") else 0)
                or entry["execution_crossings_debited"] != int(name.startswith("control-"))
                or entry["python_financial_calls_authorized"] != int(name.startswith("control-"))))
            or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("live registered target public entry/owner required")
    return sealed


def pure(context):
    from .lineage167_source import worker as source_guard
    return source_guard(context, "pure")


def worker(context, name):
    authorize_worker(context, name)
    def no_network(event, args):
        if event in {"socket.connect", "socket.getaddrinfo"}: raise RuntimeError("target qualification network denied")
    sys.addaudithook(no_network)
    from .legacy167_target_public_worker import main
    return main(context, name)


if __name__ == "__main__":
    context, name = Context(), sys.argv[1]
    if name == "worker": raise SystemExit(worker(context, sys.argv[2]))
    if name == "seal": value = seal(context, writers_done=sys.argv[2:] == ["--writers-done"])
    elif name == "cleanup":
        from .controller_native.cleanup import cleanup
        from .legacy167_target_public_run import spent
        value = cleanup(context, verify_seal=verify,
                        resource_state=lambda c: resources(c, entry=True), debit=spent)
    else:
        from .legacy167_target_public_run import run
        from .domains166_signal import run_guarded
        value = run_guarded(lambda: run(context, name))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
