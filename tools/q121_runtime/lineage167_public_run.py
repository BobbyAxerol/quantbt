"""Serial public lineage gates with durable grants and truthful bridge receipts."""
import json
import os
import signal
import subprocess
import time

from . import qualify as q
from .owner import runtime_owner
from .lineage167_public_lane import GRANTS, ORDER, lanes, resources, spent, verify


def allowance(context, name, sealed, debit):
    remaining = min(900 - debit - 30, sealed["deadline"] - time.time() - 30)
    if name in ("pure", "architecture","cold-prefix"):
        source = sum(json.loads(path.read_bytes())["wall_seconds"] for gate in ("pure", "architecture","cold-prefix")
            for lane in lanes(context) for path in (lane / "commands" / gate).glob("receipt.json"))
        remaining = min(remaining, 600 - source)
    if name in GRANTS and remaining < 120: raise ValueError("public lineage control/exit budget exhausted")
    timeout = min(120 if name in GRANTS else 180, remaining)
    if timeout < 5: raise ValueError("public lineage command/exit budget exhausted")
    return timeout


def observed_work(path):
    work = json.loads(path.read_bytes())
    records = work.get("records")
    if work.get("schema") != "quantbt.actual_work.financial_bridge.v1" or type(records) is not list:
        raise ValueError("saved financial bridge snapshot required; unknown is not zero")
    invocations, attempts = 0, 0
    names = ("batch", "construct", "advance", "submit", "fail_callback", "result", "getter", "close")
    for index, row in enumerate(records, 1):
        calls = row["calls"]
        if (type(row["invocation"]) is not int or row["invocation"] != index or type(calls) is not list
                or any(type(pair) is not list or len(pair) != 2 or type(pair[1]) is not int or pair[1] < 0
                       for pair in calls) or tuple(pair[0] for pair in calls) != names):
            raise ValueError("invalid saved financial bridge call populations")
        count = sum(count for name, count in calls if name in ("batch", "construct"))
        invocations += int(count > 0)
        attempts += count
    return invocations, attempts, work


