"""Sparse-pinned, source-only continuation with inherited evidence verified."""
import gzip
from importlib.machinery import ModuleSpec
import json
import os
import signal
import subprocess
import sys
import time
from types import ModuleType

from . import controller_controls_source as base
from . import packet_a_source as owner
from .owner import runtime_owner

ROOT = base.ROOT
PARENT = ROOT / ".maturin/q121-16-6/attempt-001"
PRIOR = PARENT / "controller-output-bound-05"
BASE_ENTRY_SHA256 = "de224d83ffbd77b15ededbaa51331907b3ac6348ddccb92d87cdea1cc5a69690"
LANE = PARENT / "controller-error-composition-06"
SCRATCH = LANE / "scratch"
START, DEADLINE = "2026-11-14T15:46:53Z", 1794673013
TESTS = tuple("tests/q12116/test_controller_error_" + name + ".py" for name in (
    "shapes", "routes", "ingress"))
REGISTRATION = "docs/upgrades/q121-16/PACKET_B_ERROR_COMPOSITION_REGISTRATION.md"
BASE_RESOURCES = base.resources


def resources():
    row = BASE_RESOURCES()
    combined = row["retained_bytes"] + sum(base.allocated(PARENT / name) for name in (
        "controller-output-proof-02", "controller-output-proof-03", "controller-output-proof-04",
        "controller-output-bound-05"))
    if combined > 8*1024**2:
        raise RuntimeError("ERROR_COMPOSITION_COMBINED_RETAINED_GUARD")
    return row | dict(combined_retained_bytes=combined)


def inherited():
    path = PRIOR / "entry.json"
    if owner.digest(path) != BASE_ENTRY_SHA256:
        raise ValueError("inherited entry identity changed")
    entry = json.loads(path.read_bytes())
    bad = [n for n,h in entry["pins"].items()
           if not (ROOT/n).is_file() or owner.digest(ROOT/n) != h]
    if bad:
        raise ValueError("inherited source/evidence invalidation: " + repr(bad))
    return entry


def verify():
    inherited()
    entry = json.loads((LANE / "entry.json").read_bytes())
    bad = [n for n,h in entry["pins"].items()
           if not (ROOT/n).is_file() or owner.digest(ROOT/n) != h]
    if bad:
        raise ValueError("new source/evidence invalidation: " + repr(bad))
    return entry


def configure():
    base.LANE, base.SCRATCH, base.START, base.DEADLINE = LANE, SCRATCH, START, DEADLINE
    base.TESTS, base.resources = TESTS, resources
    base.configure()
    owner.verify = verify


