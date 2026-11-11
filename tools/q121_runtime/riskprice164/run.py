"""Bounded serial commands with create-only logs and no implicit retries."""
import argparse
import hashlib
import json
import os
import signal
import subprocess
import time

from . import ADMISSION, LANE, PARENT, PYTHON, ROOT, ROOTS, TARGET, WHEELS, pins, q
from ..owner import runtime_owner
from .context import CONTEXT, child_context

GIB = 1024**3


def spent():
    seconds = 0.0
    for entry in LANE.glob("commands/*/entry.json"):
        receipt = entry.with_name("receipt.json")
        if not receipt.exists():
            raise ValueError("nonterminal prior command; no implicit retry")
        seconds += json.loads(receipt.read_text())["wall_seconds"]
    return seconds


def resources(*, forecast=0):
    fs = os.statvfs(ROOT)
    ram = next(int(row.split()[1])*1024 for row in open("/proc/meminfo") if row.startswith("MemAvailable:"))
    scratch = sum(q.scratch_bytes(p) for p in ROOTS)
    retained = q.retained_bytes(PARENT)
    if (fs.f_bavail*fs.f_frsize < 5*GIB + max(0, 4*GIB-scratch)
            or fs.f_favail < 10000 or ram < 512*1024**2
            or retained+forecast > 128*1024**2 or scratch > 4*GIB):
        raise ValueError("risk-price resource admission failed")
    return dict(free_bytes=fs.f_bavail*fs.f_frsize, free_inodes=fs.f_favail,
                ram_available=ram, retained_bytes=retained, scratch_bytes=scratch)


def pin_set(path, values):
    # Content-address repeated manifests, retaining each command's original path.
    raw = (json.dumps(values, sort_keys=True, separators=(",", ":"))+"\n").encode()
    store = LANE / "pin-sets"
    store.mkdir(exist_ok=True)
    shared = store / (hashlib.sha256(raw).hexdigest()+".json")
    if shared.exists():
        if shared.is_symlink() or shared.read_bytes() != raw:
            raise ValueError("pin store changed")
    else:
        with shared.open("xb") as stream:
            stream.write(raw)
        shared.chmod(0o444)
    os.link(shared, path)


def run_child(command, env, lock_fd, out, timeout):
    start, peak, scratch_peak, reason, process, code = time.monotonic(), 0, 0, None, None, None
    try:
        with (out/"command.log").open("x") as log:
            try:
                process = subprocess.Popen(command, cwd=ROOT, env=env, start_new_session=True,
                    stdout=log, stderr=subprocess.STDOUT, pass_fds=(lock_fd,))
                while process.poll() is None:
                    peak = max(peak, q.owned_rss(process.pid))
                    scratch_peak = max(scratch_peak, sum(q.scratch_bytes(p) for p in ROOTS))
                    fs = os.statvfs(ROOT)
                    ram = next(int(row.split()[1])*1024 for row in open("/proc/meminfo") if row.startswith("MemAvailable:"))
                    if (peak > 2*GIB or scratch_peak > 4*GIB
                            or q.retained_bytes(PARENT) > 128*1024**2
                            or fs.f_bavail*fs.f_frsize < 5*GIB or ram < 512*1024**2
                            or time.monotonic()-start > timeout):
                        reason = "RESOURCE_GUARD"
                        break
                    time.sleep(.1)
            except BaseException as error:
                reason = "LAUNCH_OR_EXECUTION_ERROR:"+type(error).__name__
            finally:
                if process is not None:
                    if process.poll() is None:
                        os.killpg(process.pid, signal.SIGTERM)
                        try:
                            process.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            os.killpg(process.pid, signal.SIGKILL)
                    code = process.wait()
    except BaseException as error:
        reason = "PROCESS_FINALIZATION_ERROR:"+type(error).__name__
    return dict(exit_code=code, stop_reason=reason, observed_tree_peak_rss_bytes=peak,
                observed_scratch_peak_bytes=scratch_peak)


