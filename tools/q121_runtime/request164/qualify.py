"""One serial contract-only preparation worker, with no native launcher."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import sys
import time
import traceback

from ..owner import runtime_owner

ROOT = Path(__file__).resolve().parents[3]
EVIDENCE = ROOT / ".maturin/q121-16-4/attempt-001/u04-u07-preparation-01"


def digest(p):
    return sha256(p.read_bytes()).hexdigest()


def save(p, value):
    with p.open("x") as f:
        json.dump(value, f, sort_keys=True, indent=2, allow_nan=False);f.write("\n")


def verify(pins):
    for n, h in pins.items():
        p = ROOT / n
        if p.is_symlink() or p.resolve() != p or digest(p) != h:
            raise ValueError("pinned source/evidence changed: " + n)


def resources():
    s = os.statvfs(EVIDENCE)
    allocated = lambda root, scratch=False: sum(p.stat().st_blocks * 512 for p in root.rglob("*")
        if p.is_file() and (scratch or EVIDENCE / "scratch" not in p.parents))
    phase, retained, scratch = allocated(EVIDENCE.parent), allocated(EVIDENCE), allocated(EVIDENCE / "scratch", True)
    charged = sum(json.loads(p.read_text())["seconds"] for name in (
        "cold-supplement-01", "u08-checkpoints-01", "u04-u07-preparation-01")
        for p in (EVIDENCE.parent / name).glob("commands/*/receipt.json"))
    ram = next(int(x.split()[1]) * 1024 for x in Path("/proc/meminfo").read_text().splitlines()
               if x.startswith("MemAvailable:"))
    if (s.f_bavail * s.f_frsize < 5 * 1024**3 + 32 * 1024**2 or s.f_favail < 10000
            or phase >= 128 * 1024**2 or retained >= 4 * 1024**2 or scratch > 32 * 1024**2
            or ram < 512 * 1024**2 or charged + 120 > 600):
        raise ValueError("pure preparation resource admission failed")
    return dict(phase_path_accounted_bytes=phase, incremental_retained_bytes=retained,
                scratch_bytes=scratch, prior_cold_qualification_seconds=charged,
                available_ram=ram, free_bytes=s.f_bavail * s.f_frsize, free_inodes=s.f_favail)


def artifact(entry):
    metadata = ROOT / entry["artifact"]["candidate"]
    if digest(metadata) != entry["artifact"]["candidate_sha256"]:
        raise ValueError("native candidate metadata differs")
    candidate = json.loads(metadata.read_text())
    if digest(ROOT / candidate["wheel"]) != entry["artifact"]["wheel_sha256"]:
        raise ValueError("required retained wheel bytes differ")
    build = ROOT / candidate["build_receipt"]
    receipt = json.loads(build.read_text());pins_path = build.parent / "rust-pins.json"
    if (receipt["status"] != "PASS" or receipt["source_unchanged"] is not True
            or digest(pins_path) != receipt["rust_pins_sha256"]):
        raise ValueError("exact prior build/source receipt required")
    pins = json.loads(pins_path.read_text());verify(pins)
    return dict(status="RETAINED_ARTIFACT_HASH_AND_BUILD_SOURCE_RECONCILED_ONLY",
                candidate=str(metadata.relative_to(ROOT)), candidate_sha256=digest(metadata),
                wheel=candidate["wheel"], wheel_sha256=candidate["wheel_sha256"],
                build_receipt=str(build.relative_to(ROOT)), build_receipt_sha256=digest(build),
                rust_pins=len(pins), rust_pins_sha256=digest(pins_path),
                native_imported=False, restored=False, runtime_handshake="NOT_RUN_SEPARATE_APPROVAL_REQUIRED",
                installed_pair_qualification=False, artifact_available=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entry", type=Path, required=True)
    parser.add_argument("--entry-sha256", required=True)
    parser.add_argument("--command", required=True)
    parser.add_argument("--role", choices=("tests", "seal"), required=True)
    args = parser.parse_args()
    if (sys.flags.optimize or not sys.dont_write_bytecode or os.environ.get("PYTEST_DISABLE_PLUGIN_AUTOLOAD") != "1"
            or any(os.environ.get(n) != "1" for n in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS"))):
        raise ValueError("single-thread no-plugin/no-bytecode environment required")
    if digest(args.entry) != args.entry_sha256:
        raise ValueError("immutable execution entry differs")
    entry = json.loads(args.entry.read_text());verify(entry["source_pins"])
    if (entry["native_execution_authorized"] is not False or not args.command.isascii()
            or not args.command.replace("-", "").isalnum()):
        raise ValueError("pure authority and safe create-only command required")
    with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="q121164-u04-u07-pure", command=sys.argv):
        if args.role == "seal":
            receipts = [json.loads(p.read_text()) for p in EVIDENCE.glob("commands/tests-*/receipt.json")]
            if not any(p["status"] == "PASS_PREPARATION_ONLY" and p["entry_sha256"] == args.entry_sha256 for p in receipts):
                raise ValueError("same-source pure gate required before request publication")
        before = resources();out = EVIDENCE / "commands" / args.command;out.mkdir(parents=True, exist_ok=False)
        start = time.monotonic();error = None;code = 1;boundary = None
        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2, 512 * 1024**2))
        resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
        try:
            from .boundary import RequestBoundary
            boundary = RequestBoundary(ROOT);boundary.install()
            if args.role == "tests":
                import pytest
                (EVIDENCE / "scratch").mkdir(exist_ok=True)
                code = int(pytest.main(["-q", "--noconftest", "-p", "no:cacheprovider",
                    "--basetemp=" + str(EVIDENCE / "scratch" / args.command),
                    "--junitxml=" + str(out / "junit.xml"), *entry["tests"]]))
            else:
                from .preflight import seal_cases
                report = seal_cases(out, entry["source_pins"], artifact(entry))
                save(out / "preflight.json", report);code = 0
            verify(entry["source_pins"])
        except BaseException as exc:
            error = repr(exc);traceback.print_exc()
        try:
            guard = boundary.report() if boundary is not None else {"status": "FAIL_RETAINED"}
        except BaseException as exc:
            guard = dict(status="FAIL_RETAINED", error=repr(exc))
        good = code == 0 and error is None and guard["status"] == "PASS_CONTRACT_ONLY_BOUNDARY"
        receipt = dict(status="PASS_PREPARATION_ONLY" if good else "FAIL_RETAINED", role=args.role,
            code=code, error=error, entry_sha256=args.entry_sha256, boundary=guard,
            seconds=time.monotonic() - start, maximum_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            resources_before=before, resources_after=resources(), native_calls_executed=0,
            native_imports=0, restores=0, builds=0, account_recomputations=0)
        save(out / "receipt.json", receipt);print(json.dumps(receipt, sort_keys=True))
        return 0 if good else 1


if __name__ == "__main__":
    raise SystemExit(main())
