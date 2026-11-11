"""Bounded synthetic qualification and metadata-only registration, no finance."""
import argparse
import ast
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

from .campaign164_store import json_bytes, write_file
from .l2day165.control import digest, verify
from .owner import runtime_owner
from .qualify import owned_rss, scratch_bytes

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs/upgrades/q121-16-5"
PHASE = ROOT / ".maturin/q121-16-5/attempt-001"
LANE = PHASE / "preparation-successor-05"
SCRATCH = PHASE / "scratch/preparation-successor-05"
PRIOR_SECONDS = 423.92991371196695 + 15.830591810052283 + 15.63883510697633 + 24.735137301962823


def inventory():
    paths = [*(ROOT / "tools/q121_runtime/limited165").glob("*.py"),
             *(ROOT / "tools/q121_runtime").glob("preparation165*.py"),
             *(ROOT / "tests/liquidity_q121165").glob("test_limited*.py"),
             *(ROOT / "tests/liquidity_q121165").glob("test_preparation*.py")]
    return sorted(str(p.relative_to(ROOT)) for p in paths)


def resources():
    info = os.statvfs(ROOT)
    ram = next(int(line.split()[1]) * 1024 for line in Path("/proc/meminfo").read_text().splitlines()
               if line.startswith("MemAvailable:"))
    temporary = sum(scratch_bytes(PHASE / "scratch" / ("preparation-successor-" + n)) for n in ("03", "04", "05"))
    retained = sum(scratch_bytes(PHASE / name) for name in (
        "limited-adapter-01", "limited-adapter-02", "preparation-successor-03", "preparation-successor-04", "preparation-successor-05"))
    raw = scratch_bytes(PHASE / "one-day-source-01/archives")
    nonraw = scratch_bytes(PHASE) - raw - temporary
    if (info.f_bavail * info.f_frsize < 5 * 1024**3 + 512 * 1024**2 or info.f_favail < 10_000
            or ram < 512 * 1024**2 or temporary > 64 * 1024**2 or retained > 16 * 1024**2
            or nonraw > 96 * 1024**2 or raw + temporary > 512 * 1024**2):
        raise RuntimeError("PREPARATION_SUCCESSOR_RESOURCE_GUARD")
    return dict(free_bytes=info.f_bavail * info.f_frsize, free_inodes=info.f_favail,
                ram_available_bytes=ram, scratch_bytes=temporary, combined_retained_bytes=retained,
                phase_nonraw_bytes=nonraw, raw_bytes=raw)


def market_payload(name):
    return name.startswith(".maturin/q121-16-5/attempt-001/one-day-source-01/") and (
        name.endswith(".payload") or name.endswith(".jsonl.gz"))


def payload_stat(path):
    value = path.stat()
    return [value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns]


def verify_entry(entry, *, worker=False):
    if inventory() != entry["executable_inventory"]:
        raise ValueError("EXECUTABLE_INVENTORY_CHANGED")
    if worker:
        verify({k: v for k, v in entry["pins"].items() if not market_payload(k)})
        for name, expected in entry["market_payload_stat_identities"].items():
            if payload_stat(ROOT / name) != expected: raise ValueError("PAYLOAD_STAT_IDENTITY_CHANGED")
    else:
        verify(entry["pins"])


def seal():
    if (LANE / "entry.json").exists() or SCRATCH.exists():
        raise ValueError("EXCLUSIVE_SUCCESSOR_REQUIRED")
    prior_lane = PHASE / "preparation-successor-04"
    prior_path = prior_lane / "entry.json"
    pins = dict(json.loads(prior_path.read_bytes())["pins"])
    changed = {}
    for key, original in list(pins.items()):
        if digest(ROOT / key) == original: continue
        copy = prior_lane / "historical" / key
        if not copy.is_file() or digest(copy) != original:
            raise ValueError("ORIGINAL_SOURCE_CUSTODY:" + key)
        pins.pop(key)
        pins[str(copy.relative_to(ROOT))] = original
        changed[key] = dict(old=original, current=digest(ROOT / key))
    for path in prior_lane.rglob("*"):
        if path.is_file(): pins[str(path.relative_to(ROOT))] = digest(path)
    verify(pins); resources()
    SCRATCH.mkdir(parents=True)
    LANE.mkdir(exist_ok=True)
    shutil.copyfile(DOC / "README.md", LANE / "historical-README.md")
    paths = [ROOT / name for name in inventory()] + [prior_path, DOC / "PREPARATION_SUCCESSOR_ADMISSION.md",
        DOC / "limited_adapter_result.json", LANE / "historical-README.md"]
    roster = {}
    for path in paths:
        pins[str(path.relative_to(ROOT))] = digest(path)
        if path.name.startswith(("test_limited", "test_preparation")):
            for node in ast.parse(path.read_text()).body:
                if isinstance(node, ast.ClassDef):
                    for method in node.body:
                        if isinstance(method, ast.FunctionDef) and method.name.startswith("test_"):
                            roster[f"{path.name}::{node.name}::{method.name}"] = 1
                if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                    count = 1
                    for decorator in node.decorator_list:
                        if (isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute)
                                and decorator.func.attr == "parametrize"):
                            count *= len(decorator.args[1].elts)
                    roster[f"{path.name}::{node.name}"] = count
    value = dict(schema="quantbt.q121165.preparation_successor_entry.v1", pins=pins,
        changed_source_bindings=changed, executable_inventory=inventory(), test_roster=roster,
        scratch_inventory=[str((PHASE / "scratch" / ("preparation-successor-" + n)).relative_to(ROOT))
                           for n in ("03", "04", "05")], resources=resources(),
        predecessor_charged_seconds=PRIOR_SECONDS, total_seconds=600, commands={"tests": 90, "profile": 30},
        predecessor_failure=dict(receipt=str((prior_lane / "profile/receipt.json").relative_to(ROOT)),
            status="FAIL_RETAINED", cause="SYNTHETIC_PROFILE_STALE_256_ROW_FIXTURE", no_real_decodes=True),
        new_real_normalized_reads_authorized=False, native_execution_authorized=False,
        historical_decompression_upper_debit=1_798_934_685,
        market_payload_stat_identities={k: payload_stat(ROOT / k) for k in pins if market_payload(k)},
        payload_custody_hashing_by_controller=True, worker_payload_open_permission="DENIED_FOR_SYNTHETIC_COMMANDS")
    write_file(LANE, "entry.json", json_bytes(value))
    return dict(status="SEALED_SYNTHETIC_ONLY", tests=sum(roster.values()), named_tests=len(roster), pins=len(pins))


