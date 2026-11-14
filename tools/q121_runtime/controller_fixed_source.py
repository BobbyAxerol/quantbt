"""Granted fixed-profile source/cold lane; no native or account execution."""
from datetime import datetime
import gzip
import json
import os
import signal
import subprocess
import sys
import time

from . import controller_controls_source as base
from . import controller_scope_source as prior
from . import packet_a_source as owner
from .owner import runtime_owner

ROOT, PARENT = prior.ROOT, prior.PARENT
LANE = PARENT / "controller-fixed-profile-08"
SCRATCH = LANE / "scratch"
START, END = "2026-11-14T17:29:20Z", "2026-11-14T18:29:20Z"
DEADLINE = datetime.fromisoformat(END).timestamp()
TESTS = ("tests/q12116/test_controller_fixed_profile.py", "tests/q12116/test_controller_route_custody.py")
REGISTRATION = "docs/upgrades/q121-16/PACKET_B_FIXED_PROFILE_REGISTRATION.md"
PROPOSAL = "docs/upgrades/q121-16/PACKET_B_FIXED_PROFILE_OUTPUT_ADMISSION.md"
OLD_LANES = ("controller-output-proof-02", "controller-output-proof-03", "controller-output-proof-04",
    "controller-output-bound-05", "controller-error-composition-06", "controller-helper-scope-07")
BASE_RESOURCES = base.resources
ENTRY_SHA = "bd89c0da9a7cec09761f9001737bc117e8dae5475eb118c0349719a90d3d9614"


def resources():
    row = BASE_RESOURCES()
    combined = row["retained_bytes"] + sum(base.allocated(PARENT/name) for name in OLD_LANES)
    if combined > 16*1024**2:
        raise RuntimeError("FIXED_PROFILE_COMBINED_RETAINED_GUARD")
    return row | dict(combined_retained_bytes=combined)


def verify():
    prior.verify()
    entry = json.loads((LANE/"entry.json").read_bytes())
    for name, digest in entry["pins"].items():
        path = ROOT/name
        if not path.is_file() or path.is_symlink() or owner.digest(path) != digest:
            raise ValueError("fixed-profile sealed source/evidence invalidation: " + name)
    return entry


def configure():
    base.LANE, base.SCRATCH, base.START, base.DEADLINE = LANE, SCRATCH, START, DEADLINE
    base.TESTS, base.resources = TESTS, resources
    base.configure()
    owner.verify = verify


def seal():
    if LANE.exists() or time.time()+480 >= DEADLINE:
        raise ValueError("fresh fixed-profile seal and full forecast required")
    previous = prior.verify()
    if owner.digest(prior.LANE/"entry.json") != ENTRY_SHA:
        raise ValueError("exact predecessor07 entry required")
    for kind in ("collect", "pure", "export", "architecture"):
        row = json.loads((prior.LANE/"commands"/kind/"receipt.json").read_bytes())
        if row["returncode"] or row["guard_failure"] or row["log_sha256"] != owner.digest(
                prior.LANE/"commands"/kind/"command.log"):
            raise ValueError("predecessor qualification/log not valid")
    stages = json.loads((prior.LANE/"pure-nodes.json").read_bytes())["results"]
    nodes = sorted({r["nodeid"] for r in stages})
    if len(nodes) != 30 or any(len([r for r in stages if r["nodeid"] == node]) != 3
            for node in nodes) or any(r["outcome"] != "passed" for r in stages):
        raise ValueError("complete30 predecessor nodes required")
    if previous["reuse"]["total_reused_count"] != 772:
        raise ValueError("exact prior772 reuse lineage required")
    before = resources()
    if before["combined_retained_bytes"]+8*1024**2 > 16*1024**2:
        raise ValueError("full8MiB new retained forecast does not fit")
    subprocess.run(["git", "check-ignore", "-q", str(LANE.relative_to(ROOT))], cwd=ROOT, check=True)
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "tools/q121_runtime/controller_fixed_profile.py", "tools/q121_runtime/controller_route_custody.py",
        "tools/q121_runtime/controller_fixed_source.py", *TESTS, REGISTRATION, PROPOSAL,
        "docs/upgrades/q121-16/packet_b_error_route_reconciliation.json"], cwd=ROOT).decode().split("\0")
    paths = {n for n in names if n}
    paths.update(str(p.relative_to(ROOT)) for p in prior.LANE.rglob("*") if p.is_file())
    if any(not (ROOT/n).is_file() for n in (*TESTS, REGISTRATION, PROPOSAL)):
        raise ValueError("required fixed-profile registration/test absent")
    owner.save(LANE/"entry.json", dict(schema="quantbt.fixed_profile_source.v1",
        started_utc=START, deadline_utc=END, baseline="7021a23", predecessor_entry_sha256=ENTRY_SHA,
        pins={n:owner.digest(ROOT/n) for n in sorted(paths)},
        inherited_verifier="controller_scope_source.verify; controller_error_source.inherited",
        reused_valid_nodes=802, reused_nodes_not_rerun=True, predecessor_fresh_nodes=nodes,
        tests=TESTS, expected_fresh_nodes=62, resources=before,
        limits=dict(command_seconds=600, metadata_allowance_seconds=45, command_max_seconds=180,
            rss_bytes=512*1024**2, scratch_bytes=64*1024**2, retained_bytes=8*1024**2,
            combined_retained_bytes=16*1024**2),
        cleanup_inventory=[str(SCRATCH.relative_to(ROOT))],
        source_profile_may_remain_held=True, native_execution_authorized=False))
    verify()
    return dict(status="SEALED_FIXED_PROFILE_SOURCE_ONLY", pins=len(paths), reused_valid_nodes=802)


