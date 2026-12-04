"""Durable single-owner gates; a failed or unfinished command never retries."""
import json
import math
import os
import signal
import subprocess
import time

from . import qualify as q
from .owner import runtime_owner
from . import carry167_full_lane as lane


def allowance(context, name, sealed, debit, *, now=None):
    lane.registered(context)
    now = time.time() if now is None else now
    if type(debit) not in (int, float) or not math.isfinite(debit) or debit < 0:
        raise ValueError("finite actual command debit required")
    prior = sealed["prior_command_seconds"] if context.mode == "prepare" else sealed.get("prior_command_seconds", 0.)
    if type(prior) not in (int, float) or not math.isfinite(prior) or prior < 0:
        raise ValueError("finite explicit prior command debit required")
    limits = sealed["limits"]
    remaining = min(limits["command_seconds"] - debit - prior - 30,
                    sealed["deadline"] - now - 30)
    maximum = (dict(pure=480, architecture=120, stage=120, surface=120, prepare=600).get(name)
        if context.mode == "prepare" else limits["study_seconds"] if name == "study-carry-mode4" else 180)
    if name not in context.order or maximum is None or remaining < 5:
        raise ValueError("full Carry command/exit allowance exhausted")
    if name == "study-carry-mode4" and remaining < maximum:
        raise ValueError("complete study and exit allowance required")
    return min(maximum, remaining)


def worker_entry(context, name, sealed, *, parent_pid=None, now=None):
    lane.registered(context)
    now = time.time() if now is None else now
    entry = lane.read(context.lane / "commands" / name / "entry.json")
    owner = lane.read(context.root / ".maturin/q121-runtime-owner.lock")
    phase = "Q121-16.7-current-carry" if context.mode == "runtime" else "Q121-16.7-carry-preparation"
    maximum = 4121 if context.mode == "runtime" and name == "study-carry-mode4" else 0
    if (name not in context.order or name == "architecture" or now >= sealed["deadline"]
            or (context.lane / "commands" / name / "receipt.json").exists()
            or entry["command"] != context.command(name) or entry["financial_attempt_slots_debited"] != maximum
            or entry["python_financial_calls_authorized"] != maximum
            or owner != dict(pid=os.getppid() if parent_pid is None else parent_pid, phase=phase, command=context.command(name))
            or not entry["started_at"] <= now < entry["started_at"] + entry["timeout"]):
        raise ValueError("fresh exact full Carry entry/owner/clock/grant required")
    return entry


def worker_admission(context, name, sealed):
    entry = worker_entry(context, name, sealed)
    debit = 0.
    for path in (context.lane / "commands").glob("*/entry.json"):
        if path.parent.name == name: continue
        row = lane.read(path.with_name("receipt.json"))
        wall = row["wall_seconds"]
        if (row["status"] != "PASS" or row["source_unchanged"] is not True
                or type(wall) not in (int, float) or not math.isfinite(wall) or wall < 0):
            raise ValueError("current worker requires all prior commands terminal and qualified")
        debit += wall
    for prior in context.order[:context.order.index(name)]:
        row = lane.read(context.lane / "commands" / prior / "receipt.json")
        if row["status"] != "PASS" or row["source_unchanged"] is not True:
            raise ValueError("current worker predecessor unqualified")
    if debit != entry["prior_command_seconds"]:
        raise ValueError("durable worker command debit drift")
    authorized = allowance(context, name, sealed, debit, now=entry["started_at"])
    if (type(entry["timeout"]) not in (int, float) or not math.isfinite(entry["timeout"])
            or not 0 < entry["timeout"] <= authorized):
        raise ValueError("worker timeout exceeds its sealed admission")
    lane.resources(context, entry=True)
    return entry


def stop(child):
    if child is None or child.poll() is not None: return
    try: os.killpg(child.pid, signal.SIGTERM)
    except ProcessLookupError: pass
    try: child.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try: os.killpg(child.pid, signal.SIGKILL)
        except ProcessLookupError: pass
        child.wait()


