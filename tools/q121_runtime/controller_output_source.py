"""Bounded source/cold output proof; financial/native execution is forbidden."""
import gzip
import json
import os
import signal
import subprocess
import sys
import time

from . import controller_controls_source as base
from . import packet_a_source as owner
from .owner import runtime_owner

ROOT = base.ROOT
PRIOR = base.LANE.with_name("public-controls-source-02")
LANE = base.LANE.with_name("controller-output-proof-01")
SCRATCH = LANE / "scratch"
START, DEADLINE = "2026-11-14T14:31:20Z", 1794668480
TESTS = ("tests/q12116/test_controller_output_bounds.py", "tests/q12116/test_controller_output_golden.py",
         "tests/q12116/test_controller_output_reports.py")


def configure():
    base.LANE, base.SCRATCH, base.START, base.DEADLINE = LANE, SCRATCH, START, DEADLINE
    base.TESTS = TESTS
    base.configure()


def reuse_proof():
    previous = json.loads((PRIOR / "entry.json").read_bytes())
    changed = [n for n, h in previous["pins"].items()
               if not (ROOT / n).is_file() or owner.digest(ROOT / n) != h]
    if changed:
        raise ValueError("prior231PASS source/evidence changed: " + repr(changed))
    report = json.loads((PRIOR / "pure-nodes.json").read_bytes())["results"]
    fresh = {r["nodeid"] for r in report if r["when"] == "call" and r["outcome"] == "passed"}
    for node in fresh:
        rows = [r for r in report if r["nodeid"] == node]
        if len(rows) != 3 or any(r["outcome"] != "passed" for r in rows):
            raise ValueError("prior node incomplete")
    reused = set(previous["reuse"]["reused_nodes"])
    if len(fresh) != 134 or len(reused) != 97 or fresh & reused:
        raise ValueError("exact231PASS disjoint reuse proof required")
    for name in ("pure", "architecture"):
        receipt = json.loads((PRIOR / "commands" / name / "receipt.json").read_bytes())
        if receipt["returncode"] or receipt["guard_failure"] or owner.digest(
                PRIOR / "commands" / name / "command.log") != receipt["log_sha256"]:
            raise ValueError("prior command/log changed")
    return dict(reused_nodes=sorted(fresh | reused), original_failures_retained=True,
        unchanged_prior_pins=len(previous["pins"]), prior_entry_sha256=owner.digest(PRIOR / "entry.json"))


def seal():
    if LANE.exists() or time.time() >= DEADLINE:
        raise ValueError("fresh source-only seal before hard deadline required")
    proof = reuse_proof()
    subprocess.run(["git", "check-ignore", "-q", str(LANE.relative_to(ROOT))], cwd=ROOT, check=True)
    names = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--",
        "src", "rust", "tools/q121_runtime", *TESTS, "tools/check_module_architecture.py",
        "contracts/module_ownership.json"], cwd=ROOT).decode().split("\0")
    extra = ("docs/upgrades/q121-16/PACKET_B_OUTPUT_PROOF_REGISTRATION.md",
             "docs/upgrades/q121-16/PACKET_B_PUBLIC_CONTROLS_OUTPUT_PROOF_PROPOSAL.md",
             ".maturin/q121-16-6/attempt-001/controller-native-01/seal.json")
    evidence = [str(p.relative_to(ROOT)) for p in PRIOR.rglob("*") if p.is_file()]
    paths = sorted({n for n in (*names, *base.PROTECTED, *extra, *evidence) if n and (ROOT / n).is_file()})
    if any(not (ROOT / n).is_file() for n in (*extra, *TESTS)):
        raise ValueError("required registered test/source missing")
    owner.save(LANE / "entry.json", dict(schema="quantbt.controller_output.source.v1", reuse=proof,
        started_utc=START, deadline_utc="2026-11-14T15:01:20Z", pins={n: owner.digest(ROOT / n) for n in paths},
        tests=TESTS, resources=owner.resources(), limits=dict(wall_seconds=1800, command_seconds=180,
            rss_bytes=512 * 1024**2, retained_bytes=8 * 1024**2, scratch_bytes=64 * 1024**2),
        native_import_restore_account_build_network_render_authorized=False))
    return dict(status="SEALED_SOURCE_ONLY", pins=len(paths), reused_pass_nodes=231)


