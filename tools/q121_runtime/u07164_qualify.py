"""Pure-only U07 successor custody/tests/seal and registered scratch cleanup."""
import argparse
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import shutil
import signal
import stat
import sys
import time
import traceback

from .owner import runtime_owner

ROOT = Path(__file__).resolve().parents[2]
PARENT = ROOT / ".maturin/q121-16-4/attempt-001"
PREDECESSOR = PARENT / "u07-fee-baseline-successor-01"
LANE = PARENT / "u07-fee-baseline-successor-02"
SCRATCH = PARENT / "scratch/u07-fee-baseline-successor-02"
SCRATCH_ROOTS = (PARENT / "scratch/u07-fee-baseline-successor-01", SCRATCH)
PRIOR = PARENT / "u04-u07-native-03/entry.json"
PRIOR_SHA = "c41ba42f399755fe5f13985771c58110f2301ac3e41b9e01bd5bea222f239347"
PRIOR_SECONDS = 157.43199266609736
ADMISSION = "docs/upgrades/q121-16-4/U07_FEE_BASELINE_SUCCESSOR_ADMISSION.md"
ADDITIONS = ("tools/q121_runtime/u07164.py", "tools/q121_runtime/u07164_qualify.py",
             "tests/tools/test_u07164_fee_successor.py", ADMISSION)
TESTS = ("tests/tools/test_u04_u07_native_packet.py", "tests/tools/test_u04_u07_native_oracle.py",
    "tests/tools/test_request164_cases.py", "tests/tools/test_request164_u06.py",
    "tests/tools/test_campaign164_store.py", "tests/tools/test_cold164_packets.py",
    "tests/tools/test_u04_u07_successor.py", "tests/tools/test_u04_u07_committed.py",
    "tests/tools/test_u07164_fee_successor.py")


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, separators=(",", ":"), allow_nan=False)
        stream.write("\n")


def verify(pins):
    for name, expected in pins.items():
        path = ROOT / name
        if path.is_symlink() or path.resolve(strict=True) != path or digest(path) != expected:
            raise ValueError("protected pin differs: " + name)


def financial_intents(parent):
    return {str(p.relative_to(ROOT)): digest(p) for p in parent.glob("**/native-session-intents/*.json")
            if not p.is_relative_to(parent / "scratch")}


def allocated(root, *, exclude=None):
    seen, size = set(), 0
    for path in root.rglob("*"):
        if exclude is not None and path.is_relative_to(exclude):
            continue
        info = path.lstat()
        identity = (info.st_dev, info.st_ino)
        if stat.S_ISREG(info.st_mode) and identity not in seen:
            seen.add(identity);size += info.st_blocks * 512
    return size


def resources(*, forecast=0):
    space = os.statvfs(PARENT)
    ram = next(int(s.split()[1]) * 1024 for s in Path("/proc/meminfo").read_text().splitlines()
               if s.startswith("MemAvailable:"))
    phase = allocated(PARENT, exclude=PARENT / "scratch")
    retained = sum(allocated(p) for p in (PREDECESSOR, LANE) if p.exists())
    scratch = sum(allocated(p) for p in SCRATCH_ROOTS if p.exists())
    seconds = sum(json.loads(p.read_text())["seconds"] for p in LANE.glob("commands/*/receipt.json"))
    seconds += sum(json.loads(p.read_text())["seconds"] for p in
                   (LANE / "entry-timing.json", LANE / "cleanup.json") if p.exists())
    prior_pure = sum(json.loads(p.read_text())["seconds"] for p in
        (PREDECESSOR / "entry-timing.json", PREDECESSOR / "commands/tests/receipt.json"))
    seconds += prior_pure
    if (space.f_bavail * space.f_frsize < 5 * 1024**3 + 32 * 1024**2
            or space.f_favail < 10000 or ram < 512 * 1024**2 or scratch > 32 * 1024**2
            or retained + forecast > 2 * 1024**2 or phase + forecast > 128 * 1024**2
            or seconds + 120 > 600 or PRIOR_SECONDS + seconds + 120 > 1200):
        raise ValueError("pure successor resource admission failed")
    return dict(free_bytes=space.f_bavail * space.f_frsize, free_inodes=space.f_favail,
        available_ram_bytes=ram, phase_unique_inode_allocated_bytes=phase,
        incremental_retained_bytes=retained, scratch_bytes=scratch,
        new_command_seconds=seconds, prior_failed_pure_seconds=prior_pure, prior_seconds=PRIOR_SECONDS)