def export():
    from .controller_fixed_profile import profile
    from .controller_route_custody import source_limitations
    from .controller_controls import pilot_roster
    from .controller_output_inventory import digest
    cert_path = prior.LANE/"error-certificates.json.gz"
    previous = json.loads(gzip.decompress(cert_path.read_bytes()))
    cases, census = {}, None
    for case_id, envelope in pilot_roster().items():
        value = profile(case_id, envelope)
        references = value.pop("converter_references")
        if census is None:
            census = references
        elif references != census:
            raise ValueError("same pinned source must have same caller census")
        saved = previous["cases"][case_id]
        if value["request_sha256"] != saved["proof"]["request_sha256"]:
            raise ValueError("case-to-saved-proof binding changed")
        value["retained_supported_error_bounds"] = saved["branches"]
        cases[case_id] = value
    output = dict(schema="quantbt.fixed_profile_source_result.v1", cases=cases,
        converter_references=census, custody=source_limitations(),
        predecessor_certificate_sha256=digest(cert_path),
        reused_source_fields=dict(source_authenticated=previous["routes"]["source_authenticated"],
            payload_field_sites=previous["routes"]["site_count"],
            finite_field_arguments_closed=previous["routes"]["finite_field_arguments_closed"]),
        complete_output_bound=False, native_execution_authorized=False, financial_accounts=0)
    raw = (json.dumps(output,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with (LANE/"fixed-profile-certificates.json.gz").open("xb") as stream:
        stream.write(gzip.compress(raw,mtime=0))
    if gzip.decompress((LANE/"fixed-profile-certificates.json.gz").read_bytes()) != raw:
        raise ValueError("lossless certificate readback")
    owner.save(LANE/"certificate-summary.json", dict(status="FIXED_INPUT_AND_CUSTODY_QUALIFIED_FULL_PROOF_HELD",
        cases=11, exclusions_per_case=15, active_rust_witnesses_per_case=22,
        python_getter_sites_per_case=10, converter_references=len(census),
        raw_bytes=len(raw), compressed_bytes=(LANE/"fixed-profile-certificates.json.gz").stat().st_size,
        certificate_sha256=digest(LANE/"fixed-profile-certificates.json.gz"),
        complete_output_bound=False, native_execution_authorized=False, custody=source_limitations()))


def worker(kind):
    verify()
    prior.bootstrap()
    if kind in ("pure", "architecture"):
        return owner.worker(kind)
    boundary = owner.NoNative()
    sys.meta_path.insert(0, boundary)
    sys.addaudithook(owner.no_runtime_io)
    if kind == "collect":
        import pytest
        class Collection:
            def pytest_collection_finish(self, session):
                self.nodes = [item.nodeid for item in session.items]
        collection = Collection()
        code = pytest.main(["-q", "--collect-only", "--noconftest", "-p", "no:cacheprovider", *TESTS],
            plugins=[collection])
        nodes = getattr(collection,"nodes",[])
        owner.save(LANE/"collection.json",dict(exitstatus=int(code),nodes=nodes))
        if code or len(nodes) != 62 or len(set(nodes)) != len(nodes):
            raise ValueError("exact62 source/cold nodes required")
    else:
        export()
        code = 0
    if boundary.denied or owner.IO_DENIALS:
        raise RuntimeError("FIXED_PROFILE_NO_NATIVE_IO_BOUNDARY")
    verify()
    return int(code)


def command(kind):
    verify()
    past = {p.parent.name:json.loads(p.read_bytes()) for p in LANE.glob("commands/*/receipt.json")}
    if any(r["returncode"] or r["guard_failure"] for r in past.values()):
        raise RuntimeError("FAIL_RETAINED_NO_AUTOMATIC_RETRY")
    prerequisite = {"pure":"collect", "export":"pure", "architecture":"export"}.get(kind)
    if prerequisite and prerequisite not in past:
        raise ValueError("fixed-profile prerequisite missing")
    timeout = {"collect":20, "pure":180, "export":180, "architecture":30}[kind]
    debit = 45+sum(r["elapsed_seconds"] for r in past.values())
    if debit+timeout+30 > 600 or time.time()+timeout+30 >= DEADLINE:
        raise RuntimeError("FIXED_PROFILE_TIME_BUDGET")
    out = LANE/"commands"/kind
    out.mkdir(parents=True,exist_ok=False)
    SCRATCH.mkdir(parents=True,exist_ok=True)
    argv = [sys.executable,"-B","-m",__spec__.name,"worker",kind]
    owner.save(out/"intent.json",dict(argv=argv,timeout_seconds=timeout,prior_debit_seconds=debit))
    env = dict(os.environ,PYTHONNOUSERSITE="1",PYTHONDONTWRITEBYTECODE="1",PYTHONPATH=str(ROOT),
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",TMPDIR=str(SCRATCH),OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMBA_NUM_THREADS="1")
    for name in ("PYTEST_ADDOPTS","PYTEST_PLUGINS"):
        env.pop(name,None)
    start,peak,child,code,failure = time.monotonic(),0,None,-1,None
    try:
        with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock",phase="Q121-16.6-fixed-profile",
                           command=argv,inherit_to_child=True) as lock:
            resources()
            with (out/"command.log").open("xb") as stream:
                child = subprocess.Popen(argv,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,
                    start_new_session=True,pass_fds=(lock["lock_fd"],))
                while child.poll() is None:
                    peak = max(peak,owner.owned_rss(os.getpid()))
                    resources()
                    if peak > 512*1024**2 or time.monotonic()-start >= timeout or time.time() >= DEADLINE:
                        raise RuntimeError("FIXED_PROFILE_RSS_OR_TIME_GUARD")
                    time.sleep(.05)
                code = child.wait()
            verify()
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        if child is not None:
            if child.poll() is None:
                os.killpg(child.pid,signal.SIGKILL)
            code = child.wait()
    row = dict(returncode=code,guard_failure=failure,elapsed_seconds=time.monotonic()-start,
        peak_owned_rss_bytes=peak,prior_debit_seconds=debit,native_imports=0,financial_accounts=0,
        log_sha256=owner.digest(out/"command.log") if (out/"command.log").is_file() else None)
    owner.save(out/"receipt.json",row)
    return row


def main():
    configure()
    action = sys.argv[1]
    if action == "worker":
        return worker(sys.argv[2])
    if action == "cleanup":
        from . import apf166_grid_cleanup as cleanup
        cleanup.lane.configure = lambda number:configure()
        cleanup.allocated = base.allocated
        row = cleanup.cleanup(8)
        verify()
    else:
        row = seal() if action == "seal" else command(action)
    print(json.dumps(row,sort_keys=True))
    return int(bool(row.get("returncode") or row.get("guard_failure")))


if __name__ == "__main__":
    raise SystemExit(main())
