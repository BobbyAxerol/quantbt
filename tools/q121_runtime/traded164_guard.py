"""Finite serial owner for the separately approved four-control grant."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from . import qualify as q
from .owner import runtime_owner

ROOT = q.ROOT
LANE = ROOT / ".maturin/q121-16-4/attempt-001"
CONTROL = LANE / "traded-financing"
SCRATCH = LANE / "scratch"
PYTHON = "/root/bobby/pool_alpha/.venv/bin/python"
ADMISSION = ROOT / "docs/upgrades/q121-16-4/traded_financing_admission.json"


def used_seconds():
    total = 0.
    for entry in sorted((CONTROL / "commands").glob("*/entry.json")):
        receipt = entry.parent / "receipt.json"
        if not receipt.is_file():
            raise ValueError("nonterminal prior owner; no automatic recovery")
        value = json.loads(receipt.read_bytes())
        # Two earlier preparation-only commands timed the child, not the guard.
        # Preserve those receipts and charge their full admitted 120s ceiling.
        total += value["wall_seconds"] if value.get("timing_scope") == "GUARD_PREPARATION_THROUGH_TERMINAL_CHECK" else 120.
    return total


def prior_financial_guards():
    for entry in sorted((CONTROL / "commands").glob("*/entry.json")):
        if json.loads(entry.read_bytes())["role"] != "finance":
            continue
        path = entry.parent / "receipt.json"
        if not path.is_file():
            raise ValueError("nonterminal financial guard; no continuation")
        receipt = json.loads(path.read_bytes())
        if receipt["status"] != "PASS" or not receipt["source_unchanged"]:
            raise ValueError("failed financial parent guard; owner review required")


def retained_headroom(grant, retained, *, forecast):
    if retained + (grant["incremental_peak_forecast_bytes"] if forecast else 0) > grant["maximum_retained_bytes"]:
        raise ValueError("retained output has no admitted forecast headroom")


def resources(grant, *, forecast=False):
    fs = os.statvfs(ROOT)
    available = next(int(row.split()[1])*1024 for row in Path("/proc/meminfo").read_text().splitlines()
        if row.startswith("MemAvailable:"))
    retained = q.retained_bytes(LANE)
    retained_headroom(grant, retained, forecast=forecast)
    if (fs.f_bavail*fs.f_frsize < grant["minimum_disk_reserve_bytes"] +
            (grant["incremental_peak_forecast_bytes"] if forecast else 0)
            or fs.f_favail < grant["minimum_free_inodes"]
            or available < grant["minimum_available_ram_bytes"]
            or q.scratch_bytes(SCRATCH) > grant["maximum_scratch_bytes"]):
        raise ValueError("traded-control resource admission failed")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize, free_inodes=fs.f_favail,
        available_ram_bytes=available, retained_bytes=retained)


def candidate():
    spec = json.loads((LANE / "native-candidate-observation-v2.json").read_bytes())
    build = json.loads((ROOT / spec["build_receipt"]).read_bytes())
    q.LANE = LANE
    if (build["status"] != "PASS" or not build["source_unchanged"]
            or q.digest(ROOT / spec["wheel"]) != json.loads(ADMISSION.read_bytes())["native_wheel_sha256"]
            or json.loads((ROOT / spec["build_receipt"]).with_name("source-pins.json").read_bytes()) != q.pins(rust_only=True)):
        raise ValueError("qualified native source/artifact mismatch")
    target = SCRATCH / "observation-v2-import"
    if any(q.digest(target / name) != value for name, value in spec["files"].items()):
        raise ValueError("exact native staging required")
    return target, spec


def command_for(role, case, facade, output):
    base = [PYTHON, "-B", "-m"]
    if role == "restore":
        return base + ["tools.q121_runtime.observation164_candidate", "--restore"]
    if role == "tests":
        return base + ["pytest", "-q", "-p", "no:cacheprovider",
            "--basetemp=" + str(SCRATCH / "traded-financing-pytest/fixtures"),
            "--junitxml=" + str(output / "junit.xml"),
            "tests/tools/test_traded164_control.py", "tests/tools/test_campaign164_combined_oracle.py",
            "tests/tools/test_campaign164_loan.py", "tests/tools/test_pilot164_packet.py"]
    if role == "finance":
        if case not in ("full", "adverse") or facade not in ("family", "generic"):
            raise ValueError("explicit prescribed case/facade required")
        return base + ["tools.q121_runtime.traded164_execute", "--case", case, "--facade", facade]
    if role == "readback":
        return base + ["tools.q121_runtime.traded164_readback", "--output", str(output / "cold-receipt.json")]
    raise ValueError("unregistered control command")


def main():
    started = time.monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--role", choices=("restore", "tests", "finance", "readback"), required=True)
    parser.add_argument("--case", choices=("full", "adverse"))
    parser.add_argument("--facade", choices=("family", "generic"))
    args = parser.parse_args()
    if not args.name.replace("-", "").isalnum():
        raise ValueError("safe fresh command name required")
    grant = json.loads(ADMISSION.read_bytes())
    if grant["status"] != "OWNER_APPROVED":
        raise ValueError("owner control grant required")
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q121-16-4-traded-controls",
                       command=sys.argv, inherit_to_child=True) as owner:
        if args.role in ("finance", "readback"):
            prior_financial_guards()
        admission = resources(grant, forecast=True)
        remaining = grant["maximum_queue_seconds"] - used_seconds()
        if remaining <= 0:
            raise ValueError("aggregate control grant exhausted")
        output = CONTROL / "commands" / args.name
        output.mkdir(parents=True, exist_ok=False)
        command = command_for(args.role, args.case, args.facade, output)
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"), PYTHONDONTWRITEBYTECODE="1",
            OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", NUMBA_NUM_THREADS="1",
            NUMEXPR_NUM_THREADS="1", Q121_TRADED_CONTROL_OWNER="APPROVED_SERIAL_GUARD")
        temporary = SCRATCH / "traded-financing-pytest"
        temporary.mkdir(parents=True, exist_ok=True)
        env.update(TMPDIR=str(temporary), NUMBA_CACHE_DIR=str(temporary / "numba"),
            MPLCONFIGDIR=str(temporary / "matplotlib"), HYPOTHESIS_STORAGE_DIRECTORY=str(temporary / "hypothesis"))
        if args.role == "finance":
            target, _spec = candidate()
            env["PYTHONPATH"] = str(target) + os.pathsep + env["PYTHONPATH"]
        q.LANE = LANE
        pins = {n: v for n, v in q.pins().items() if n.startswith(("src/", "rust/", "tools/"))}
        for path in (ADMISSION, ROOT / "docs/upgrades/q121-16-4/TRADED_FINANCING_CONTROL_PROPOSAL.md",
                     ROOT / "tests/tools/test_traded164_control.py"):
            pins[str(path.relative_to(ROOT))] = q.digest(path)
        # The same immutable source manifest is shared, not copied per account.
        store = CONTROL / "source-manifests"
        store.mkdir(exist_ok=True)
        encoded = (json.dumps(pins, sort_keys=True, indent=2) + "\n").encode()
        import hashlib
        source = store / (hashlib.sha256(encoded).hexdigest() + ".json")
        if not source.exists():
            with source.open("xb") as stream:
                stream.write(encoded)
        elif source.read_bytes() != encoded:
            raise ValueError("source-manifest custody differs")
        q.save(output / "entry.json", dict(command=command, role=args.role, source_manifest=str(source.relative_to(ROOT)),
            source_manifest_sha256=q.digest(source), admission_sha256=q.digest(ADMISSION),
            remaining_seconds=remaining, **admission))
        peak, scratch_peak, reason = 0, 0, None
        with (output / "command.log").open("x") as log:
            process = subprocess.Popen(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                start_new_session=True, pass_fds=(owner["lock_fd"],))
            try:
                while process.poll() is None:
                    peak = max(peak, q.owned_rss(process.pid))
                    scratch_peak = max(scratch_peak, q.scratch_bytes(SCRATCH))
                    resources(grant)
                    if peak > grant["maximum_rss_bytes"] or time.monotonic()-started > min(remaining, grant["maximum_command_seconds"]):
                        raise ValueError("RSS/time resource guard")
                    time.sleep(.1)
            except BaseException as error:
                reason = type(error).__name__ + ":" + str(error)
            finally:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                code = process.wait()
        unchanged = all(q.digest(ROOT / name) == value for name, value in pins.items())
        try:
            terminal = resources(grant)
        except ValueError as error:
            terminal = {}; reason = reason or str(error)
        receipt = dict(status="PASS" if code == 0 and unchanged and reason is None else "FAIL_RETAINED",
            exit_code=code, stop_reason=reason, wall_seconds=time.monotonic()-started,
            timing_scope="GUARD_PREPARATION_THROUGH_TERMINAL_CHECK",
            observed_tree_peak_rss_bytes=peak, observed_scratch_peak_bytes=scratch_peak,
            source_unchanged=unchanged, log_sha256=q.digest(output / "command.log"), terminal=terminal)
        q.save(output / "receipt.json", receipt)
        print(json.dumps(receipt, sort_keys=True))
        return 0 if receipt["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
