"""Strict Cargo verbose recovery and once-only retained Rust unit execution."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import tomllib

from . import legacy167_transport_lane as base

ROOT, q, verify = base.ROOT, base.q, base.verify
ORIGINAL = base.Context()
BINARY = ORIGINAL.lane / "artifacts/native-unit-test"
BINARY_SHA256 = "656bac3f80ca50ab3c4c8ebc99f001e49e62255f08af9424a8ee70b95fb5085c"
ADMISSION = "docs/upgrades/q121-16/LEGACY_TARGET_TRANSPORT_SUCCESSOR.md"
TESTS = ("tests/q12116/test_legacy167_transport_recovery.py",)
REASONS = {"compiler-artifact", "compiler-message", "build-script-executed", "build-finished"}


class Context(base.Context):
    @property
    def lane(self): return ROOT / ".maturin/q121-16-7/attempt-001/legacy-target-transport-02"
    @property
    def tests(self): return TESTS
    def command(self, name):
        if name not in self.order: raise ValueError("registered transport recovery command required")
        if name == "architecture": return [self.python, "-B", "tools/check_module_architecture.py"]
        return [self.python, "-B", "-m", "tools.q121_runtime.legacy167_transport_recovery", "worker", name]


def lock_packages():
    return {(p["name"], p["version"]) for p in tomllib.loads((ROOT / "rust/Cargo.lock").read_text())["package"]}


def cargo_events(transcript, packages):
    events, finished = [], False
    for line in transcript.splitlines():
        if not line.strip(): continue
        if finished: raise ValueError("Cargo output after final build status")
        if line.startswith("{"):
            row = json.loads(line)
            if type(row) is not dict or row.get("reason") not in REASONS:
                raise ValueError("unknown Cargo JSON event")
            if row["reason"] == "build-finished":
                if row.get("success") is not True: raise ValueError("Cargo compilation did not succeed")
                finished = True
            events.append(row)
        else:
            match = re.fullmatch(r"\[([^\s\]]+) ([^\s\]]+)\] .*", line)
            if not match or match.groups() not in packages:
                raise ValueError("unrecognized Cargo verbose stdout")
    if not finished: raise ValueError("missing successful final Cargo status")
    return events


def retained_binary():
    seal = verify(ORIGINAL)
    folder = ORIGINAL.lane / "commands/rust-ffi"
    receipt = json.loads((folder / "receipt.json").read_bytes())
    log = folder / "command.log"
    if (receipt["status"] != "FAIL_RETAINED" or receipt["exit_code"] != 1 or not receipt["source_unchanged"]
            or q.digest(log) != receipt["log_sha256"] or (folder / "test-binary.json").exists()
            or re.search(r"^running \d+ tests$|^test result:", log.read_text(), re.M)):
        raise ValueError("original parser failure must precede all Rust unit execution")
    events = cargo_events((folder / "compile.jsonl").read_text(), lock_packages())
    artifacts = [r for r in events if r["reason"] == "compiler-artifact"
        and r.get("target", {}).get("name") == "_quantbt_native"
        and r.get("profile", {}).get("test") is True and r.get("executable")]
    if len(artifacts) != 1: raise ValueError("one original Cargo test artifact required")
    artifact = artifacts[0]
    original = Path(artifact["executable"])
    cleanup = json.loads((ORIGINAL.lane / "cleanup/receipt.json").read_bytes())
    protected = json.loads((ORIGINAL.lane / "cleanup/protected.json").read_bytes())
    if (not original.is_absolute() or not original.is_relative_to(ORIGINAL.roots[1])
            or Path(artifact["target"]["src_path"]) != ROOT / "rust/native_event/src/lib.rs"
            or BINARY.is_symlink() or BINARY.resolve() != BINARY or not os.access(BINARY, os.X_OK)
            or q.digest(BINARY) != BINARY_SHA256 or BINARY.stat().st_size != 9_123_768
            or protected.get(str(BINARY.relative_to(ROOT))) != BINARY_SHA256
            or cleanup["status"] != "PASS_HOST_VERIFIED_CLEANUP"):
        raise ValueError("retained test binary custody/origin differs")
    return dict(sha256=BINARY_SHA256, path=str(BINARY), original_cargo_artifact=artifact,
        original_seal_sha256=q.digest(ORIGINAL.lane / "seal.json"), source_pins=len(seal["pins"]))


def resources(context, *, entry=False):
    state = base.resources(context, entry=entry)
    state["retained_bytes"] += q.retained_bytes(ORIGINAL.lane)
    state["scratch_bytes"] += base.allocated(ORIGINAL.lane / "scratch")
    if state["retained_bytes"] > 32 * 1024**2: raise ValueError("combined transport evidence cap")
    if state["scratch_bytes"] > 2 * 1024**3: raise ValueError("combined transport scratch cap")
    return state


def spent(context, *, permit_failure=False):
    return base.spent(ORIGINAL, permit_failure=True) + base.spent(context, permit_failure=permit_failure)


def available(context, name):
    source = sum(json.loads(p.read_bytes())["wall_seconds"] for c in (ORIGINAL, context)
        for p in (c.lane / "commands").glob("*/receipt.json") if not p.parent.name.startswith("rust-"))
    remaining = min(900, 1800 - spent(context) - 30, verify(context)["deadline"] - time.time() - 30)
    return remaining if name.startswith("rust-") else min(remaining, 180, 600 - source - 30)


def seal(context, *, writers_done=False):
    if not writers_done or context.lane.exists() or time.time() + 60 >= base.DEADLINE:
        raise ValueError("fresh unexpired source-reviewed recovery required")
    original = verify(ORIGINAL)
    for name in ("pure", "architecture"):
        receipt = json.loads((ORIGINAL.lane / "commands" / name / "receipt.json").read_bytes())
        if receipt["status"] != "PASS" or not receipt["source_unchanged"]: raise ValueError("original source gates required")
    nodes = json.loads((ORIGINAL.lane / "commands/pure/test-results.json").read_bytes())
    if len(nodes["collected"]) != 32 or nodes["nonpass"] or nodes["exit_code"]: raise ValueError("exact 32 reusable source nodes required")
    binary, before = retained_binary(), resources(context, entry=True)
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools", *TESTS, *base.TEST_IMPORTS, ADMISSION, "contracts/module_ownership.json", "pyproject.toml", "uv.lock"], cwd=ROOT).decode().split("\0")
    pins = dict(original["pins"])
    pins.update({n: q.digest(ROOT / n) for n in names if n and (ROOT / n).is_file()})
    for path in ORIGINAL.lane.rglob("*"):
        if path.is_file() and not path.is_relative_to(ORIGINAL.lane / "scratch"):
            pins[str(path.relative_to(ROOT))] = q.digest(path)
    subprocess.run(["git", "check-ignore", "-q", str(context.lane.relative_to(ROOT))], cwd=ROOT, check=True)
    context.lane.mkdir()
    q.save(context.lane / "seal.json", dict(schema="quantbt.q121167.legacy_transport_cargo_recovery.v1", pins=pins,
        commands={n: context.command(n) for n in context.order}, tests=TESTS, rust_witnesses=original["rust_witnesses"],
        start=time.time(), deadline=base.DEADLINE, runtime=original["runtime"], resources=before,
        first_main_read=original["first_main_read"], all_writers_done=True, retained_binary=binary,
        reused_pure_nodes=nodes["collected"], prior_command_seconds=base.spent(ORIGINAL, permit_failure=True),
        cleanup_inventory=[str(p.relative_to(ROOT)) for p in context.roots],
        limits=original["limits"], wheel_builds=0, python_financial_calls=0, rust_recompilations=0))
    return dict(status="SEALED_STRICT_CARGO_RECOVERY_RETAINED_TEST_BINARY", pins=len(pins), reused_pure_nodes=32)


def worker(context, name):
    if name != "rust-ffi": return base.worker(context, name)
    seal = verify(context)
    owner = json.loads((ROOT / ".maturin/q121-runtime-owner.lock").read_bytes())
    if (time.time() >= base.DEADLINE or not (context.lane / "commands/rust-ffi/entry.json").is_file()
            or owner != dict(pid=os.getppid(), phase="Q121-controller-native", command=context.command(name))):
        raise ValueError("registered retained unit execution required")
    binary = retained_binary()
    if binary != seal["retained_binary"]: raise ValueError("retained executable identity changed")
    command = [str(BINARY), "--test-threads=1"]
    q.save(context.lane / "commands/rust-ffi/test-binary.json", dict(**binary, command=command))
    result = subprocess.run(command, cwd=ROOT, check=False)
    if q.digest(BINARY) != BINARY_SHA256: raise ValueError("test executable changed during unit execution")
    return result.returncode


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
        run.ORDER, run.WITNESSES, run.verify, run.resources, run.spent = context.order, (), verify, resources, spent
        run.available_seconds = lambda c: available(c, name)
        value = run_guarded(lambda: run.run(name, context))
    print(json.dumps(value, sort_keys=True), flush=True)
    raise SystemExit(value["status"].startswith("FAIL"))