def command(kind):
    owner.verify()
    previous = [json.loads(p.read_bytes()) for p in LANE.glob("commands/*/receipt.json")]
    if any(r["returncode"] or r["guard_failure"] for r in previous):
        raise RuntimeError("FAIL_RETAINED_NO_AUTOMATIC_RETRY")
    if kind == "architecture" and not (LANE / "commands/pure/receipt.json").is_file():
        raise RuntimeError("pure prerequisite missing")
    timeout = {"pure": 90, "architecture": 20}[kind]
    debit = 20 + sum(r["elapsed_seconds"] for r in previous)
    if debit + timeout + 15 > 180 or time.time() + timeout + 15 >= DEADLINE:
        raise RuntimeError("OUTPUT_SOURCE_COMMAND_OR_WALL_BUDGET")
    out = LANE / "commands" / kind
    out.mkdir(parents=True, exist_ok=False)
    SCRATCH.mkdir(parents=True, exist_ok=True)
    argv = [sys.executable, "-B", "-m", __spec__.name, "worker", kind]
    owner.save(out / "intent.json", dict(argv=argv, timeout_seconds=timeout, prior_debit_seconds=debit))
    env = dict(os.environ, PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONPATH=str(ROOT), TMPDIR=str(SCRATCH),
        OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", NUMBA_NUM_THREADS="1")
    for name in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS"):
        env.pop(name, None)
    start, peak, child, code, failure = time.monotonic(), 0, None, -1, None
    try:
        with runtime_owner(ROOT / ".maturin/q121-runtime-owner.lock", phase="Q121-16.6-output-source",
                           command=argv, inherit_to_child=True) as lock:
            owner.resources()
            with (out / "command.log").open("xb") as stream:
                child = subprocess.Popen(argv, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT,
                    start_new_session=True, pass_fds=(lock["lock_fd"],))
                while child.poll() is None:
                    peak = max(peak, owner.owned_rss(os.getpid()))
                    owner.resources()
                    if peak > 512 * 1024**2 or time.monotonic() - start >= timeout:
                        raise RuntimeError("OUTPUT_SOURCE_RSS_OR_TIME_GUARD")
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
        log_sha256=owner.digest(out / "command.log") if (out / "command.log").exists() else None)
    owner.save(out / "receipt.json", result)
    return result


def main():
    configure()
    action = sys.argv[1]
    if action == "worker":
        code = base.main()
        if code == 0 and sys.argv[2] == "pure":
            from .controller_controls import pilot_roster
            from .controller_output_inventory import inventory
            from .controller_output_bounds import certificate
            from .controller_output_reports import metadata_values, report_source_predicate, declared_report_bounds
            from .controller_output_golden import result, write_paid_open_packet, PROVENANCE
            from .controller_controls import request_sha256
            from .controller_controls_oracle import audit_money
            from .controller_controls_output import json_report_bytes, read_packet
            from .limited165.actual_domains import domain
            from .limited165.wire_schema import Layout
            reports = {name: certificate(name, request, metadata=metadata_values(request))
                       for name, request in pilot_roster().items()}
            owner.save(LANE / "inventory.json", inventory())
            raw = (json.dumps(reports, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()
            with (LANE / "full-field-certificates.json.gz").open("xb") as stream:
                stream.write(gzip.compress(raw, mtime=0))
            owner.save(LANE / "certificate-summary.json", dict(status="HELD", requests=len(reports),
                raw_bytes=len(raw), compressed_sha256=owner.digest(LANE / "full-field-certificates.json.gz"),
                native_execution_authorized=False,
                reports={n: {k: row[k] for k in ("status", "declared_wire", "unresolved")} for n, row in reports.items()}))
            authored = result()
            request_hash = request_sha256(pilot_roster()["B01"])
            packet = write_paid_open_packet(LANE / "authored-paid-open", request_sha256=request_hash)
            cold = read_packet(LANE / "authored-paid-open", manifest_sha256=packet["manifest_sha256"],
                               request_sha256=request_hash)
            financial = authored.summary()
            public = dict(metadata=dict(authored.metadata), financial=financial)
            (LANE / "authored-financial.json").write_bytes(json_report_bytes(financial))
            (LANE / "authored-public.json").write_bytes(json_report_bytes(public, public=True))
            owner.save(LANE / "report-domain-witness.json", dict(
                provenance=PROVENANCE, source_predicate=report_source_predicate(),
                literal_money=audit_money("paid_open", cold.result.native),
                history_complete=False, authored_controls=1, native_accounts=0,
                financial_json_bytes=len(json_report_bytes(financial)),
                public_json_bytes=len(json_report_bytes(public, public=True)),
                declared_summary_bounds=declared_report_bounds(domain(financial["bar_controller"]),
                    outstanding=Layout("list", maximum=0, item=Layout("str", maximum=1))),
                limits="Authored paid_open checkpoint witness, not all11/native completion proof"))
            owner.verify()
        return code
    if action == "cleanup":
        from . import apf166_grid_cleanup as cleanup
        cleanup.lane.configure = lambda number: configure()
        cleanup.allocated = base.allocated
        result = cleanup.cleanup(1)
    else:
        result = seal() if action == "seal" else command(action)
    print(json.dumps(result, sort_keys=True))
    return int(bool(result.get("returncode") or result.get("guard_failure")))


if __name__ == "__main__":
    raise SystemExit(main())
