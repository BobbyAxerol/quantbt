"""Two owner-approved cold fixture repairs; no financial execution."""
import ast
import hashlib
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
PRIOR = ROOT / ".maturin/q121-16-6/attempt-001/controller-output-proof-02"
LANE, SCRATCH = PRIOR.with_name("controller-output-proof-03"), PRIOR.with_name("controller-output-proof-03") / "scratch"
START, DEADLINE = "2026-11-14T14:50:17Z", 1794669017
TEST = "tests/q12116/test_controller_output_reports.py"
REGISTRATION = "docs/upgrades/q121-16/PACKET_B_OUTPUT_RECOVERY_REGISTRATION.md"
CHANGED = {"test_metadata_rejects_optional_order_report_branches",
           "test_same_summary_endpoint_projection_and_authored_full_packet_roundtrip"}
BASE_RESOURCES = proof.base.resources


def resources():
    row = BASE_RESOURCES()
    combined = row["retained_bytes"] + proof.base.allocated(PRIOR)
    if combined > 8 * 1024**2 or proof.base.allocated(PRIOR / "scratch"):
        raise RuntimeError("RECOVERY_COMBINED_RETAINED_OR_OLD_SCRATCH_GUARD")
    return row | dict(combined_retained_bytes=combined)


def configure():
    proof.LANE, proof.SCRATCH, proof.START, proof.DEADLINE = LANE, SCRATCH, START, DEADLINE
    proof.TESTS = (TEST,)
    proof.base.resources = resources
    proof.configure()


def reuse_proof():
    old = json.loads((PRIOR / "entry.json").read_bytes())
    changed = [n for n, h in old["pins"].items() if not (ROOT / n).is_file() or owner.digest(ROOT / n) != h]
    if changed != [TEST]:
        raise ValueError("only approved two-function fixture delta permitted: " + repr(changed))
    historical = subprocess.check_output(["git", "show", "673522d:" + TEST], cwd=ROOT)
    if hashlib.sha256(historical).hexdigest() != old["pins"][TEST]:
        raise ValueError("prior source identity mismatch")
    def rest(raw):
        tree = ast.parse(raw)
        tree.body = [n for n in tree.body if not isinstance(n, ast.FunctionDef) or n.name not in CHANGED]
        return ast.dump(tree, include_attributes=False)
    if rest(historical) != rest((ROOT / TEST).read_bytes()):
        raise ValueError("unaffected AST or shared helpers changed")
    receipt = json.loads((PRIOR / "commands/pure/receipt.json").read_bytes())
    cleanup = json.loads((PRIOR / "host-cleanup.json").read_bytes())
    if receipt["returncode"] != 1 or receipt["guard_failure"] is not None or owner.digest(
            PRIOR / "commands/pure/command.log") != receipt["log_sha256"]:
        raise ValueError("original failure/log mismatch")
    rows = json.loads((PRIOR / "pure-nodes.json").read_bytes())["results"]
    fresh = {r["nodeid"] for r in rows if r["when"] == "call" and r["outcome"] == "passed"}
    if len(fresh) != 6:
        raise ValueError("six exact priorPASS required")
    for node in fresh:
        stages = [r for r in rows if r["nodeid"] == node]
        if len(stages) != 3 or any(r["outcome"] != "passed" for r in stages):
            raise ValueError("incomplete prior node")
    inherited = set(old["reuse"]["reused_nodes"]) | set(old["reuse"]["inherited_pass_nodes"])
    if len(inherited) != 519 or fresh & inherited:
        raise ValueError("disjoint519 inheritedPASS required")
    return dict(reused_nodes=sorted(fresh | inherited), prior_fresh_pass_nodes=sorted(fresh),
        original_entry_sha256=owner.digest(PRIOR / "entry.json"), approved_source_invalidation=changed,
        unaffected_ast_identical=True, original_failures_retained=True,
        prior_grant_debit_seconds=20 + receipt["elapsed_seconds"] + cleanup["elapsed_seconds"])