def terminal_checks(source, *, rust_only=False, owner_only=False, candidate=None, native_build=False):
    unchanged, reason, outputs, final = False, None, {}, None
    try:
        unchanged = source == pins(rust_only=rust_only, owner_only=owner_only)
        if candidate is not None:
            from .candidate import verify
            unchanged &= candidate == verify()
        if native_build:
            wheels = list(WHEELS.glob("*.whl"))
            if len(wheels) != 1 or wheels[0].is_symlink():
                raise ValueError("one new build output required")
            outputs = {str(wheels[0].relative_to(ROOT)):q.digest(wheels[0])}
    except BaseException as error:
        unchanged = False
        reason = "TERMINAL_CUSTODY:"+type(error).__name__
    try:
        final = resources()
    except BaseException as error:
        reason = reason or "FINAL_RESOURCE_GUARD:"+type(error).__name__
    return unchanged, reason, outputs, final


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--rust-only", action="store_true")
    parser.add_argument("--owner-only", action="store_true")
    parser.add_argument("--candidate", action="store_true")
    parser.add_argument("--forecast", type=int, default=256*1024)
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if (not args.name.replace("-", "").isalnum() or not command
            or not 0 < args.timeout <= 900 or not 0 <= args.forecast <= 7*1024**2
            or command[0] not in {"cargo", PYTHON}
            or sum((args.rust_only, args.owner_only, args.candidate)) > 1):
        raise ValueError("explicit bounded qualification command required")
    if command[0] == "cargo" and not {"test", "--offline", "--locked"} <= set(command):
        raise ValueError("Rust test command must be locked/offline")
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q121164-risk-price-native",
                       command=command, inherit_to_child=True) as owner:
        LANE.mkdir(parents=True, exist_ok=True)
        remaining = 1800 - spent()
        if remaining <= 0:
            raise ValueError("qualification budget exhausted")
        entry_resources = resources(forecast=args.forecast)
        native_build = command[:4] == [PYTHON, "-m", "maturin", "build"]
        if native_build and (WHEELS.exists() or "--out" not in command
                or ROOT/command[command.index("--out")+1] != WHEELS):
            raise ValueError("new declared build output directory required")
        candidate = None
        if args.candidate:
            from .candidate import verify
            candidate = verify()
        out = LANE / "commands" / args.name
        out.mkdir(parents=True, exist_ok=False)
        source = pins(rust_only=args.rust_only, owner_only=args.owner_only)
        pin_set(out / "source-pins.json", source)
        pin_set(out / "rust-pins.json", q.pins(rust_only=True))
        q.save(out / "entry.json", dict(command=command, admission_sha256=q.digest(ADMISSION),
               remaining_seconds=remaining, **entry_resources))
        ROOTS[2].mkdir(parents=True, exist_ok=True)
        env = {k:v for k,v in os.environ.items() if not k.startswith(("Q121_", "QUANTBT_"))
               and k not in {"PYTHONPATH", "PYTHONHOME", "PYTEST_ADDOPTS", "PYTEST_PLUGINS"}}
        env.update(PYTHONPATH=str(ROOT / "src")+os.pathsep+str(ROOT), PYTHONDONTWRITEBYTECODE="1",
            PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", CARGO_BUILD_JOBS="1", CARGO_TARGET_DIR=str(ROOTS[0]),
            CARGO_INCREMENTAL="0", CARGO_NET_OFFLINE="true", PYO3_PYTHON=PYTHON,
            RUST_TEST_THREADS="1", RUSTFLAGS="", CARGO_ENCODED_RUSTFLAGS="", RUSTDOCFLAGS="",
            OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
            NUMBA_NUM_THREADS="1", NUMEXPR_NUM_THREADS="1", TMPDIR=str(ROOTS[2]),
            NUMBA_CACHE_DIR=str(ROOTS[2]/"numba"), MPLCONFIGDIR=str(ROOTS[2]/"matplotlib"),
            HYPOTHESIS_STORAGE_DIRECTORY=str(ROOTS[2]/"hypothesis"))
        env.update(child_context(CONTEXT))
        if args.candidate:
            env.update(PYTHONPATH=str(TARGET)+os.pathsep+env["PYTHONPATH"],
                Q121_RISK_PRICE_NATIVE_ROOT=str(TARGET), Q121_DUST_NATIVE_ROOT=str(TARGET),
                Q121_OBSERVATION_V2_NATIVE_ROOT=str(TARGET),
                QUANTBT_REPAIR_NATIVE_SHA256=next(v for k,v in candidate["files"].items() if k.endswith(".so")))
        start = time.monotonic()
        execution = run_child(command, env, owner["lock_fd"], out, min(args.timeout, remaining))
        unchanged, terminal_reason, outputs, final = terminal_checks(source,
            rust_only=args.rust_only, owner_only=args.owner_only, candidate=candidate,
            native_build=native_build and execution["exit_code"] == 0)
        reason = execution["stop_reason"] or terminal_reason
        if final is not None:
            execution["observed_scratch_peak_bytes"] = max(execution["observed_scratch_peak_bytes"], final["scratch_bytes"])
        if time.monotonic()-start > min(args.timeout, remaining):
            reason = reason or "FINAL_TIME_GUARD"
        receipt = dict(command=command, **execution, wall_seconds=time.monotonic()-start,
            source_scope="RUST" if args.rust_only else "OWNER" if args.owner_only else "AFFECTED",
            source_unchanged=unchanged, source_pins_sha256=q.digest(out/"source-pins.json"),
            rust_pins_sha256=q.digest(out/"rust-pins.json"),
            log_sha256=q.digest(out/"command.log") if (out/"command.log").is_file() else None,
            output_wheels=outputs,
            final_resources=final, new_market_pilot_intents=0,
            status="PASS" if execution["exit_code"]==0 and unchanged and reason is None else "FAIL_RETAINED")
        receipt["stop_reason"] = reason
        q.save(out/"receipt.json", receipt)
        print(json.dumps(receipt, sort_keys=True))
        return 0 if receipt["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
