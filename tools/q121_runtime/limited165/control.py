"""Sealed serial cold commands and exact cleanup inventory; no native mode."""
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

from ..campaign164_store import json_bytes, write_file
from ..l2day165.control import digest, verify
from ..owner import runtime_owner
from ..qualify import owned_rss, scratch_bytes

ROOT = Path(__file__).resolve().parents[3]
DOC = ROOT / "docs/upgrades/q121-16-5"
ROUND = os.environ.get("Q121165_COLD_ROUND", "01")
if ROUND not in {"01", "02"}:
    raise ValueError("UNREGISTERED_COLD_ROUND")
LANE = ROOT / (".maturin/q121-16-5/attempt-001/limited-adapter-" + ROUND)
SCRATCH = ROOT / (".maturin/q121-16-5/attempt-001/scratch/limited-adapter-" + ROUND)


def inventory():
    return sorted(str(path.relative_to(ROOT)) for path in [
        *(ROOT / "tools/q121_runtime/limited165").glob("*.py"),
        *(ROOT / "tests/liquidity_q121165").glob("test_limited*.py")])


def resources():
    info = os.statvfs(ROOT)
    ram = next(int(line.split()[1]) * 1024 for line in Path("/proc/meminfo").read_text().splitlines()
               if line.startswith("MemAvailable:"))
    phase = ROOT / ".maturin/q121-16-5/attempt-001"
    raw = phase / "one-day-source-01/archives"
    total = scratch_bytes(phase)
    raw_bytes = scratch_bytes(raw)
    temporary = sum(scratch_bytes(phase / "scratch" / ("limited-adapter-" + number)) for number in ("01", "02"))
    retained = sum(scratch_bytes(phase / ("limited-adapter-" + number)) for number in ("01", "02"))
    if (info.f_bavail * info.f_frsize < 5 * 1024**3 + 512 * 1024**2
            or info.f_favail < 10_000 or ram < 512 * 1024**2
            or total - raw_bytes - temporary > 96 * 1024**2
            or raw_bytes + temporary > 512 * 1024**2 or retained > 16 * 1024**2
            or temporary > 64 * 1024**2):
        raise RuntimeError("LIMITED_COLD_RESOURCE_GUARD")
    return dict(free_bytes=info.f_bavail * info.f_frsize, free_inodes=info.f_favail,
                available_ram_bytes=ram, phase_nonraw_allocated_bytes=total - raw_bytes - temporary,
                retained_bytes=retained, scratch_bytes=temporary, raw_bytes=raw_bytes)


def verify_entry(entry):
    if inventory() != entry["executable_inventory"]:
        raise ValueError("POST_SEAL_EXECUTABLE_INVENTORY_CHANGED")
    verify(entry["pins"])


def seal():
    if LANE.exists() or SCRATCH.exists():
        raise ValueError("EXCLUSIVE_NEW_LANE_REQUIRED")
    previous_charge = 0
    prior = ROOT / ".maturin/q121-16-5/attempt-001/limited-pilot-preparation-01/entry.json"
    pins = json.loads(prior.read_bytes())["source_and_prior_evidence_pins"]
    if ROUND == "02":
        predecessor = LANE.with_name("limited-adapter-01")
        old = json.loads((predecessor / "entry.json").read_bytes())
        pins = dict(old["pins"])
        for name in ("tools/q121_runtime/limited165/control.py",
                     "tests/liquidity_q121165/test_limited_adapter.py"):
            copy = predecessor / "failed-source" / Path(name).name
            if digest(copy) != pins.pop(name):
                raise ValueError("FAILED_SOURCE_COPY_CUSTODY")
            pins[str(copy.relative_to(ROOT))] = digest(copy)
        for path in predecessor.rglob("*"):
            if path.is_file():
                pins[str(path.relative_to(ROOT))] = digest(path)
        receipts = [json.loads(p.read_bytes()) for p in predecessor.glob("*/receipt.json")]
        if len(receipts) != 1 or receipts[0]["status"] != "FAIL_RETAINED":
            raise ValueError("EXACT_FAILED_PREDECESSOR_REQUIRED")
        previous_charge = sum(row["elapsed_seconds"] for row in receipts)
    verify(pins)
    resources()
    LANE.mkdir(parents=True); SCRATCH.mkdir(parents=True)
    pointer = DOC / "README.md"
    shutil.copyfile(pointer, LANE / "historical-README.md")
    pins[str((LANE / "historical-README.md").relative_to(ROOT))] = digest(pointer)
    paths = [ROOT / name for name in inventory()]
    paths += list(DOC.glob("limited_pilot*.json")) + [DOC / "LIMITED_PILOT_ADMISSION.md",
        DOC / "LIMITED_ADAPTER_PURE_ADMISSION.md", prior]
    if ROUND == "02":
        paths.append(DOC / "LIMITED_ADAPTER_FIXTURE_SUCCESSOR.md")
    roster = {}
    for path in paths:
        pins[str(path.relative_to(ROOT))] = digest(path)
        if path.name.startswith("test_limited"):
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
    entry = dict(schema="quantbt.q121165.limited_cold_entry.v1", pins=pins,
        base_commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        executable_inventory=inventory(), test_roster=roster, commands=["tests", "prepare"],
        scratch_inventory=[str(SCRATCH.relative_to(ROOT))], resources=resources(),
        maximum_command_seconds=300, total_seconds=600, metadata_cleanup_allowance_seconds=60,
        predecessor_charged_seconds=previous_charge,
        native_execution_authorized=False, financial_attempts=0,
        normalized_expansion_cap=32 * 1024**2, historical_expansion_debit=1_765_380_253)
    write_file(LANE, "entry.json", json_bytes(entry))
    return dict(status="SEALED_COLD_ONLY", named_tests=len(roster), cases=sum(roster.values()), pins=len(pins), resources=resources())


