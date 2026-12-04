"""Bounded, serial local Q121 foundation commands with immutable receipts."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time

try:
    from .owner import runtime_owner
except ImportError:
    from owner import runtime_owner

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT / ".maturin/q121-03/attempt-001"
RESERVE, RSS = 5 * 1024**3, 2 * 1024**3


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pins(rust_only=False, tools_only=False):
    scope = (["tools/q121_runtime", "tests/tools/test_wfo163_study_archive.py", "tests/tools/test_wfo163_observation_compare.py", "tests/tools/test_wfo163_candidate.py", "tests/tools/test_wfo163_boundary.py", "tests/contracts/test_q121_runtime_owner.py", "tests/contracts/test_q121163_data_collection.py", "tests/contracts/test_q121163_market_facts.py", "tests/contracts/test_q121163_hybrid_facts.py", "tests/liquidity_q12109/test_observed_normalization.py"] if tools_only else
        ["rust"] if rust_only else ["rust", "src", "tests/native_event", "tests/contracts", "tests/accounting_q12104", "tests/carry_q12105", "tests/products_q12106", "tests/risk_q12107", "tests/orders_q12108", "tests/liquidity_q12109", "tests/algorithms_q12110", "tests/packages_q12111", "tests/families_q12112", "tests/apf_q12113", "tests/options", "tests/test_q12105_funding_clock.py", "tools/q121_runtime"])
    if LANE.parent.name in {"q121-13","q121-14","q121-15","q121-16","q121-16-1","q121-16-2","q121-16-3"} and not rust_only and not tools_only:
        scope += ["tests/metrics", "tests/diagnostics", "tools/check_module_architecture.py",
                  "docs/upgrades/q121-13/folder_and_frames_examples.py", "pyproject.toml", "MANIFEST.in",
                  "README.md", "LICENSE", "CHANGELOG.md"]
    if LANE.parent.name in {"q121-14","q121-15","q121-16","q121-16-1","q121-16-2","q121-16-3"} and not rust_only and not tools_only:
        scope += ["tests/apf_q12114","docs/upgrades/q121-14/public_example.py"]
    if LANE.parent.name in {"q121-15", "q121-16", "q121-16-1", "q121-16-2", "q121-16-3"} and not rust_only and not tools_only:
        scope += ["tests", "docs/upgrades/q121-15/public_example.py"]
    if LANE.parent.name in {"q121-16", "q121-16-1", "q121-16-2", "q121-16-3"} and not tools_only:
        scope += ["contracts", "tools/generate_product_contracts.py", "uv.lock"]
    if LANE.parent.name == "q121-16-3" and not rust_only and not tools_only:
        scope += ["examples/q121_public_ta.py", "examples/q121_public_carry.py",
                  "examples/_q121_carry_inputs.py", "examples/_q121_carry_policy.py"]
    if LANE.parent.name == "q121-16-3" and not rust_only:
        scope += ["docs/upgrades/q121-16-3/boundary_supplement_registration.md"]
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z",
        "--", *scope], cwd=ROOT).decode().split("\0")
    return {name: digest(ROOT / name) for name in sorted(set(names)) if name and (ROOT / name).is_file()}


def save(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def save_source_pins(path, value):
    if LANE.parent.name not in {"q121-15", "q121-16", "q121-16-1", "q121-16-2", "q121-16-3"}:
        return save(path, value)
    data = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
    store = LANE / "source-pin-sets"
    store.mkdir(exist_ok=True)
    shared = store / (hashlib.sha256(data).hexdigest() + ".json")
    if shared.exists():
        if shared.is_symlink() or shared.read_bytes() != data:
            raise ValueError("source pin content-addressed custody failed")
    else:
        with shared.open("xb") as stream:
            stream.write(data)
        shared.chmod(0o444)
    os.link(shared, path)


def descendants(pid):
    pending, found = [pid], set()
    while pending:
        current = pending.pop()
        if current in found:
            continue
        found.add(current)
        try:
            # Cargo and other threaded owners can spawn from non-leader tasks.
            # Linux exposes children per task, not only under task/<pid>.
            for task in Path(f"/proc/{current}/task").iterdir():
                try:
                    pending.extend(map(int, (task / "children").read_text().split()))
                except (FileNotFoundError, ProcessLookupError):
                    pass
        except (FileNotFoundError, ProcessLookupError):
            pass
    return found


def owned_rss(pid):
    total = 0
    for child in descendants(pid):
        try:
            rows = Path(f"/proc/{child}/status").read_text().splitlines()
            total += next((int(row.split()[1]) * 1024 for row in rows if row.startswith("VmRSS:")), 0)
        except (FileNotFoundError, ProcessLookupError):
            pass
    return total


def scratch_bytes(root):
    seen, total = set(), 0
    for directory, _folders, files in os.walk(root):
        for name in files:
            try:
                info = (Path(directory) / name).stat(follow_symlinks=False)
            except FileNotFoundError:
                continue
            identity = (info.st_dev, info.st_ino)
            if identity not in seen:
                seen.add(identity)
                total += info.st_blocks * 512
    return total


def retained_bytes(root):
    """Do not subtract separate scans of concurrently changing build scratch."""
    seen, total = set(), 0
    for directory, folders, files in os.walk(root):
        if Path(directory) == root:
            folders[:] = [name for name in folders if name != "scratch"]
        for name in files:
            try:
                info = (Path(directory) / name).stat(follow_symlinks=False)
            except FileNotFoundError:
                continue
            identity = (info.st_dev, info.st_ino)
            if identity not in seen:
                seen.add(identity)
                total += info.st_blocks * 512
    return total


def run(lock_fd):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--name", required=True)
    parser.add_argument("--phase", choices=("q121-03", "q121-04", "q121-05", "q121-06", "q121-07", "q121-08", "q121-09", "q121-10", "q121-11", "q121-12", "q121-13", "q121-14", "q121-15", "q121-16", "q121-16-1", "q121-16-2", "q121-16-3"), default="q121-03")
    parser.add_argument("--timeout", type=int, default=900)
    parser.add_argument("--candidate", action="store_true")
    parser.add_argument("--candidate-revision", type=int, choices=(1,2,3,4,5,6,7), default=1)
    parser.add_argument("--rust-only", action="store_true", help="Pin only Rust build inputs; never claim a core source certificate")
    parser.add_argument("--tools-only", action="store_true", help="Pin only the serial-owner harness and its unit tests")
    parser.add_argument("--optional-deps", action="store_true", help="Use only the RECORD-verified local Q121-16.3 sampler dependency staging")
    parser.add_argument("--study-class", choices=("carry-mode4", "carry-mode5", "ta-mode4", "ta-mode5"))
    parser.add_argument("--study-admission-revision", type=int, choices=(2, 3), default=2)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    if args.rust_only and args.tools_only:
        raise ValueError("qualification source scopes are mutually exclusive")
    if args.phase == "q121-16-1" and (args.candidate or args.rust_only):
        raise ValueError("Q121-16.1 authorizes no native build/import staging")
    if args.phase == "q121-16-3" and (
            args.candidate_revision not in {1, 2, 3, 4, 5} or (args.rust_only and args.candidate)):
        raise ValueError("Q121-16.3 admits only registered native candidates001..005")
    if args.phase=="q121-03" and args.candidate_revision>3:
        raise ValueError("candidate revision not registered for Q121-03")
    if args.phase=="q121-11" and args.candidate_revision>5:
        raise ValueError("Q121-11 revisions above5 are not registered")
    if args.phase not in {"q121-08", "q121-11", "q121-16-3"} and args.candidate_revision>4:
        raise ValueError("candidate revisions5..7 registered only for Q121-08 correctness closure")
    global LANE
    LANE = ROOT / ".maturin" / args.phase / "attempt-001"
    study = None
    if args.study_admission_revision != 2 and not args.study_class:
        raise ValueError("successor admission requires an explicit long-study class")
    if args.study_class:
        if not args.candidate or args.candidate_revision != 5 or args.tools_only or args.rust_only:
            raise ValueError("long studies require full-source candidate005 qualification")
        try:
            from .wfo163_resources import study_policy
        except ImportError:
            sys.path.insert(0, str(ROOT))
            from tools.q121_runtime.wfo163_resources import study_policy
        study = study_policy(ROOT, args.phase, args.study_class,
            admission_revision=args.study_admission_revision)
    ceiling = 900 if study is None else study["maximum_seconds"]
    if not args.name.replace("-", "").isalnum() or not 0 < args.timeout <= ceiling:
        raise ValueError("bounded command name/time required")
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        raise ValueError("explicit command required")
    if study is not None:
        try:
            from .wfo163_resources import validate_study_command
        except ImportError:
            from tools.q121_runtime.wfo163_resources import validate_study_command
        validate_study_command(command, args.study_class,
            admission_revision=args.study_admission_revision)
    LANE.mkdir(parents=True, exist_ok=True)
    free = os.statvfs(ROOT)
    if free.f_bavail * free.f_frsize < RESERVE + 4 * 1024**3 or free.f_favail < 10_000:
        raise ValueError("disk/inode admission failed")
    plan_path = ROOT / "docs/upgrades" / args.phase / "test_execution_plan.json"
    plan = json.loads(plan_path.read_text())
    limits, amendment = plan["limits"], None
    if args.phase == "q121-15":
        try:
            from .public15_resources import resource_policy
        except ImportError:
            from public15_resources import resource_policy
        limits, amendment = resource_policy(ROOT)
    output = LANE / args.name
    output.mkdir(exist_ok=False)
    source = pins(args.rust_only, args.tools_only)
    if study is not None and source != json.loads((ROOT/study["source_pins"]).read_text()):
        raise ValueError("long study source differs from final admission")
    save_source_pins(output / "source-pins.json", source)
    save(output / "entry.json", {"captured_utc": datetime.now(timezone.utc).isoformat(),
        "command": command, "plan_sha256": digest(plan_path),
        "free_bytes": free.f_bavail * free.f_frsize, "free_inodes": free.f_favail,
        "limits": limits, "resource_amendment": amendment, "study_admission": study})
    scratch = LANE / "scratch"
    (scratch / "pytest").mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, CARGO_BUILD_JOBS="1", CARGO_TARGET_DIR=str(scratch / "cargo"),
        CARGO_INCREMENTAL="0", PYO3_PYTHON="/root/bobby/pool_alpha/.venv/bin/python",
        RUST_TEST_THREADS="1",
        OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", NUMBA_NUM_THREADS="1",
        NUMEXPR_NUM_THREADS="1", JE_ARROW_MALLOC_CONF="background_thread:false",
        NUMBA_CACHE_DIR=str(scratch / "numba"), PYTHONDONTWRITEBYTECODE="1")
    env["Q121_QUALIFICATION_PHASE"] = args.phase
    if args.phase in {"q121-14", "q121-15", "q121-16", "q121-16-1", "q121-16-2", "q121-16-3"}:
        env["MPLCONFIGDIR"] = str(scratch/"pytest/matplotlib")
        env["ARROW_NUM_THREADS"] = "1"
        env["ARROW_IO_THREADS"] = "1"
    if args.phase in {"q121-10", "q121-11", "q121-12", "q121-13", "q121-14", "q121-15", "q121-16", "q121-16-1", "q121-16-2", "q121-16-3"}:
        temporary = scratch / "pytest" / "tmp"
        temporary.mkdir(parents=True, exist_ok=True)
        env["TMPDIR"] = str(temporary)
    env["HYPOTHESIS_STORAGE_DIRECTORY"] = str(scratch / "hypothesis")
    env["PYTHONPATH"] = str(ROOT / "src")
    optional_provenance = None
    if args.optional_deps:
        if args.phase != "q121-16-3":
            raise ValueError("optional dependency staging is registered only for Q121-16.3")
        optional = json.loads((LANE/"optional-deps-v1.json").read_text())
        if optional["name"] != "cmaes" or optional["version"] != "0.12.0":
            raise ValueError("unregistered optional qualification dependency")
        for name, expected in optional["members"].items():
            path = ROOT/name
            if path.is_symlink() or not path.is_file() or digest(path) != expected:
                raise ValueError("optional qualification dependency missing/changed")
        env["PYTHONPATH"] = str(ROOT/optional["target"])+os.pathsep+env["PYTHONPATH"]
        optional_provenance = dict(name=optional["name"], version=optional["version"],
            manifest_sha256=digest(LANE/"optional-deps-v1.json"), verified_members=len(optional["members"]))
    candidate_provenance = None
    if args.candidate:
        suffix = "" if args.candidate_revision == 1 else f"-v{args.candidate_revision}"
        if args.phase == "q121-16":
            selected = json.loads((LANE / "installed-wheel.json").read_text())
            for name, expected in selected["native_members"].items():
                path = scratch / "native-import" / name
                if not path.is_file() or path.is_symlink() or digest(path) != expected:
                    raise ValueError("selected native candidate missing/changed; never fall through to old installed native")
            env["QUANTBT_REPAIR_NATIVE_SHA256"] = next(value for name, value in selected["native_members"].items() if name.endswith(".so"))
        if args.phase in {"q121-16-2", "q121-16-3"}:
            selected = json.loads((LANE / f"native-candidate{suffix}.json").read_text())
            binding = selected["source_matched_reuse"]
            if not binding:
                raise ValueError("candidate lacks a passing build/source binding")
            build_path = ROOT / binding["build_receipt"]
            build = json.loads(build_path.read_text())
            source_path = build_path.parent / "source-pins.json"
            if (build["status"] != "PASS" or not build["source_unchanged"]
                    or digest(source_path) != binding["rust_source_pins_sha256"]
                    or json.loads(source_path.read_text()) != pins(rust_only=True)):
                raise ValueError("native candidate is stale for current Rust source")
            if digest(ROOT / selected["wheel"]) != selected["wheel_sha256"]:
                raise ValueError("registered native artifact changed")
            if args.phase == "q121-16-3" and args.candidate_revision in {3, 4, 5}:
                expected_role = "PROFILING_ONLY" if args.candidate_revision == 3 else "NON_PROFILING_LOCAL_CANDIDATE"
                if selected.get("build_role") != expected_role:
                    raise ValueError("native profile/default role changed")
                try:
                    from .prepare_candidate import validate_build_features
                except ImportError:
                    from prepare_candidate import validate_build_features
                validate_build_features(args.candidate_revision, build["command"])
                candidate_provenance = {"revision": args.candidate_revision, "build_role": expected_role,
                    "wheel_sha256": selected["wheel_sha256"], "build_receipt": binding["build_receipt"]}
            for name, expected in selected["files"].items():
                path = scratch / f"native-import{suffix}" / name
                if not path.is_file() or path.is_symlink() or digest(path) != expected:
                    raise ValueError("native candidate missing/changed; no installed fallback")
            env["QUANTBT_REPAIR_NATIVE_SHA256"] = next(value for name, value in selected["files"].items() if name.endswith(".so"))
        env["PYTHONPATH"] = str(scratch / f"native-import{suffix}") + os.pathsep + env["PYTHONPATH"]
    started, peak, reason = time.monotonic(), 0, None
    scratch_peak, last_scan = 0, 0.0
    extra_scratch = [Path(p) for p in plan.get("external_scratch", [])]
    with (output / "command.log").open("x") as log:
        process = subprocess.Popen(command, cwd=ROOT, env=env, start_new_session=True, stdout=log, stderr=subprocess.STDOUT, pass_fds=(lock_fd,))
        try:
            while process.poll() is None:
                peak = max(peak, owned_rss(process.pid))
                now = time.monotonic()
                if now - last_scan >= 1:
                    scratch_peak = max(scratch_peak, scratch_bytes(scratch) + sum(scratch_bytes(p) for p in extra_scratch))
                    last_scan = now
                fs = os.statvfs(ROOT)
                retained = retained_bytes(LANE) if args.phase in {"q121-16", "q121-16-1", "q121-16-2", "q121-16-3"} else 0
                if peak > RSS or now - started > args.timeout or fs.f_bavail * fs.f_frsize < RESERVE or scratch_peak > plan["limits"]["scratch_bytes"] or retained > limits["retained_bytes"]:
                    reason = "RESOURCE_GUARD"
                    break
                time.sleep(.1)
        except BaseException as error:
            reason = f"OWNER_INTERRUPTED:{type(error).__name__}"
        finally:
            if process.poll() is None:
                os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
            code = process.wait()
            scratch_peak = max(scratch_peak, scratch_bytes(scratch) + sum(scratch_bytes(p) for p in extra_scratch))
    unchanged = source == pins(args.rust_only, args.tools_only)
    result = {"schema": f"quantbt.{args.phase.replace('-', '')}.command.v1", "command": command, "exit_code": code,
        "source_unchanged": unchanged, "observed_tree_peak_rss_bytes": peak,
        "single_owner_lock": ".maturin/q121-runtime-owner.lock",
        "rust_test_threads": env["RUST_TEST_THREADS"],
        "observed_scratch_peak_bytes": scratch_peak,
        "source_scope": "TOOLS_ONLY" if args.tools_only else "RUST_ONLY" if args.rust_only else "RUST_PYTHON_TESTS_TOOLS",
        "wall_seconds": time.monotonic() - started, "stop_reason": reason,
        "log_sha256": digest(output / "command.log"), "source_pins_sha256": digest(output / "source-pins.json"),
        "child_high_water_rss_bytes": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1024,
        "status": "PASS" if code == 0 and unchanged and reason is None else "FAIL_RETAINED",
        "publication": "NOT_AUTHORIZED"}
    if candidate_provenance is not None:
        result["native_candidate"] = candidate_provenance
    if optional_provenance is not None:
        result["optional_dependency"] = optional_provenance
    if study is not None:
        result["study_admission"] = study
    save(output / "receipt.json", result)
    print(json.dumps(result, sort_keys=True))
    return 0 if result["status"] == "PASS" else 1


def main():
    phase = sys.argv[sys.argv.index("--phase") + 1] if "--phase" in sys.argv else "q121-03"
    (ROOT / ".maturin").mkdir(exist_ok=True)
    def interrupted(_signum, _frame):
        raise InterruptedError("qualification owner interrupted")
    previous = signal.signal(signal.SIGTERM, interrupted)
    try:
        with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase=phase, command=sys.argv[1:], inherit_to_child=True) as owner:
            return run(owner["lock_fd"])
    finally:
        signal.signal(signal.SIGTERM, previous)


if __name__ == "__main__":
    raise SystemExit(main())