def initialize():
    start = time.monotonic()
    before = resources(forecast=1024**2)
    if digest(PRIOR) != PRIOR_SHA:
        raise ValueError("prior source/custody entry changed")
    previous = json.loads(PRIOR.read_bytes())
    verify(previous["source_pins"])
    old_entry = json.loads((PREDECESSOR / "entry.json").read_bytes())
    old_receipt = json.loads((PREDECESSOR / "commands/tests/receipt.json").read_bytes())
    if old_receipt["status"] != "FAIL_RETAINED":
        raise ValueError("explicit failed-pure predecessor required")
    if any((ROOT / n).is_symlink() for n in ADDITIONS):
        raise ValueError("new source symlink not allowed")
    pins = previous["source_pins"] | {n: digest(ROOT / n) for n in ADDITIONS}
    history = {str(p.relative_to(ROOT)): digest(p) for p in PARENT.rglob("*")
        if p.is_file() and not p.is_relative_to(PARENT / "scratch")}
    intents = sorted(n for n in history if "/native-session-intents/" in n)
    if len(intents) != 62 or SCRATCH.exists():
        raise ValueError("62 spent intents and absent fresh scratch required")
    LANE.mkdir(exist_ok=False)
    save(LANE / "historical-pins.json", history)
    entry = dict(schema="q121164.u07_fee_baseline_pure_entry.v1", source_pins=pins,
        prior_entry=str(PRIOR.relative_to(ROOT)), prior_entry_sha256=PRIOR_SHA,
        historical_pins_sha256=digest(LANE / "historical-pins.json"),
        historical_files=len(history), intent_pins={n: history[n] for n in intents},
        native_execution_authorized=False, native_staging_authorized=False,
        source_deltas=[], additions=list(ADDITIONS), tests=list(TESTS), resources_before=before)
    entry["failed_pure_predecessor"] = dict(entry_sha256=digest(PREDECESSOR / "entry.json"),
        receipt_sha256=digest(PREDECESSOR / "commands/tests/receipt.json"),
        source_snapshot_sha256=digest(PREDECESSOR / "source-before-inventory-repair/manifest.json"),
        additive_source_deltas={n: dict(before=old_entry["source_pins"][n], after=pins[n])
            for n in ADDITIONS if old_entry["source_pins"][n] != pins[n]})
    save(LANE / "entry.json", entry)
    save(LANE / "entry-timing.json", dict(seconds=time.monotonic() - start))
    print(json.dumps(dict(status="PASS_PURE_ENTRY_ONLY", entry_sha256=digest(LANE / "entry.json"),
        source_pins=len(pins), historical_files=len(history), financial_intents=len(intents))))


def load_entry(expected):
    if not expected or digest(LANE / "entry.json") != expected:
        raise ValueError("explicit current entry digest required")
    entry = json.loads((LANE / "entry.json").read_bytes())
    if (entry["schema"] != "q121164.u07_fee_baseline_pure_entry.v1"
            or entry["native_execution_authorized"] is not False
            or entry["native_staging_authorized"] is not False
            or entry["source_deltas"] or entry["tests"] != list(TESTS)):
        raise ValueError("pure-only source/tests/authority mismatch")
    verify(entry["source_pins"])
    path = LANE / "historical-pins.json"
    if digest(path) != entry["historical_pins_sha256"]:
        raise ValueError("historical manifest hash differs")
    verify(json.loads(path.read_bytes()))
    current = financial_intents(PARENT)
    if current != entry["intent_pins"]:
        raise ValueError("spent financial intents changed")
    return entry


def require_tests(entry_sha):
    path = LANE / "commands/tests/receipt.json"
    if not path.exists():
        raise ValueError("current-source passing pure receipt required before seal")
    receipt = json.loads(path.read_bytes())
    if (receipt["status"] != "PASS_PURE_ONLY" or receipt["entry_sha256"] != entry_sha
            or receipt["boundary"]["status"] != "PASS_CONTRACT_ONLY_BOUNDARY"):
        raise ValueError("current-source passing pure receipt required before seal")