def seal():
    if LANE.exists() or time.time() >= DEADLINE:
        raise ValueError("fresh create-only error composition seal before deadline")
    prior = inherited()
    rows = json.loads((PRIOR / "pure-nodes.json").read_bytes())["results"]
    fresh = {r["nodeid"] for r in rows if r["when"] == "call" and r["outcome"] == "passed"}
    for node in fresh:
        parts = [r for r in rows if r["nodeid"] == node]
        if len(parts) != 3 or any(r["outcome"] != "passed" for r in parts):
            raise ValueError("incomplete inherited test")
    reused = set(prior["reuse"]["reused_nodes"])
    if len(fresh) != 180 or len(reused) != 563 or fresh & reused:
        raise ValueError("743 disjoint valid inherited nodes required")
    evidence = [PRIOR / name for name in ("entry.json", "pure-nodes.json", "host-cleanup.json",
        "commands/pure/receipt.json", "commands/pure/command.log",
        "commands/architecture/receipt.json", "commands/architecture/command.log",
        "full-exact-certificates.json.gz", "certificate-summary.json")]
    for kind in ("pure", "architecture"):
        row = json.loads((PRIOR / "commands" / kind / "receipt.json").read_bytes())
        if row["returncode"] or row["guard_failure"] or row["log_sha256"] != owner.digest(
                PRIOR / "commands" / kind / "command.log"):
            raise ValueError("inherited command/log mismatch")
    if json.loads((PRIOR / "host-cleanup.json").read_bytes())["scratch_remaining_bytes"] != 0:
        raise ValueError("inherited scratch not clean")
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, REGISTRATION,
        "docs/upgrades/q121-16/PACKET_B_ERROR_COMPOSITION_PROPOSAL.md"], cwd=ROOT).decode().split("\0")
    new = {n for n in names if n and n not in prior["pins"] and (ROOT/n).is_file()}
    new.update(str(p.relative_to(ROOT)) for p in evidence)
    if any(not (ROOT/n).is_file() for n in TESTS):
        raise ValueError("registered new tests missing")
    subprocess.run(["git", "check-ignore", "-q", str(LANE.relative_to(ROOT))], cwd=ROOT, check=True)
    owner.save(LANE / "entry.json", dict(schema="quantbt.controller_error_composition.source.v1",
        started_utc=START, deadline_utc="2026-11-14T16:16:53Z", pins={n:owner.digest(ROOT/n) for n in sorted(new)},
        inherited_entry=dict(path=str((PRIOR/"entry.json").relative_to(ROOT)), sha256=BASE_ENTRY_SHA256,
            source_pins=len(prior["pins"]), verification="ALL_INHERITED_HASHES_BEFORE_AFTER_AND_CLEANUP"),
        reuse=dict(distinct_nodes=743, fresh_prior_nodes=180, inherited_prior_nodes=563,
            nodes_reference=str((PRIOR/"pure-nodes.json").relative_to(ROOT))),
        resources=resources(), tests=TESTS, limits=dict(wall_seconds=1800, command_seconds=180,
            rss_bytes=512*1024**2, combined_retained_bytes=8*1024**2, scratch_bytes=64*1024**2),
        native_import_restore_account_build_network_render_authorized=False))
    return dict(status="SEALED_ERROR_COMPOSITION_SOURCE_ONLY", new_pins=len(new), inherited_pins=1524, reused_nodes=743)


def command(kind):
    verify()
    past = [json.loads(p.read_bytes()) for p in LANE.glob("commands/*/receipt.json")]
    if any(r["returncode"] or r["guard_failure"] for r in past):
        raise RuntimeError("FAIL_RETAINED_NO_AUTOMATIC_SUCCESSOR")
    if kind == "architecture" and not (LANE/"commands/pure/receipt.json").is_file():
        raise RuntimeError("pure prerequisite missing")
    timeout = {"pure":90, "architecture":20}[kind]
    debit = 20 + sum(r["elapsed_seconds"] for r in past)
    if debit+timeout+15 > 180 or time.time()+timeout+15 >= DEADLINE:
        raise RuntimeError("ERROR_COMPOSITION_TIME_BUDGET")
    out = LANE/"commands"/kind
    out.mkdir(parents=True, exist_ok=False)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    argv = [sys.executable,"-B","-m",__spec__.name,"worker",kind]
    owner.save(out/"intent.json",dict(argv=argv,timeout_seconds=timeout,prior_debit_seconds=debit))
    env = dict(os.environ,PYTHONNOUSERSITE="1",PYTHONDONTWRITEBYTECODE="1",PYTHONPATH=str(ROOT),
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",TMPDIR=str(SCRATCH),OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1",MKL_NUM_THREADS="1",NUMBA_NUM_THREADS="1")
    for name in ("PYTEST_ADDOPTS","PYTEST_PLUGINS"):
        env.pop(name,None)
    start,peak,child,code,failure = time.monotonic(),0,None,-1,None
    try:
        with runtime_owner(ROOT/".maturin/q121-runtime-owner.lock",phase="Q121-16.6-error-source",
                           command=argv,inherit_to_child=True) as lock:
            resources()
            with (out/"command.log").open("xb") as stream:
                child = subprocess.Popen(argv,cwd=ROOT,env=env,stdout=stream,stderr=subprocess.STDOUT,
                    start_new_session=True,pass_fds=(lock["lock_fd"],))
                while child.poll() is None:
                    peak = max(peak,owner.owned_rss(os.getpid()))
                    resources()
                    if peak > 512*1024**2 or time.monotonic()-start >= timeout:
                        raise RuntimeError("ERROR_SOURCE_RSS_OR_TIME_GUARD")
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