def seal():
    if LANE.exists() or time.time() >= DEADLINE:
        raise ValueError("create-only seal before original deadline required")
    reuse = reuse_proof()
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", TEST, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", REGISTRATION], cwd=ROOT).decode().split("\0")
    evidence = [str(p.relative_to(ROOT)) for p in PRIOR.rglob("*") if p.is_file()]
    paths = sorted({n for n in (*names, *proof.base.PROTECTED, *evidence, REGISTRATION) if n and (ROOT / n).is_file()})
    subprocess.run(["git", "check-ignore", "-q", str(LANE.relative_to(ROOT))], cwd=ROOT, check=True)
    owner.save(LANE / "entry.json", dict(schema="quantbt.controller_output.recovery.v1",
        started_utc=START, deadline_utc="2026-11-14T15:10:17Z", pins={n: owner.digest(ROOT / n) for n in paths},
        reuse=reuse, resources=resources(), tests=(TEST,), limits=dict(wall_seconds=1200,
            command_seconds=120, rss_bytes=512 * 1024**2, combined_retained_bytes=8 * 1024**2,
            scratch_bytes=64 * 1024**2), native_import_restore_account_build_network_render_authorized=False))
    return dict(status="SEALED_TWO_FIXTURE_RECOVERY", pins=len(paths), reused_pass_nodes=525)


def command(kind):
    entry = owner.verify()
    past = [json.loads(p.read_bytes()) for p in LANE.glob("commands/*/receipt.json")]
    if any(r["returncode"] or r["guard_failure"] for r in past):
        raise RuntimeError("FAIL_RETAINED_NO_AUTO_RETRY")
    if kind == "architecture" and not (LANE / "commands/pure/receipt.json").is_file():
        raise RuntimeError("pure prerequisite missing")
    timeout = {"pure": 60, "architecture": 20}[kind]
    debit = entry["reuse"]["prior_grant_debit_seconds"] + sum(r["elapsed_seconds"] for r in past)
    if debit + timeout + 15 > 120 or time.time() + timeout + 15 >= DEADLINE:
        raise RuntimeError("CUMULATIVE_GRANT_OR_WALL_BUDGET")
    out = LANE / "commands" / kind
    out.mkdir(parents=True, exist_ok=False)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    argv = [sys.executable, "-B", "-m", __spec__.name, "worker", kind]
    owner.save(out / "intent.json", dict(argv=argv, timeout_seconds=timeout, cumulative_prior_debit_seconds=debit))
    env = dict(os.environ, PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1", PYTHONPATH=str(ROOT),
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", TMPDIR=str(SCRATCH), OMP_NUM_THREADS="1",
        OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(key, None)
    start, peak, child, code, failure = time.monotonic(), 0, None, -1, None
    try:
        with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-16.6-output-recovery",
                           command=argv, inherit_to_child=True) as lock:
            resources()
            with (out / "command.log").open("xb") as stream:
                child = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                    start_new_session=True, pass_fds=(lock["lock_fd"],))
                while child.poll() is None:
                    peak = max(peak, owner.owned_rss(os.getpid()))
                    resources()
                    if peak > 512 * 1024**2 or time.monotonic() - start >= timeout:
                        raise RuntimeError("RECOVERY_RSS_OR_TIME_GUARD")
                    time.sleep(.05)
                code = child.wait()
            owner.verify()
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        if child is not None:
            if child.poll() is None:
                os.killpg(child.pid, signal.SIGKILL)
            code = child.wait()
    result = dict(returncode=code, guard_failure=failure, elapsed_seconds=time.monotonic() - start,
        peak_owned_rss_bytes=peak, cumulative_prior_debit_seconds=debit, native_imports=0, financial_accounts=0,
        log_sha256=owner.digest(out / "command.log") if (out / "command.log").is_file() else None)
    owner.save(out / "receipt.json", result)
    return result


def main():
    configure()
    action = sys.argv[1]
    if action == "worker":
        original, reused = owner.worker, owner.verify()["reuse"]["reused_nodes"]
        owner.worker = lambda kind: original(kind, deselected=reused if kind == "pure" else ())
        return proof.main()
    if action == "cleanup":
        from . import apf166_grid_cleanup as cleanup
        cleanup.lane.configure = lambda number: configure()
        cleanup.allocated = proof.base.allocated
        result = cleanup.cleanup(3)
    else:
        result = seal() if action == "seal" else command(action)
    print(json.dumps(result, sort_keys=True))
    return int(bool(result.get("returncode") or result.get("guard_failure")))


if __name__ == "__main__":
    raise SystemExit(main())
