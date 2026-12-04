"""Finite, save-first source preparation; explicitly no native/runtime grant."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import signal
import subprocess
import sys
import time
from types import ModuleType

from .. import qualify as q
from ..owner import runtime_owner
from ..packet_a_source import NoNative, no_runtime_io, IO_DENIALS
from .requests import ROOT

ORIGINAL_LANE = ROOT/".maturin/q121-16-5/attempt-001/packet-a-public-preparation-01"
GENERATION = os.environ.get("Q121_PACKET_PUBLIC_ROUND", "original")
if GENERATION not in {"original", "source-review", "variable-successor"}:
    raise ValueError("unregistered Packet A source round")
LANE = ORIGINAL_LANE.with_name("packet-a-public-preparation-"+
    {"original": "01", "source-review": "02", "variable-successor": "03"}[GENERATION])
SCRATCH = LANE/"scratch"
START = 1794609913  # 13November22:45:13UTC; new source-only authorization.
DEADLINE = START+3600
TESTS = tuple("tests/tools/test_packet_public_"+name+".py" for name in ("requests", "frontiers", "codec"))
if GENERATION != "original":
    TESTS += ("tests/tools/test_packet_public_review.py",)


def all_lanes():
    count = {"original": 1, "source-review": 2, "variable-successor": 3}[GENERATION]
    return tuple(ORIGINAL_LANE.with_name(f"packet-a-public-preparation-{i:02d}") for i in range(1, count+1))


def receipts():
    return [json.loads(path.read_bytes()) for lane in all_lanes() for path in lane.glob("commands/*/receipt.json")]


def recovery_manifest():
    if GENERATION != "variable-successor":
        return dict(reused=[], failed_node=None)
    parent = all_lanes()[1]
    before = json.loads((parent/"successor-source-before.json").read_bytes())
    name = "tools/q121_runtime/packet_public/frontiers.py"
    wanted = before[name]["utf8"].replace("commitment, pending, terminal = child",
        "commitment, child_pending, terminal = child").replace("and pending == (None if order[4]",
        "and child_pending == (None if order[4]")
    if (ROOT/name).read_text() != wanted:
        raise ValueError("variable successor allows exactly the approved local-name delta")
    reports = [json.loads(p.read_bytes()) for p in sorted((parent/"commands/pure/nodes").glob("*.json"))]
    passed = [r["nodeid"] for r in reports if r["when"] == "call" and r["outcome"] == "passed"]
    failed = [r["nodeid"] for r in reports if r["outcome"] == "failed"]
    expected = "tests/tools/test_packet_public_frontiers.py::test_independent_authored_literal_boundaries[G01]"
    if len(passed) != 34 or len(set(passed)) != 34 or failed != [expected]:
        raise ValueError("exact 34PASS/oneFAIL parent roster required")
    pins = json.loads((parent/"entry.json").read_bytes())["pins"]
    dependencies = [p for p in pins if p.startswith("src/") or p in {
        "tools/q121_runtime/packet_public/requests.py", "tools/q121_runtime/packet_public/ownership.py",
        "tools/q121_runtime/packet_public/roster.py", "tests/tools/test_packet_public_requests.py"}]
    for p in dependencies:
        if q.digest(ROOT/p) != pins[p]:
            raise ValueError("reused input node dependency changed: "+p)
    return dict(reused=passed, failed_node=expected, dependency_pins={p: pins[p] for p in dependencies})


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    q.save(path, value)


def resources(*, full=False):
    disk = os.statvfs(ROOT)
    free = disk.f_bavail*disk.f_frsize
    ram = next(int(row.split()[1])*1024 for row in Path("/proc/meminfo").read_text().splitlines()
               if row.startswith("MemAvailable:"))
    retained = sum(q.retained_bytes(lane) for lane in all_lanes())
    scratch = sum(q.scratch_bytes(lane/"scratch") for lane in all_lanes())
    nonraw = None
    if full:
        phase = LANE.parent
        nonraw = q.retained_bytes(phase)-q.scratch_bytes(phase/"one-day-source-01/archives")
        if nonraw > 96*1024**2:
            raise ValueError("Packet A whole-phase nonraw retained gate")
    if (time.time() >= DEADLINE or free < 5*1024**3+72*1024**2
            or disk.f_favail < 10000 or ram < 512*1024**2
            or retained > 8*1024**2 or scratch > 64*1024**2):
        raise ValueError("Packet A public preparation resource/deadline gate")
    return dict(free_bytes=free, free_inodes=disk.f_favail, ram_available_bytes=ram,
                retained_bytes=retained, scratch_bytes=scratch, phase_nonraw_bytes=nonraw)


def verify():
    value = json.loads((LANE/"entry.json").read_bytes())
    for name, expected in value["pins"].items():
        if q.digest(ROOT/name) != expected:
            raise ValueError("Packet A preparation source changed: "+name)
    return value


def seal():
    from .roster import verify_artifact_source
    if LANE.exists():
        raise ValueError("preparation lane already exists")
    subprocess.run(["git", "check-ignore", "-q", str(LANE.relative_to(ROOT))], cwd=ROOT, check=True)
    authority = verify_artifact_source()
    prior = json.loads((ROOT/".maturin/q121-16-5/attempt-001/packet-a-native-qualification-02/seal.json").read_bytes())
    pins = dict(prior["pins"])
    if GENERATION != "original":
        if GENERATION == "source-review" and any(row["returncode"] or row["guard_failure"] for row in receipts()):
            raise ValueError("source review is not authority to retry a failed command")
        for parent in all_lanes()[:-1]:
            for path in parent.rglob("*"):
                if path.is_file() and not path.is_relative_to(parent/"scratch"):
                    pins[str(path.relative_to(ROOT))] = q.digest(path)
    recovery = recovery_manifest()
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "tools/q121_runtime/packet_public", *TESTS,
        "docs/upgrades/q121-16-5/PACKET_A_PUBLIC_PREPARATION_REGISTRATION.md",
        "docs/upgrades/q121-16-5/PACKET_A_PUBLIC_SOURCE_REVIEW_REGISTRATION.md",
        "docs/upgrades/q121-16-5/PACKET_A_PUBLIC_VARIABLE_SUCCESSOR_REGISTRATION.md"], cwd=ROOT).decode().split("\0")
    for name in filter(None, names):
        pins[name] = q.digest(ROOT/name)
    LANE.mkdir()
    save(LANE/"entry.json", dict(schema="quantbt.packet_a.public_preparation.v1", pins=pins,
        authority=authority, started_at=START, deadline=DEADLINE,
        source_only=True, python_financial_calls_authorized=0, native_imports_authorized=0,
        limits=dict(command_seconds=600, per_command=180, rss_bytes=512*1024**2,
                    retained_bytes=8*1024**2, scratch_bytes=64*1024**2),
        generation=GENERATION, prior_costs=receipts(), recovery=recovery,
        scratch_inventory=[str((lane/"scratch").relative_to(ROOT)) for lane in all_lanes()],
        resources=resources(full=True), tests=TESTS))
    return dict(status="SEALED_SOURCE_ONLY", source_pins=len(pins), deadline=DEADLINE)


def worker(kind):
    verify()
    blocked = NoNative()
    sys.meta_path.insert(0, blocked)
    sys.addaudithook(no_runtime_io)
    for name, relative in (("quantbt", ""), ("quantbt.core", "core"),
                           ("quantbt.contracts", "contracts"), ("quantbt.backends", "backends")):
        package = ModuleType(name)
        package.__path__ = [str(ROOT/"src/quantbt"/relative)]
        sys.modules[name] = package
    if kind == "architecture":
        sys.argv = [str(ROOT/"tools/check_module_architecture.py")]
        runpy.run_path(sys.argv[0], run_name="__main__")
        return 0
    if kind == "admission":
        from .requests import manifest, build, CASES
        from .roster import inventory
        from .output import declaration
        save(LANE/"request-manifest.json", manifest())
        save(LANE/"successor-roster.json", inventory())
        save(LANE/"output-declarations.json", {case: declaration(build(case)).report() for case in CASES})
        return 0
    if kind != "pure":
        raise ValueError("source-only worker kind")
    import pytest
    out = LANE/"commands/pure"
    class Capture:
        @pytest.fixture
        def tmp_path(self, request, tmp_path_factory):
            return tmp_path_factory.mktemp(hashlib.sha256(request.node.nodeid.encode()).hexdigest()[:24], numbered=False)
        def pytest_collection_modifyitems(self, items):
            save(out/"collected.json", [item.nodeid for item in items])
        def pytest_runtest_logreport(self, report):
            save(out/"nodes"/f"{time.time_ns()}.json", dict(nodeid=report.nodeid,
                when=report.when, outcome=report.outcome, duration=report.duration))
    skip = verify()["recovery"]["reused"]
    status = int(pytest.main(["-q", "-x", "--noconftest", "-p", "no:cacheprovider", "-o", "addopts=",
        "--basetemp", str(SCRATCH/"pytest"), "--junitxml", str(out/"junit.xml"),
        *[arg for node in skip for arg in ("--deselect", node)], *TESTS], plugins=[Capture()]))
    if blocked.denied or IO_DENIALS:
        save(out/"boundary-denials.json", dict(imports=blocked.denied, io=IO_DENIALS))
        return 1
    return status


def command(kind):
    if kind not in {"pure", "admission", "architecture"}:
        raise ValueError("unregistered preparation command")
    verify()
    prior = receipts()
    debit = 60+sum(row["seconds"] for row in prior)
    current_receipts = [json.loads(p.read_bytes()) for p in LANE.glob("commands/*/receipt.json")]
    failures = current_receipts if GENERATION == "variable-successor" else prior
    if any(row["returncode"] or row["guard_failure"] for row in failures):
        raise ValueError("failure retained; recovery needs owner approval")
    if kind != "pure" and not (LANE/"commands/pure/receipt.json").is_file():
        raise ValueError("pure qualification required")
    if debit+180 > 600 or time.time()+210 >= DEADLINE:
        raise ValueError("source-only preparation time admission")
    out = LANE/"commands"/kind
    out.mkdir(parents=True, exist_ok=False)
    SCRATCH.mkdir(exist_ok=True)
    argv = [sys.executable, "-B", "-m", __spec__.name, "worker", kind]
    save(out/"intent.json", dict(argv=argv, native_financial_calls=0, prior_debit_seconds=debit))
    env = dict(os.environ, PYTHONPATH=str(ROOT), PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1",
        MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1", TMPDIR=str(SCRATCH))
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(key, None)
    start, peak, failure, child, code = time.monotonic(), 0, None, None, -1
    try:
        with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock", phase="Packet-A-public-preparation",
                           command=argv, inherit_to_child=True) as owner:
            resources(full=True)
            with (out/"command.log").open("xb") as log:
                child = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                    start_new_session=True, pass_fds=(owner["lock_fd"],))
                while child.poll() is None:
                    peak = max(peak, q.owned_rss(os.getpid()))
                    resources()
                    if peak > 512*1024**2 or time.monotonic()-start >= 180:
                        raise ValueError("preparation RSS/time guard")
                    time.sleep(.1)
                code = child.wait()
            verify()
            resources(full=True)
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGTERM)
            try:
                child.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
    receipt = dict(status="PASS" if code == 0 and failure is None else "FAIL_RETAINED",
        returncode=code, guard_failure=failure, seconds=time.monotonic()-start,
        peak_owned_rss_bytes=peak, native_imports=0, financial_calls=0)
    save(out/"receipt.json", receipt)
    return receipt


def cleanup():
    from ..cleanup import host_owners
    import io
    import tarfile
    entry = verify()
    roots = [lane/"scratch" for lane in all_lanes()]
    for root in roots:
        if root.resolve() != root or root.is_symlink() or any(p.is_symlink() for p in root.rglob("*")):
            raise ValueError("unreviewed scratch symlink")
    # Preserve every synthetic packet and fixture byte before deleting scratch.
    custody = {}
    for lane, root in zip(all_lanes(), roots, strict=True):
        files = {str(p.relative_to(root)): q.digest(p) for p in root.rglob("*") if p.is_file()}
        archive = lane/"synthetic-scratch-custody.tar.gz"
        if archive.exists():
            if lane == LANE or root.exists():
                raise ValueError("scratch custody already exists")
            custody[str(archive.relative_to(ROOT))] = dict(sha256=q.digest(archive),
                files=None, reused_already_cleaned=True)
            continue
        with tarfile.open(archive, "w:gz", dereference=False) as tar:
            for name in sorted(files):
                tar.add(root/name, arcname=name, recursive=False)
        with tarfile.open(archive, "r:gz") as tar:
            got = {member.name: hashlib.sha256(tar.extractfile(member).read()).hexdigest()
                   for member in tar.getmembers() if member.isfile()}
        if got != files:
            raise ValueError("lossless scratch custody mismatch")
        custody[str(archive.relative_to(ROOT))] = dict(sha256=q.digest(archive), files=len(files))
    protected = dict(entry["pins"])
    protected.update({str(p.relative_to(ROOT)): q.digest(p) for lane in all_lanes() for p in lane.rglob("*")
                      if p.is_file() and not p.is_relative_to(lane/"scratch")})
    with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock", phase="Packet-A-public-preparation-cleanup",
                       command="registered synthetic scratch cleanup"):
        checked, busy = host_owners(roots)
        if busy:
            raise ValueError("active host scratch owners")
        before, amount = resources(full=True), sum(q.scratch_bytes(root) for root in roots)
        for root in roots:
            if root.exists():
                shutil.rmtree(root)
        for name, expected in protected.items():
            if q.digest(ROOT/name) != expected:
                raise ValueError("protected bytes changed")
        after = resources(full=True)
    value = dict(status="PASS_HOST_CLEANUP", host_pids_checked=checked,
        protected_files=len(protected), removed_allocated_bytes=amount,
        before=before, after=after, observed_free_delta=after["free_bytes"]-before["free_bytes"],
        scratch_remaining_bytes=sum(q.scratch_bytes(root) for root in roots),
        synthetic_scratch_custody=custody, source_artifacts_evidence_preserved=True)
    save(LANE/"cleanup.json", value)
    return value


if __name__ == "__main__":
    kind = sys.argv[1]
    result = (worker(sys.argv[2]) if kind == "worker" else seal() if kind == "seal"
              else cleanup() if kind == "cleanup" else command(kind))
    if type(result) is dict:
        print(json.dumps(result, sort_keys=True))
    else:
        raise SystemExit(result)