def execute(role, entry_sha):
    if role not in {"tests", "seal"}:
        raise ValueError("pure tests/seal roles only")
    entry = load_entry(entry_sha)
    before = resources(forecast=512 * 1024)
    if any(json.loads(p.read_text())["status"] != "PASS_PURE_ONLY"
           for p in LANE.glob("commands/*/receipt.json")):
        raise ValueError("prior failure stops pure successor; no automatic retry")
    if role == "seal":
        require_tests(entry_sha)
    out = LANE / "commands" / role
    out.mkdir(parents=True, exist_ok=False)
    start = time.monotonic();code = 1;error = None;result = None;boundary = None
    resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    def expired(signum, frame):
        raise TimeoutError("120-second pure command limit")
    signal.signal(signal.SIGALRM, expired);signal.alarm(120)
    try:
        from .request164.boundary import RequestBoundary
        boundary = RequestBoundary(ROOT);boundary.install()
        if role == "tests":
            import pytest
            SCRATCH.mkdir(parents=True, exist_ok=False)
            with (out / "command.log").open("x") as log, redirect_stdout(log), redirect_stderr(log):
                code = int(pytest.main(["-q", "--noconftest", "-p", "no:cacheprovider",
                    "--basetemp=" + str(SCRATCH / "pytest"), "--junitxml=" + str(out / "junit.xml"), *TESTS]))
        else:
            from .u07164 import seal
            result = seal(out / "sealed", ROOT, entry["source_pins"])
            save(out / "seal-result.json", result);code = 0
        load_entry(entry_sha)
    except BaseException as exc:
        error = repr(exc)
        with (out / "exception.txt").open("x") as stream:
            stream.write(traceback.format_exc())
        traceback.print_exc()
    finally:
        signal.alarm(0)
    try:
        guard = boundary.report() if boundary is not None else dict(status="FAIL_RETAINED")
        after = resources()
    except BaseException as exc:
        guard = dict(status="FAIL_RETAINED", error=repr(exc));after = None
    elapsed = time.monotonic() - start
    good = (code == 0 and error is None and guard["status"] == "PASS_CONTRACT_ONLY_BOUNDARY"
            and elapsed <= 120 and before["new_command_seconds"] + elapsed <= 600
            and PRIOR_SECONDS + before["new_command_seconds"] + elapsed <= 1200)
    receipt = dict(status="PASS_PURE_ONLY" if good else "FAIL_RETAINED", role=role,
        entry_sha256=entry_sha, code=code, error=error, boundary=guard, result=result,
        seconds=elapsed, maximum_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        resources_before=before, resources_after=after, native_imports=0, native_accounts=0,
        staging=0, builds=0, network=0)
    save(out / "receipt.json", receipt);print(json.dumps(receipt, sort_keys=True))
    return 0 if good else 1


def cleanup(entry_sha):
    start = time.monotonic()
    from .cleanup import host_owners
    import subprocess
    entry = load_entry(entry_sha)
    for root in SCRATCH_ROOTS:
        if not root.is_dir() or root.is_symlink() or root.resolve() != root:
            raise ValueError("exact registered scratch roots required")
        subprocess.run(["git", "check-ignore", "-q", str(root.relative_to(ROOT))], cwd=ROOT, check=True)
    checked, busy = host_owners(SCRATCH_ROOTS)
    if busy:
        raise ValueError("scratch still owned: " + str(busy))
    pins = {str(p.relative_to(ROOT)): digest(p) for p in LANE.rglob("*") if p.is_file()}
    save(LANE / "cleanup-current-pins.json", pins)
    links, special = [], []
    for root in SCRATCH_ROOTS:
        for p in root.rglob("*"):
            mode = p.lstat().st_mode
            if stat.S_ISLNK(mode):
                if not p.resolve().is_relative_to(root):
                    raise ValueError("unreviewed external scratch symlink")
                links.append(str(p.relative_to(ROOT)))
            elif stat.S_ISFIFO(mode):
                special.append(str(p.relative_to(ROOT)))
            elif not (stat.S_ISREG(mode) or stat.S_ISDIR(mode)):
                raise ValueError("unreviewed scratch special file")
    before = os.statvfs(PARENT);scratch_bytes = sum(allocated(p) for p in SCRATCH_ROOTS)
    for root in SCRATCH_ROOTS:
        shutil.rmtree(root)
    load_entry(entry_sha);verify(pins)
    after = os.statvfs(PARENT)
    save(LANE / "cleanup.json", dict(status="PASS_REGISTERED_INACTIVE_SCRATCH_CLEANUP",
        seconds=time.monotonic() - start,
        source_pins=len(entry["source_pins"]), historical_files=entry["historical_files"],
        current_evidence_files=len(pins), protected_mismatches=[], host_pids_checked=checked,
        host_pid1="systemd", busy_owners=busy, reviewed_internal_symlinks=links, reviewed_fifos=special,
        removed_paths=[str(p.relative_to(ROOT)) for p in SCRATCH_ROOTS],
        scratch_absent=all(not p.exists() for p in SCRATCH_ROOTS),
        scratch_allocated_before=scratch_bytes, before_free_bytes=before.f_bavail * before.f_frsize,
        after_free_bytes=after.f_bavail * after.f_frsize,
        observed_free_bytes_delta=(after.f_bavail - before.f_bavail) * after.f_frsize,
        terminal_resources=resources(), financial_intents_unchanged=62))
    print("PASS registered inactive scratch cleanup; preserved all source/history/artifacts/intents")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=("init", "tests", "seal", "cleanup"))
    parser.add_argument("--entry-sha256")
    args = parser.parse_args()
    if (sys.flags.optimize or not sys.dont_write_bytecode
            or os.environ.get("PYTEST_DISABLE_PLUGIN_AUTOLOAD") != "1"
            or any(os.environ.get(n) != "1" for n in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"))):
        raise ValueError("single-thread no-plugin/no-bytecode environment required")
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q121164-u07-input-only", command=sys.argv):
        if args.role == "init":
            initialize();return 0
        if args.role == "cleanup":
            return cleanup(args.entry_sha256)
        return execute(args.role, args.entry_sha256)


if __name__ == "__main__":
    raise SystemExit(main())
