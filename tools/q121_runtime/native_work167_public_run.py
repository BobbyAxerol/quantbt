"""Reuse build guards; financial controls have their own truthful debit receipts."""
import json
import os
import signal
import subprocess
import time

from . import qualify as q
from .owner import runtime_owner


def source_allowance(context, name):
    seconds = sum(json.loads(path.read_bytes())["wall_seconds"]
        for source in ("pure", "architecture")
        for path in (context.lane / "commands" / source).glob("receipt.json"))
    if name in ("pure", "architecture") and seconds + 5 >= 600:
        raise ValueError("native work source command subtotal exhausted")
    return 600-seconds if name in ("pure", "architecture") else 900


def run(context, name):
    from .native_work167_public_lane import ORDER, verify, resources, spent
    if name not in ORDER: raise ValueError("registered native work public command required")
    if not name.startswith("control-"):
        source_seconds_remaining = source_allowance(context, name)
        from .controller_native import run as controller
        controller.ORDER, controller.WITNESSES = ORDER, ()
        controller.verify, controller.resources, controller.spent = verify, resources, spent
        controller.available_seconds = lambda c:min(900, 1800-spent(c)-30, verify(c)["deadline"]-time.time()-30,
            source_seconds_remaining)
        return controller.run(name, context)
    sealed = verify(context)
    for prior in ORDER[:ORDER.index(name)]:
        row = json.loads((context.lane / "commands" / prior / "receipt.json").read_bytes())
        if row["status"] != "PASS" or not row["source_unchanged"]:
            raise ValueError("unqualified native work public predecessor")
    debit = spent(context)
    if min(1800-debit-30, sealed["deadline"]-time.time()-30) < 120:
        raise ValueError("native work public exit/time admission exhausted")
    out = context.lane / "commands" / name
    out.mkdir(parents=True, exist_ok=False)
    argv = context.command(name)
    q.save(out / "entry.json", dict(command=argv, timeout=120, prior_debit_seconds=debit,
        started_at=time.time(), financial_attempt_slots_debited=1, python_financial_invocations_authorized=1))
    start, child, peak, scratch_peak, code, failure = time.monotonic(), None, 0, 0, None, None
    try:
        with runtime_owner(context.root / ".maturin/q121-runtime-owner.lock", phase="Q121-16.7-native-work-control",
                command=argv, inherit_to_child=True) as owner:
            resources(context, entry=True)
            context.roots[3].mkdir(parents=True, exist_ok=True)
            q.save(out / "rust-pins.json", q.pins(rust_only=True))
            with (out / "command.log").open("xb") as stream:
                child = subprocess.Popen(argv, cwd=context.root, env=context.environment(name),
                    stdout=stream, stderr=subprocess.STDOUT, start_new_session=True, pass_fds=(owner["lock_fd"],))
                while child.poll() is None:
                    state = resources(context)
                    peak = max(peak, q.owned_rss(os.getpid()))
                    scratch_peak = max(scratch_peak, state["scratch_bytes"])
                    if peak > 2 * 1024**3 or time.monotonic()-start >= 120:
                        raise ValueError("native work financial control time/RSS guard")
                    time.sleep(.1)
                code = child.wait()
            if code: raise ValueError("NATIVE_WORK_CONTROL_NONZERO")
            verify(context)
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGTERM)
            try: child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL);child.wait()
        code = None if child is None else child.returncode
    try:
        verify(context); unchanged=True
    except BaseException as error:
        unchanged=False;failure=failure or str(error)
    case = context.lane / "cases" / name.removeprefix("control-")
    work = json.loads((case / "work.json").read_bytes()) if (case / "work.json").is_file() else None
    observed = None if work is None or type(work.get("records")) is not list else sum(any(count>0 and call in {"batch","construct"}
        for call,count in row["calls"]) for row in work["records"])
    value = dict(status="PASS" if failure is None else "FAIL_RETAINED", command=argv, exit_code=code,
        stop_reason=failure, wall_seconds=time.monotonic()-start, source_unchanged=unchanged,
        observed_tree_peak_rss_bytes=peak, observed_scratch_peak_bytes=scratch_peak,
        financial_attempt_slots_debited=1, observed_financial_bridge_invocations=observed,
        observation_scope="SAVED_ACTUAL_BRIDGE_DISPATCHES_NOT_TOTAL_INTERNAL_ACCOUNT_ALLOCATIONS",
        log_sha256=q.digest(out / "command.log") if (out / "command.log").is_file() else None,
        rust_pins_sha256=q.digest(out / "rust-pins.json") if (out / "rust-pins.json").is_file() else None)
    q.save(out / "receipt.json", value)
    return value
