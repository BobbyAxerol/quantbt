"""Approved one-fixture successor; reuse exact prior nodes without rerunning."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

from . import controller_controls_source as base
from . import packet_a_source as owner
from .owner import runtime_owner

ROOT = base.ROOT
PRIOR = base.LANE
LANE = PRIOR.with_name("public-controls-source-02")
SCRATCH = LANE / "scratch"
START = "2026-11-14T14:20:56Z"
DEADLINE = 1794667256  # 2026-11-14 14:40:56 UTC, never reset.
TEST_FILE = "tests/q12116/test_controller_controls_output.py"
FAILED = TEST_FILE + "::test_request_manifest_payload_and_old_wheel_tampering_reject"
REGISTRATION = "docs/upgrades/q121-16/PACKET_B_PUBLIC_CONTROLS_SUCCESSOR_REGISTRATION.md"
ORIGINAL_RESOURCES = base.resources


def resources():
    value = ORIGINAL_RESOURCES()
    combined = base.allocated(PRIOR) + value["retained_bytes"]
    if combined > 8 * 1024**2 or base.allocated(PRIOR / "scratch"):
        raise RuntimeError("SUCCESSOR_COMBINED_RETAINED_OR_OLD_SCRATCH_GUARD")
    return value | dict(combined_retained_bytes=combined)


def configure():
    base.LANE, base.SCRATCH, base.START, base.DEADLINE = LANE, SCRATCH, START, DEADLINE
    base.resources = resources
    base.configure()


def reuse_proof():
    entry = json.loads((PRIOR / "entry.json").read_bytes())
    changed = [p for p, h in entry["pins"].items()
               if not (ROOT / p).is_file() or owner.digest(ROOT / p) != h]
    if changed != [TEST_FILE]:
        raise ValueError("exactly the approved fixture may invalidate an original pin: " + repr(changed))
    old = subprocess.check_output(["git", "show", "c30378e:" + TEST_FILE], cwd=ROOT)
    import hashlib
    if hashlib.sha256(old).hexdigest() != entry["pins"][TEST_FILE]:
        raise ValueError("historical source does not match original seal")
    needle = b"    raw = blob.read_bytes()\n    blob.write_bytes"
    replacement = (b"    raw = blob.read_bytes()\n    assert not blob.stat().st_mode & 0o222\n"
        b"    blob.unlink()  # Replace only this disposable fixture entry, not immutable content.\n"
        b"    blob.write_bytes")
    if old.count(needle) != 1 or (ROOT / TEST_FILE).read_bytes() != old.replace(needle, replacement):
        raise ValueError("source differs beyond the two approved fixture lines")
    receipt = json.loads((PRIOR / "commands/pure/receipt.json").read_bytes())
    if (receipt["returncode"] != 1 or receipt["guard_failure"] is not None
            or owner.digest(PRIOR / "commands/pure/command.log") != receipt["log_sha256"]):
        raise ValueError("original failure receipt/log identity changed")
    reports = json.loads((PRIOR / "pure-nodes.json").read_bytes())["results"]
    nodes = sorted({r["nodeid"] for r in reports if r["when"] == "call" and r["outcome"] == "passed"})
    if len(nodes) != 97 or FAILED in nodes:
        raise ValueError("exact prior PASS roster required")
    for node in nodes:
        rows = [r for r in reports if r["nodeid"] == node]
        if {r["when"] for r in rows} != {"setup", "call", "teardown"} or any(r["outcome"] != "passed" for r in rows):
            raise ValueError("incomplete original node: " + node)
    failures = [r["nodeid"] for r in reports if r["outcome"] == "failed"]
    if failures != [FAILED]:
        raise ValueError("original failing-node identity changed")
    return dict(schema="quantbt.controller_controls.reuse.v1", reused_nodes=nodes,
        approved_source_invalidation=changed, original_entry_sha256=owner.digest(PRIOR / "entry.json"),
        original_log_sha256=receipt["log_sha256"], old_source_commit="c30378e",
        original_command_seconds=receipt["elapsed_seconds"], two_line_fixture_difference_verified=True)


def seal():
    if LANE.exists() or time.time() >= DEADLINE:
        raise ValueError("fresh create-only seal before deadline required")
    proof = reuse_proof()
    subprocess.run(["git", "check-ignore", "-q", str(LANE.relative_to(ROOT))], cwd=ROOT, check=True)
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *base.TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json", REGISTRATION], cwd=ROOT).decode().split("\0")
    old_evidence = [str(p.relative_to(ROOT)) for p in PRIOR.rglob("*") if p.is_file()]
    paths = sorted({p for p in (*names, *base.PROTECTED, *old_evidence, REGISTRATION,
        "docs/upgrades/q121-16/PACKET_B_PUBLIC_CONTROLS_FIXTURE_SUCCESSOR_PROPOSAL.md") if p and (ROOT / p).is_file()})
    owner.save(LANE / "entry.json", dict(schema="quantbt.controller_controls.successor.v1",
        started_utc=START, deadline_utc="2026-11-14T14:40:56Z", pins={p: owner.digest(ROOT / p) for p in paths},
        reuse=proof, resources=resources(), tests=base.TESTS,
        limits=dict(wall_seconds=1200, command_seconds=120, rss_bytes=512 * 1024**2,
                    combined_retained_bytes=8 * 1024**2, scratch_bytes=64 * 1024**2),
        native_import_restore_account_build_network_render_authorized=False))
    return dict(status="SEALED_SOURCE_SUCCESSOR", pins=len(paths), reused_pass_nodes=len(proof["reused_nodes"]))


def command(kind):
    entry = owner.verify()
    previous = [json.loads(p.read_bytes()) for p in LANE.glob("commands/*/receipt.json")]
    if any(r["returncode"] or r["guard_failure"] for r in previous):
        raise RuntimeError("FAIL_RETAINED_NO_AUTOMATIC_SUCCESSOR")
    if kind == "architecture" and not (LANE / "commands/pure/receipt.json").is_file():
        raise RuntimeError("pure prerequisite missing")
    timeout = {"pure": 60, "architecture": 20}[kind]
    debit = 20 + sum(r["elapsed_seconds"] for r in previous)
    if debit + timeout + 15 > 120 or time.time() + timeout + 15 >= DEADLINE:
        raise RuntimeError("SUCCESSOR_COMMAND_OR_WALL_BUDGET")
    out = LANE / "commands" / kind
    out.mkdir(parents=True, exist_ok=False)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    argv = [sys.executable, "-B", "-m", __spec__.name, "worker", kind]
    owner.save(out / "intent.json", dict(argv=argv, timeout_seconds=timeout, prior_debit_seconds=debit,
        reused_nodes=entry["reuse"]["reused_nodes"] if kind == "pure" else []))
    env = dict(os.environ, PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONPATH=str(ROOT), TMPDIR=str(SCRATCH),
        OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
    for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(key, None)
    start, peak, child, code, failure = time.monotonic(), 0, None, -1, None
    try:
        with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-16.6-fixture-successor",
                           command=argv, inherit_to_child=True) as lock:
            resources()
            with (out / "command.log").open("xb") as stream:
                child = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                    start_new_session=True, pass_fds=(lock["lock_fd"],))
                while child.poll() is None:
                    peak = max(peak, owner.owned_rss(os.getpid()))
                    resources()
                    if peak > 512 * 1024**2 or time.monotonic() - start >= timeout:
                        raise RuntimeError("SUCCESSOR_RSS_OR_COMMAND_GUARD")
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
        peak_owned_rss_bytes=peak, prior_debit_seconds=debit, native_imports=0, financial_accounts=0,
        log_sha256=owner.digest(out / "command.log") if (out / "command.log").is_file() else None)
    owner.save(out / "receipt.json", result)
    return result


def main():
    configure()
    action = sys.argv[1]
    if action == "worker":
        original = owner.worker
        reused = owner.verify()["reuse"]["reused_nodes"]
        def filtered(kind):
            return original(kind, deselected=reused if kind == "pure" else ())
        owner.worker = filtered
        return base.main()
    if action == "cleanup":
        from . import apf166_grid_cleanup as cleanup
        cleanup.lane.configure = lambda number: configure()
        cleanup.allocated = base.allocated
        result = cleanup.cleanup(2)
    else:
        result = seal() if action == "seal" else command(action)
    print(json.dumps(result, sort_keys=True))
    return int(bool(result.get("returncode") or result.get("guard_failure")))


if __name__ == "__main__":
    raise SystemExit(main())