def run(name):
    entry = json.loads((LANE / "entry.json").read_bytes())
    old = [json.loads(p.read_bytes()) for p in LANE.glob("*/receipt.json")]
    if any(r["status"] != "PASS" for r in old):
        raise ValueError("FAILED_COMMAND_RETAINED_NO_AUTOMATIC_RETRY")
    if name not in entry["commands"] or (LANE / name).exists():
        raise ValueError("UNKNOWN_OR_ALREADY_SPENT_COMMAND")
    if name == "prepare" and not any(r["name"] == "tests" for r in old):
        raise ValueError("PURE_GATES_FIRST")
    verify_entry(entry); resources()
    timeout = min(300, 600 - entry["predecessor_charged_seconds"] - sum(r["elapsed_seconds"] for r in old))
    if timeout <= 0:
        raise ValueError("COLD_BUDGET_EXHAUSTED")
    output = LANE / name; output.mkdir()
    cmd = [sys.executable, "-B", "-m", "tools.q121_runtime.limited165.worker", name]
    env = dict(os.environ, PYTHONPATH=str(ROOT / "src") + os.pathsep + str(ROOT),
               PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1", TMPDIR=str(SCRATCH),
               PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
               Q121165_COLD_ROUND=ROUND,
               OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
    write_file(output, "intent.json", json_bytes(dict(command=cmd, entry_sha256=digest(LANE / "entry.json"),
               timeout_seconds=timeout, native_execution=False)))
    started, peak, failure = time.monotonic(), 0, None
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-16.5-limited-cold",
                       command=cmd, inherit_to_child=True) as owner:
        with (output / "command.log").open("xb") as log:
            child = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                start_new_session=True, pass_fds=(owner["lock_fd"],))
            try:
                while child.poll() is None:
                    resources(); peak = max(peak, owned_rss(os.getpid()))
                    if peak > 2 * 1024**3 or time.monotonic() - started > timeout:
                        raise RuntimeError("COLD_RSS_OR_TIME_CAP")
                    time.sleep(.1)
            except BaseException as error:
                failure = repr(error)
            finally:
                if child.poll() is None:
                    os.killpg(child.pid, signal.SIGKILL)
                code = child.wait()
        try:
            verify_entry(entry); resources()
        except BaseException as error:
            failure = repr(error)
        result = dict(name=name, status="PASS" if not code and failure is None else "FAIL_RETAINED",
            returncode=code, failure=failure, elapsed_seconds=time.monotonic() - started,
            peak_sampled_owned_rss_bytes=peak, log_sha256=digest(output / "command.log"), native_calls=0)
        write_file(output, "receipt.json", json_bytes(result))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "tests", "prepare"))
    args = parser.parse_args()
    result = seal() if args.action == "seal" else run(args.action)
    print(json.dumps(result, sort_keys=True))
    return int(result.get("status") == "FAIL_RETAINED")


if __name__ == "__main__":
    raise SystemExit(main())
