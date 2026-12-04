"""Serial source-only commands with durable budgets and unchanged prior custody."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from ..observed_slice import _directory
from ..owner import runtime_owner
from ..qualify import owned_rss, scratch_bytes
from ..source165.metadata import save

ROOT = Path(__file__).resolve().parents[3]
DOC = ROOT / "docs/upgrades/q121-16-5"
LANE = ROOT / ".maturin/q121-16-5/attempt-001/one-day-source-01"
RAW = LANE / "archives"
SCRATCH = ROOT / ".maturin/q121-16-5/attempt-001/scratch/one-day-source-01"
PLAN = DOC / "one_day_acquisition_plan.json"


def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(256 * 1024), b""):
            sha.update(part)
    return sha.hexdigest()


def resources():
    info = os.statvfs(ROOT)
    ram = next(int(row.split()[1]) * 1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    source = sum(path.stat().st_blocks * 512 for path in RAW.glob("*.payload"))
    temp = scratch_bytes(SCRATCH)
    evidence = scratch_bytes(LANE) - source
    extra = list((ROOT / "tools/q121_runtime/l2day165").glob("*.py")) + [PLAN]
    extra += [DOC / name for name in ("ONE_DAY_ACQUISITION_ADMISSION.md", "ONE_DAY_DECODE_CONTRACT.md",
              "ONE_DAY_TRADE_RECOVERY_CONTRACT.md", "ONE_DAY_SOURCE_REPORT.md", "one_day_source_result.json", "one_day_source_terminal.json")]
    extra += [ROOT / "tests/liquidity_q121165" / name for name in
              ("test_one_day_source.py", "test_one_day_framing_zip64.py", "test_one_day_decode.py", "test_one_day_recovery.py")]
    extra += [ROOT / "docs/maintenance/Q121_16_5_ONE_DAY_SOURCE_CLEANUP.md"]
    for path in extra:
        if path.is_file():
            evidence += path.stat().st_blocks * 512
    if (info.f_bavail * info.f_frsize < 5 * 1024**3 + 512 * 1024**2
            or info.f_favail < 10000 or ram < 512 * 1024**2
            or source + temp > 512 * 1024**2 or evidence > 32 * 1024**2):
        raise RuntimeError("one-day source resource guard")
    return {"disk_free_bytes": info.f_bavail * info.f_frsize, "free_inodes": info.f_favail,
            "ram_available_bytes": ram, "source_allocated_bytes": source,
            "temporary_bytes": temp, "evidence_bytes": evidence}


def verify(pins):
    errors = [name for name, sha in pins.items() if not (ROOT / name).is_file() or digest(ROOT / name) != sha]
    if errors:
        raise RuntimeError("one-day input changed: " + repr(errors[:5]))


def current_entry():
    for name in ("trade-entry.json", "decode-entry.json", "frame-entry.json", "container-entry.json", "entry.json"):
        if (LANE / name).is_file():
            return LANE / name
    return LANE / "entry.json"


def seal(decode=False):
    if decode:
        previous = json.loads(current_entry().read_bytes()); verify(previous["pins"])
        pins = dict(previous["pins"])
    else:
        _directory(ROOT, LANE.relative_to(ROOT), exclusive=True)
        _directory(ROOT, RAW.relative_to(ROOT), exclusive=True)
        _directory(ROOT, SCRATCH.relative_to(ROOT), exclusive=True)
        prior = ROOT / ".maturin/q121-16-5/attempt-001/source-trace-01/entry-v3.json"
        terminal = DOC / "source_trace_terminal.json"
        pins = dict(json.loads(prior.read_bytes())["pins"])
        pins.update(json.loads(terminal.read_bytes())["source_and_evidence_pins"])
        pins[str(terminal.relative_to(ROOT))] = digest(terminal)
        pins[str(prior.relative_to(ROOT))] = digest(prior)
        verify(pins)
    for folder in (ROOT / "tools/q121_runtime/l2day165",):
        for path in folder.glob("*.py"):
            pins[str(path.relative_to(ROOT))] = digest(path)
    for path in (PLAN, DOC / "ONE_DAY_ACQUISITION_ADMISSION.md",
                 ROOT / "tests/liquidity_q121165/test_one_day_source.py"):
        pins[str(path.relative_to(ROOT))] = digest(path)
    if decode:
        for path in (ROOT / "tests/liquidity_q121165/test_one_day_decode.py", DOC / "ONE_DAY_DECODE_CONTRACT.md"):
            pins[str(path.relative_to(ROOT))] = digest(path)
        for path in RAW.iterdir():
            if path.is_file():
                pins[str(path.relative_to(ROOT))] = digest(path)
    value = {"pins": pins, "resources": resources(), "source_only": True,
             "base_commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()}
    save(LANE / ("decode-entry.json" if decode else "entry.json"), value)
    return {"status": "SEALED_SOURCE_ONLY", "pins": len(pins)}


def receipts():
    return [json.loads(path.read_bytes()) for path in LANE.glob("*/receipt.json")]


def run(name):
    if name not in {"tests-transport", "tests-container", "tests-review", "tests-recovery", "acquire", "inspect", "tests-decode", "decode", "recover"}:
        raise ValueError("unregistered source command")
    entry = json.loads(current_entry().read_bytes()); verify(entry["pins"]); resources()
    old = receipts()
    for path in LANE.glob("*/intent.json"):
        if not path.with_name("receipt.json").is_file():
            raise RuntimeError("unfinished prior command, no free retry")
    failed = [row for row in old if row["returncode"] or row["guard_failure"]]
    if failed:
        permitted_recovery = (name in {"tests-recovery", "recover"} and len(failed) == 1
            and failed[0]["name"] == "decode" and not failed[0]["guard_failure"]
            and (LANE / "trade-entry.json").is_file()
            and json.loads((LANE / "decode/result.json").read_bytes())["failure"] ==
                {"type": "SliceError", "message": "invalid_decimal_string:trade_size"})
        if not permitted_recovery:
            raise RuntimeError("failed command held, no automatic retry")
    required = {"acquire": "tests-transport", "inspect": "acquire", "tests-decode": "inspect", "decode": "tests-decode"}.get(name)
    if name == "acquire" and (LANE / "container-entry.json").is_file():
        required = "tests-container"
    if name == "tests-review":
        required = "acquire"
    if name == "inspect" and (LANE / "frame-entry.json").is_file():
        required = "tests-review"
    if name == "tests-recovery":
        required = "decode"
    if name == "recover":
        required = "tests-recovery"
    if required and not any(row["name"] == required for row in old):
        raise RuntimeError("required previous source gate missing")
    debit = sum(row["elapsed_seconds"] for row in old if row["name"] != "acquire")
    if name in {"tests-recovery", "recover"}:
        debit += json.loads((LANE / "trade-diagnosis/result.json").read_bytes())["elapsed_seconds"]
    timeout = 600 if name == "acquire" else min(300 if name == "decode" else 120, 600 - debit)
    if timeout <= 0:
        raise RuntimeError("offline budget exhausted")
    directory = _directory(ROOT, (LANE / name).relative_to(ROOT), exclusive=True)
    command = [sys.executable, "-B", "-X", "pycache_prefix=" + str(SCRATCH / "bytecode"),
               "-m", "tools.q121_runtime.l2day165.worker", name]
    save(directory / "intent.json", {"command": command, "entry_sha256": digest(current_entry()),
         "timeout_seconds": timeout, "offline_debit_seconds": debit})
    env = dict(os.environ, PYTHONNOUSERSITE="1", PYTHONPATH=str(ROOT), TMPDIR=str(SCRATCH),
               PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
               MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
    started, peak, failure = time.monotonic(), 0, None
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-16.5-one-day",
                       command=command, inherit_to_child=True) as owner:
        with (directory / "command.log").open("xb") as log:
            child = subprocess.Popen(command, cwd=ROOT, env=env, stdout=log,
                                     stderr=subprocess.STDOUT, start_new_session=True,
                                     pass_fds=(owner["lock_fd"],))
            while child.poll() is None:
                try:
                    resources(); peak = max(peak, owned_rss(os.getpid()))
                    if peak > 512 * 1024**2 or time.monotonic() - started > timeout:
                        raise RuntimeError("owned RSS or time budget exceeded")
                except BaseException as error:
                    failure = str(error); os.killpg(child.pid, signal.SIGKILL); break
                time.sleep(0.05)
            code = child.wait()
        try:
            verify(entry["pins"]); resources()
        except BaseException as error:
            failure = str(error)
        value = {"name": name, "returncode": code, "guard_failure": failure,
                 "elapsed_seconds": time.monotonic() - started, "peak_owned_rss_bytes": peak,
                 "log_sha256": digest(directory / "command.log"), "native_calls": 0,
                 "financial_requests": 0}
        save(directory / "receipt.json", value)
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("seal", "seal-container", "seal-review", "seal-decode", "seal-recovery", "tests-transport", "tests-container", "tests-review", "tests-recovery", "acquire", "inspect", "tests-decode", "decode", "recover"))
    args = parser.parse_args()
    if args.action == "seal-recovery":
        old = json.loads((LANE / "decode-entry.json").read_bytes())
        changes = json.loads((LANE / "pre-trade-recovery/pins.json").read_bytes())
        verify({name: sha for name, sha in old["pins"].items() if name not in changes})
        for name, row in changes.items():
            if digest(ROOT / row["copy"]) != row["sha256"] or old["pins"].get(name) != row["sha256"]:
                raise RuntimeError("pre-recovery source custody failed")
            old["pins"][name] = digest(ROOT / name)
        for path in (ROOT / "tools/q121_runtime/l2day165/diagnose.py", ROOT / "tools/q121_runtime/l2day165/recover.py",
                     ROOT / "tests/liquidity_q121165/test_one_day_recovery.py", DOC / "ONE_DAY_TRADE_RECOVERY_CONTRACT.md"):
            old["pins"][str(path.relative_to(ROOT))] = digest(path)
        for folder in (LANE / "normalized", LANE / "decode", LANE / "trade-diagnosis"):
            for path in folder.iterdir():
                if path.is_file():
                    old["pins"][str(path.relative_to(ROOT))] = digest(path)
        old["previous_entry_sha256"] = digest(LANE / "decode-entry.json")
        old["recovery_scope"] = "exact scientific trade strings + source-byte book prefix comparison, no book-state replay or HTTP"
        save(LANE / "trade-entry.json", old)
        result = {"status": "TRADE_RECOVERY_SOURCE_SEALED", "pins": len(old["pins"])}
    elif args.action in {"seal-container", "seal-review"}:
        reviewed = args.action == "seal-review"
        predecessor = LANE / ("container-entry.json" if reviewed else "entry.json")
        old = json.loads(predecessor.read_bytes())
        folder = "pre-frame-review" if reviewed else "pre-container-review"
        changes = json.loads((LANE / folder / "pins.json").read_bytes())
        verify({name: sha for name, sha in old["pins"].items() if name not in changes})
        for name, row in changes.items():
            if digest(ROOT / row["copy"]) != row["sha256"] or old["pins"].get(name) != row["sha256"]:
                raise RuntimeError("pre-review source mismatch")
            old["pins"][name] = digest(ROOT / name)
        if reviewed:
            for path in (ROOT / "tools/q121_runtime/l2day165/frame_guards.py",
                         ROOT / "tests/liquidity_q121165/test_one_day_framing_zip64.py"):
                old["pins"][str(path.relative_to(ROOT))] = digest(path)
            for path in RAW.iterdir():
                if path.is_file():
                    old["pins"][str(path.relative_to(ROOT))] = digest(path)
        old["previous_entry_sha256"] = digest(predecessor)
        old["review_scope"] = "strict framing/ZIP64 and captured-source pins, no HTTP retry" if reviewed else "bounded tar metadata before allocation; no HTTP retry"
        save(LANE / ("frame-entry.json" if reviewed else "container-entry.json"), old)
        result = {"status": "CONTAINER_SUCCESSOR_SEALED", "pins": len(old["pins"])}
    else:
        result = seal(args.action == "seal-decode") if args.action.startswith("seal") else run(args.action)
    print(json.dumps(result, sort_keys=True))
    return int(bool(result.get("returncode")) or bool(result.get("guard_failure")))


if __name__ == "__main__":
    raise SystemExit(main())