def run(name):
    entry = json.loads((LANE / "entry.json").read_bytes())
    old = [json.loads(p.read_bytes()) for p in LANE.glob("*/receipt.json")]
    if any(row["status"] != "PASS" for row in old) or (LANE / name).exists():
        raise ValueError("SPENT_OR_FAILED_COMMAND_NO_RETRY")
    if name == "normalize":
        from .preparation165_registration import require_launch
        require_launch(entry)
    elif name not in entry["commands"]:
        raise ValueError("UNREGISTERED_COMMAND")
    if name in {"profile", "normalize"} and not any(r["name"] == "tests" for r in old):
        raise ValueError("PURE_GATES_FIRST")
    verify_entry(entry); resources()
    timeout = min(120 if name == "normalize" else entry["commands"][name],
                  600 - PRIOR_SECONDS - sum(r["elapsed_seconds"] for r in old))
    if timeout <= 0: raise ValueError("CUMULATIVE_BUDGET_EXHAUSTED")
    if name == "normalize" and not SCRATCH.exists():
        if SCRATCH.is_symlink() or SCRATCH.resolve() != SCRATCH: raise ValueError("CANONICAL_SCRATCH_REQUIRED")
        SCRATCH.mkdir(parents=True, exist_ok=False)
    output = LANE / name; output.mkdir()
    cmd = [sys.executable, "-B", "-m", "tools.q121_runtime.preparation165_worker", name]
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src") + os.pathsep + str(ROOT), PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1", TMPDIR=str(SCRATCH), PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
    write_file(output, "intent.json", json_bytes(dict(command=cmd, timeout_seconds=timeout,
        entry_sha256=digest(LANE / "entry.json"), normalized_reads_proposed=2 if name == "normalize" else 0,
        native_calls=0)))
    start, peak, failure = time.monotonic(), 0, None
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-16.5-preparation-successor",
                       command=cmd, inherit_to_child=True) as owner:
        with (output / "command.log").open("xb") as log:
            child = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                start_new_session=True, pass_fds=(owner["lock_fd"],))
            try:
                while child.poll() is None:
                    resources(); peak = max(peak, owned_rss(os.getpid()))
                    if peak > 2 * 1024**3 or time.monotonic() - start > timeout:
                        raise RuntimeError("SUCCESSOR_TIME_OR_RSS_GUARD")
                    time.sleep(.1)
            except BaseException as error:
                failure = repr(error)
            finally:
                if child.poll() is None: os.killpg(child.pid, signal.SIGKILL)
                code = child.wait()
        try:
            verify_entry(entry); resources()
        except BaseException as error: failure = repr(error)
        row = dict(name=name, status="PASS" if not code and failure is None else "FAIL_RETAINED",
            returncode=code, failure=failure, elapsed_seconds=time.monotonic()-start,
            peak_sampled_owned_rss_bytes=peak, log_sha256=digest(output / "command.log"),
            native_calls=0, real_normalized_reads=0 if name != "normalize" else None)
        write_file(output, "receipt.json", json_bytes(row))
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "tests", "profile", "normalize", "register"))
    args = parser.parse_args()
    if args.action == "register":
        from .preparation165_registration import register
        result = register()
    else:
        result = seal() if args.action == "seal" else run(args.action)
    print(json.dumps(result, sort_keys=True))
    return int(result.get("status") == "FAIL_RETAINED")


if __name__ == "__main__": raise SystemExit(main())