def run(context, name):
    argv = context.command(name)
    sealed, debit = verify(context), spent(context)
    for prior in ORDER[:ORDER.index(name)]:
        row = json.loads((context.lane / "commands" / prior / "receipt.json").read_bytes())
        if row["status"] != "PASS" or not row["source_unchanged"]:
            raise ValueError("unqualified public lineage predecessor: " + prior)
    maximum = GRANTS.get(name, 0)
    grants = sealed["previous_actual_native_invocations"]+sum(
        json.loads(path.read_bytes()).get("financial_attempt_slots_debited", 0)
        for path in (context.lane / "commands").glob("*/entry.json"))
    if grants + maximum > 9: raise ValueError("combined nine native-attempt grant exhausted")
    timeout = allowance(context, name, sealed, debit)
    resources(context, entry=True)
    out = context.lane / "commands" / name
    out.mkdir(parents=True, exist_ok=False)
    q.save(out / "entry.json", dict(command=argv, timeout=timeout, prior_debit_seconds=debit,
        started_at=time.time(), financial_attempt_slots_debited=maximum,
        python_financial_invocations_authorized=maximum, combined_financial_attempt_slots=grants + maximum,
        automatic_retry=False))
    start, child, code, failure, peak, scratch_peak = time.monotonic(), None, None, None, 0, 0
    observed, attempts, work_hash, capture_hash, result = None, None, None, None, None
    try:
        with (out / "command.log").open("xb") as log, runtime_owner(
                context.root / ".maturin/q121-runtime-owner.lock", phase="Q121-16.7-public-lineage",
                command=argv, inherit_to_child=True) as owner:
            verify(context)
            resources(context, entry=True)
            allowance(context, name, sealed, debit)
            context.roots[3].mkdir(parents=True, exist_ok=True)
            environment = context.environment(name)
            q.save(out / "environment.json", {key: value for key, value in environment.items()
                if key.startswith(("PYTHON", "PYTEST_", "OMP_", "OPENBLAS_", "MKL_", "NUMBA_", "NUMEXPR_"))})
            q.save(out / "rust-pins.json", q.pins(rust_only=True))
            cwd = context.root
            if name == "surface":
                cwd = context.roots[3] / "external-cwd"
                cwd.mkdir(exist_ok=False)
            child = subprocess.Popen(argv, cwd=cwd, env=environment, stdout=log, stderr=subprocess.STDOUT,
                start_new_session=True, pass_fds=(owner["lock_fd"],))
            while child.poll() is None:
                state = resources(context)
                peak = max(peak, q.owned_rss(os.getpid()))
                scratch_peak = max(scratch_peak, state["scratch_bytes"])
                if peak > context.rss_limit(name) or time.monotonic() - start >= timeout:
                    raise ValueError("PUBLIC_LINEAGE_TIME_OR_RSS_GUARD")
                time.sleep(.1)
            code = child.wait()
            if code: raise ValueError("PUBLIC_LINEAGE_COMMAND_NONZERO")
            if name == "pure":
                result = json.loads((out / "test-results.json").read_bytes())
                if (result["exit_code"] or not result["collected"] or result["nonpass"]
                        or result["collection_errors"] or result["boundary_denials"]):
                    raise ValueError("complete exact cold roster PASS required")
            verify(context)
            scratch_peak = max(scratch_peak, resources(context)["scratch_bytes"])
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        if child is not None and child.poll() is None:
            try: os.killpg(child.pid, signal.SIGTERM)
            except ProcessLookupError: pass
            try: child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try: os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError: pass
                child.wait()
        code = None if child is None else child.returncode
    if maximum:
        case = context.lane / "cases" / name.removeprefix("control-")
        try:
            observed, attempts, work = observed_work(case / "work.json")
            work_hash = q.digest(case / "work.json")
            if observed > maximum or attempts > maximum:
                raise ValueError("observed native bridge attempts exceed durable grant")
            status = json.loads((case / "capture_status.json").read_bytes())
            capture_hash = q.digest(case / "capture_status.json")
            if type(status) is not dict: raise ValueError("saved capture status required")
            if any(type(status.get(kind)) is not dict or status[kind].get("status") != "SAVED"
                    or status[kind].get("snapshot_available") is not True
                    or not (case / (kind + ".json")).is_file() for kind in ("source", "work", "lineage")):
                raise ValueError("all three actual work snapshots must be saved")
            if failure is None and (observed != maximum or attempts != maximum
                    or work["identity_status"] != "VERIFIED_CLOSED"
                    or not all(row["capture_complete"] for row in work["records"])):
                raise ValueError("complete expected saved bridge population required")
        except BaseException as error:
            detail = f"{type(error).__name__}: {error}"
            failure = detail if failure is None else failure + "; evidence: " + detail
    try:
        verify(context)
        unchanged = True
    except BaseException as error:
        unchanged = False
        failure = failure or f"{type(error).__name__}: {error}"
    value = dict(status="PASS" if failure is None else "FAIL_RETAINED", command=argv, exit_code=code,
        stop_reason=failure, wall_seconds=time.monotonic() - start, source_unchanged=unchanged,
        observed_tree_peak_rss_bytes=peak, observed_scratch_peak_bytes=scratch_peak,
        financial_attempt_slots_debited=maximum, observed_financial_bridge_invocations=observed if maximum else 0,
        observed_financial_bridge_dispatch_attempts=attempts if maximum else 0,
        observation_scope="SAVED_ACTUAL_BRIDGE_INVOCATIONS_NOT_TOTAL_INTERNAL_ACCOUNT_ALLOCATIONS",
        work_sha256=work_hash, capture_status_sha256=capture_hash, result=result,
        log_sha256=q.digest(out / "command.log") if (out / "command.log").is_file() else None,
        rust_pins_sha256=q.digest(out / "rust-pins.json") if (out / "rust-pins.json").is_file() else None)
    if not maximum: value["python_financial_calls"] = 0
    q.save(out / "receipt.json", value)
    return value
