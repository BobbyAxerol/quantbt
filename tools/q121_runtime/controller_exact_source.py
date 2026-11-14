"""Fresh bounded source-only derivation; complete error closure is not implied."""
import gzip
import json
import os
import signal
import subprocess
import sys
import time

from . import controller_output_source as proof
from . import packet_a_source as owner
from .owner import runtime_owner

ROOT = proof.ROOT
PARENT = ROOT / ".maturin/q121-16-6/attempt-001"
PRIOR = PARENT / "controller-output-proof-04"
LANE = PARENT / "controller-output-bound-05"
SCRATCH = LANE / "scratch"
START, DEADLINE = "2026-11-14T15:09:43Z", 1794670783
TESTS = tuple("tests/q12116/test_controller_" + name + ".py" for name in (
    "bound_counts", "bound_history", "bound_errors", "exact_output"))
REGISTRATION = "docs/upgrades/q121-16/PACKET_B_EXACT_BOUND_REGISTRATION.md"
BASE_RESOURCES = proof.base.resources


def resources():
    row = BASE_RESOURCES()
    combined = row["retained_bytes"] + sum(proof.base.allocated(PARENT / name) for name in (
        "controller-output-proof-02", "controller-output-proof-03", "controller-output-proof-04"))
    if combined > 8 * 1024**2:
        raise RuntimeError("EXACT_BOUND_COMBINED_RETAINED_GUARD")
    return row | dict(combined_retained_bytes=combined)


def configure():
    proof.LANE, proof.SCRATCH, proof.START, proof.DEADLINE = LANE, SCRATCH, START, DEADLINE
    proof.TESTS, proof.base.resources = TESTS, resources
    proof.configure()


def reuse_proof():
    old = json.loads((PRIOR / "entry.json").read_bytes())
    changed = [n for n, h in old["pins"].items()
               if not (ROOT / n).is_file() or owner.digest(ROOT / n) != h]
    if changed:
        raise ValueError("prior563PASS invalidation: " + repr(changed))
    rows = json.loads((PRIOR / "pure-nodes.json").read_bytes())["results"]
    fresh = {r["nodeid"] for r in rows if r["when"] == "call" and r["outcome"] == "passed"}
    for node in fresh:
        stages = [r for r in rows if r["nodeid"] == node]
        if len(stages) != 3 or any(r["outcome"] != "passed" for r in stages):
            raise ValueError("incomplete prior node")
    reused = set(old["reuse"]["reused_nodes"])
    if len(fresh) != 38 or len(reused) != 525 or fresh & reused:
        raise ValueError("exact563 disjoint PASS witness required")
    for kind in ("pure", "architecture"):
        receipt = json.loads((PRIOR / "commands" / kind / "receipt.json").read_bytes())
        if receipt["returncode"] or receipt["guard_failure"] or owner.digest(
                PRIOR / "commands" / kind / "command.log") != receipt["log_sha256"]:
            raise ValueError("prior command/log mismatch")
    cleanup = json.loads((PRIOR / "host-cleanup.json").read_bytes())
    if cleanup["scratch_remaining_bytes"] != 0:
        raise ValueError("prior scratch not clean")
    return dict(reused_nodes=sorted(fresh | reused), prior_entry_sha256=owner.digest(PRIOR / "entry.json"),
        unchanged_prior_pins=len(old["pins"]), original_failures_retained=True,
        historical_charged_seconds=123.625704336)


def seal():
    if LANE.exists() or time.time() >= DEADLINE:
        raise ValueError("fresh create-only seal before hard deadline required")
    reuse = reuse_proof()
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", REGISTRATION,
        "docs/upgrades/q121-16/PACKET_B_EXACT_BOUND_DERIVATION_PROPOSAL.md"], cwd=ROOT).decode().split("\0")
    evidence = [str(p.relative_to(ROOT)) for p in PRIOR.rglob("*") if p.is_file()]
    paths = sorted({n for n in (*names, *proof.base.PROTECTED, *evidence) if n and (ROOT / n).is_file()})
    subprocess.run(["git", "check-ignore", "-q", str(LANE.relative_to(ROOT))], cwd=ROOT, check=True)
    owner.save(LANE / "entry.json", dict(schema="quantbt.controller_exact_bound.source.v1",
        started_utc=START, deadline_utc="2026-11-14T15:39:43Z", reuse=reuse,
        pins={n: owner.digest(ROOT / n) for n in paths}, tests=TESTS, resources=resources(),
        limits=dict(command_seconds=180, wall_seconds=1800, rss_bytes=512*1024**2,
            combined_retained_bytes=8*1024**2, scratch_bytes=64*1024**2),
        native_import_restore_account_build_network_render_authorized=False))
    return dict(status="SEALED_EXACT_SOURCE_ONLY", pins=len(paths), reused_nodes=563)