def export():
    from .controller_bound_errors import source_error_domain
    from .controller_controls import pilot_roster
    from .controller_error_shapes import supported_certificate
    from .controller_error_routes import routes_certificate
    from .controller_error_ingress import ingress_certificate
    from .controller_error_goldens import failure
    from .controller_error_shapes import reconcile_error_packet
    from .controller_controls_output import controller_binding
    from .limited165 import packets
    roster = pilot_roster()
    domain = source_error_domain("B01",roster["B01"])
    routes,ingress = routes_certificate(domain),ingress_certificate(domain)
    certs = {name:supported_certificate(name,request,domain) for name,request in roster.items()}
    authored = {}
    for name,partial in (("early",False),("partial",True)):
        output = LANE/("authored-"+name)
        manifest = packets.write_packet(output,None,binding=controller_binding(domain.request_sha256),
            provenance=dict(kind="synthetic_test",fixture="authored_error_only"),
            exception=failure(with_partial=partial))
        packets.read_packet(output,manifest_sha256=manifest["manifest_sha256"])
        header = packets.store.get_blob(output/"blobs",manifest["payloads"]["header"],"header")
        authored[name] = dict(manifest_sha256=manifest["manifest_sha256"],
            bytes={role:ref["raw_bytes"] for role,ref in manifest["payloads"].items()},
            cold=reconcile_error_packet(json.loads(header),certs["B01"],domain),
            proof_kind="synthetic_test",financial_accounts=0)
    owner.save(LANE/"authored-failure-custody.json",authored)
    value = dict(schema="quantbt.controller_error_composition.v1",cases=certs,routes=routes,ingress=ingress,
        inherited_normal_certificates=dict(path=str((PRIOR/"full-exact-certificates.json.gz").relative_to(ROOT)),
            sha256=owner.digest(PRIOR/"full-exact-certificates.json.gz")),
        complete_output_bound=False,native_execution_authorized=False)
    raw = (json.dumps(value,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with (LANE/"error-certificates.json.gz").open("xb") as stream:
        stream.write(gzip.compress(raw,mtime=0))
    owner.save(LANE/"certificate-summary.json",dict(status="SOURCE_ERROR_COMPOSITION_REVIEW_REQUIRED",
        cases=len(certs),supported_cases_fit=sum(all(b["fits"] for b in c["branches"].values()) for c in certs.values()),
        routes=routes,ingress=ingress,complete_output_bound=False,native_execution_authorized=False,
        full_certificates_sha256=owner.digest(LANE/"error-certificates.json.gz"),raw_bytes=len(raw)))


def main():
    configure()
    action = sys.argv[1]
    if action == "worker":
        for suffix in ("viz","diagnostics","diagnostics.apf","mode5","mode5.diagnostics",
                       "mode5.dossier","optimization","metrics"):
            name = "quantbt."+suffix
            module = ModuleType(name)
            module.__path__ = [str(ROOT/"src/quantbt"/suffix.replace(".","/"))]
            module.__package__,module.__spec__ = name,ModuleSpec(name,loader=None,is_package=True)
            sys.modules[name] = module
        code = owner.worker(sys.argv[2])
        if code == 0 and sys.argv[2] == "pure":
            export()
            verify()
        return code
    if action == "cleanup":
        from . import apf166_grid_cleanup as cleanup
        cleanup.lane.configure = lambda number:configure()
        cleanup.allocated = base.allocated
        row = cleanup.cleanup(6)
        verify()
    else:
        row = seal() if action == "seal" else command(action)
    print(json.dumps(row,sort_keys=True))
    return int(bool(row.get("returncode") or row.get("guard_failure")))


if __name__ == "__main__":
    raise SystemExit(main())