def run(context, name):
    lane.registered(context)
    argv, started = context.command(name), time.monotonic()
    sealed, debit = lane.verify(context), lane.spent(context)
    for prior in context.order[:context.order.index(name)]:
        row = lane.read(context.lane / "commands" / prior / "receipt.json")
        if row["status"] != "PASS" or row["source_unchanged"] is not True:
            raise ValueError("unqualified full Carry predecessor: " + prior)
    maximum = 4121 if context.mode == "runtime" and name == "study-carry-mode4" else 0
    if maximum and sealed["runtime_admission"] != "ADMITTED_CURRENT_CARRY_AFTER_ALL_GATES":
        raise ValueError("preparation cannot authorize full Carry finance")
    timeout = allowance(context, name, sealed, debit)
    before = lane.resources(context, entry=True)
    entry_started = time.time()
    timeout = allowance(context, name, sealed, debit, now=entry_started)
    out = context.lane / "commands" / name
    out.mkdir(parents=True, exist_ok=False)
    q.save(out / "entry.json", dict(command=argv, timeout=timeout, prior_command_seconds=debit,
        started_at=entry_started, financial_attempt_slots_debited=maximum, python_financial_calls_authorized=maximum,
        automatic_retry=False, resources=before))
    # Admission slots are not observed account starts; only the saved study ledger can supply those.
    child, failure, code, peak, scratch_peak = None, None, None, 0, 0
    phase = "Q121-16.7-current-carry" if context.mode == "runtime" else "Q121-16.7-carry-preparation"
    try:
        with (out / "command.log").open("xb") as log, runtime_owner(
                context.root / ".maturin/q121-runtime-owner.lock", phase=phase, command=argv, inherit_to_child=True) as owner:
            lane.verify(context)
            context.roots[3].mkdir(parents=True, exist_ok=True)
            env = context.environment(name)
            q.save(out / "environment.json", {k: v for k, v in env.items() if k.startswith(
                ("PYTHON", "OMP_", "OPENBLAS_", "MKL_", "NUMBA_", "NUMEXPR_", "RAYON_", "BLIS_", "VECLIB_"))})
            cwd = context.root
            if name == "surface":
                cwd = context.roots[3] / "external-cwd"
                cwd.mkdir(exist_ok=False)
            child = subprocess.Popen(argv, cwd=cwd, env=env, stdout=log, stderr=subprocess.STDOUT,
                start_new_session=True, pass_fds=(owner["lock_fd"],))
            last_capacity = 0.
            while child.poll() is None:
                now = time.monotonic()
                peak = max(peak, q.owned_rss(os.getpid()))
                if now - last_capacity >= 2:
                    state = lane.resources(context)
                    scratch_peak = max(scratch_peak, state["scratch_bytes"])
                    last_capacity = now
                if peak > context.rss_limit(name) or now - started >= timeout or time.time() >= sealed["deadline"]:
                    raise ValueError("FULL_CARRY_TIME_OR_RSS_GUARD")
                time.sleep(.1)
            code = child.wait()
            if code: raise ValueError("FULL_CARRY_COMMAND_NONZERO")
            if name == "pure":
                result = lane.read(out / "test-results.json")
                if result["exit_code"] or not result["collected"] or result["nonpass"] or result["collection_errors"] or result["boundary_denials"]:
                    raise ValueError("complete full Carry cold roster required")
            lane.verify(context)
            after = lane.resources(context, entry=True)
            scratch_peak = max(scratch_peak, after["scratch_bytes"])
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        try: stop(child)
        except BaseException as auxiliary: failure += "; termination: " + type(auxiliary).__name__
        code = None if child is None else child.returncode
    try:
        lane.verify(context)
        unchanged = True
    except BaseException as error:
        unchanged = False
        failure = failure or f"{type(error).__name__}: {error}"
    result = dict(status="PASS" if failure is None else "FAIL_RETAINED", command=argv, exit_code=code,
        stop_reason=failure, wall_seconds=time.monotonic() - started, source_unchanged=unchanged,
        observed_tree_peak_rss_bytes=peak, observed_scratch_peak_bytes=scratch_peak,
        financial_attempt_slots_debited=maximum, observed_native_invocations=None if maximum else 0,
        actual_work_authority="ORIGINAL_SAVED_STUDY_LEDGER_NOT_ADMISSION_SLOTS", automatic_retry=False,
        log_sha256=q.digest(out / "command.log") if (out / "command.log").is_file() else None)
    q.save(out / "receipt.json", result)
    return result