def command(kind):
    owner.verify()
    past = [json.loads(p.read_bytes()) for p in LANE.glob("commands/*/receipt.json")]
    if any(r["returncode"] or r["guard_failure"] for r in past):
        raise RuntimeError("FAIL_RETAINED_NO_AUTOMATIC_SUCCESSOR")
    if kind == "architecture" and not (LANE / "commands/pure/receipt.json").is_file():
        raise RuntimeError("pure prerequisite missing")
    timeout = {"pure":90, "architecture":20}[kind]
    debit = 20 + sum(r["elapsed_seconds"] for r in past)
    if debit + timeout + 15 > 180 or time.time() + timeout + 15 >= DEADLINE:
        raise RuntimeError("EXACT_SOURCE_TIME_BUDGET")
    out = LANE / "commands" / kind
    out.mkdir(parents=True, exist_ok=False)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    argv = [sys.executable, "-B", "-m", __spec__.name, "worker", kind]
    owner.save(out / "intent.json", dict(argv=argv, timeout_seconds=timeout, prior_debit_seconds=debit))
    env = dict(os.environ, PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(ROOT),
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", TMPDIR=str(SCRATCH), OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(key, None)
    start, peak, child, code, failure = time.monotonic(), 0, None, -1, None
    try:
        with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-16.6-exact-bound",
                           command=argv, inherit_to_child=True) as lock:
            resources()
            with (out / "command.log").open("xb") as stream:
                child = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                    start_new_session=True, pass_fds=(lock["lock_fd"],))
                while child.poll() is None:
                    peak = max(peak, owner.owned_rss(os.getpid()))
                    resources()
                    if peak > 512*1024**2 or time.monotonic()-start >= timeout:
                        raise RuntimeError("EXACT_SOURCE_RSS_OR_TIME_GUARD")
                    time.sleep(.05)
                code = child.wait()
            owner.verify()
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        if child is not None:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGKILL)
            code = child.wait()
    result = dict(returncode=code, guard_failure=failure, elapsed_seconds=time.monotonic()-start,
        peak_owned_rss_bytes=peak, prior_debit_seconds=debit, native_imports=0, financial_accounts=0,
        log_sha256=owner.digest(out / "command.log") if (out / "command.log").is_file() else None)
    owner.save(out / "receipt.json", result)
    return result


def export():
    from .controller_controls import pilot_roster
    from .controller_exact_output import certificate
    from .controller_output_inventory import inventory
    certs = {name:certificate(name,request) for name,request in pilot_roster().items()}
    raw = (json.dumps(certs,sort_keys=True,indent=2,allow_nan=False)+"\n").encode()
    with (LANE / "full-exact-certificates.json.gz").open("xb") as stream:
        stream.write(gzip.compress(raw,mtime=0))
    owner.save(LANE / "inventory.json",inventory())
    owner.save(LANE / "certificate-summary.json",dict(status="ERROR_CLOSURE_HELD", requests=len(certs),
        source_normal_fits=sum(c["normal_source_bound"] for c in certs.values()), raw_bytes=len(raw),
        full_certificate_sha256=owner.digest(LANE / "full-exact-certificates.json.gz"),
        native_execution_authorized=False, reports={n:{k:c[k] for k in (
            "status","normal_source_bound","normal_wire","normal_manifest","unresolved")} for n,c in certs.items()}))


def main():
    configure()
    action = sys.argv[1]
    if action == "worker":
        code = proof.base.main()
        if code == 0 and sys.argv[2] == "pure":
            export()
            owner.verify()
        return code
    if action == "cleanup":
        from . import apf166_grid_cleanup as cleanup
        cleanup.lane.configure = lambda number:configure()
        cleanup.allocated = proof.base.allocated
        result = cleanup.cleanup(5)
    else:
        result = seal() if action == "seal" else command(action)
    print(json.dumps(result,sort_keys=True))
    return int(bool(result.get("returncode") or result.get("guard_failure")))


if __name__ == "__main__":
    raise SystemExit(main())
