"""Serial bounded runtime supervision with durable intents and additive debit."""
import json
import math
import os
import signal
import subprocess
import time

from . import qualify as q
from . import joint166_long_lane as lane
from .joint166_long_contract import CASES
from .owner import runtime_owner


def run(context, name):
    seal = lane.verify(context)
    if context.mode != "runtime" or name not in lane.RUNTIME_ORDER:
        raise ValueError("registered long runtime command required")
    old = []
    for previous in lane.RUNTIME_ORDER[:lane.RUNTIME_ORDER.index(name)]:
        receipt = json.loads((context.lane/"commands"/previous/"receipt.json").read_bytes())
        seconds = receipt["wall_seconds"]
        log = context.lane/"commands"/previous/"command.log"
        if (receipt["status"] != "PASS" or receipt.get("source_unchanged") is not True
                or receipt.get("command") != context.command(previous) or receipt.get("returncode") != 0
                or not log.is_file() or q.digest(log) != receipt.get("log_sha256")
                or type(seconds) not in (int, float) or not math.isfinite(seconds) or seconds < 0):
            raise ValueError("failed predecessor requires cold diagnosis; financial retry forbidden")
        old.append(receipt)
    used = seal["prior_command_seconds"]+sum(row["wall_seconds"] for row in old)
    timeout = 1200 if name in CASES else 180
    if used+timeout > 6600 or time.time()+timeout >= seal["deadline"]:
        raise ValueError("long runtime time admission exhausted")
    out = context.lane/"commands"/name
    out.mkdir(parents=True, exist_ok=False)
    context.roots[3].mkdir(parents=True, exist_ok=True)
    argv = context.command(name)
    q.save(out/"intent.json", dict(command=argv, started_at=time.time(), timeout_seconds=timeout,
        prior_command_seconds=used, financial_invocations_authorized=int(name in CASES), automatic_retry=False))
    started, child, peak, scratch, failure, code = time.monotonic(), None, 0, 0, None, None
    try:
        with runtime_owner(context.root/".maturin/q121-runtime-owner.lock", phase="Q121-16.6-five-long-accounts",
                           command=argv, inherit_to_child=True) as owner:
            lane.resources(context, entry=True)
            with (out/"command.log").open("xb") as log:
                child = subprocess.Popen(argv, cwd=context.root, env=context.environment(name),
                    stdout=log, stderr=subprocess.STDOUT, start_new_session=True, pass_fds=(owner["lock_fd"],))
                next_resource = 0.
                while child.poll() is None:
                    peak = max(peak, q.owned_rss(os.getpid()))
                    now = time.monotonic()
                    if now >= next_resource:
                        scratch = max(scratch, lane.resources(context)["scratch_bytes"])
                        next_resource = now+2
                    if peak > context.rss_limit(name) or now-started >= timeout:
                        raise ValueError("LONG_ACCOUNT_TIME_OR_RSS_GUARD")
                    time.sleep(.15)
                code = child.wait()
            if code:
                raise ValueError("LONG_RUNTIME_COMMAND_NONZERO")
            lane.verify(context)
            lane.resources(context)
    except BaseException as error:
        failure = f"{type(error).__name__}: {error}"
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGTERM)
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.wait()
        code = child.returncode if child is not None else None
    try:
        lane.verify(context)
        unchanged = True
    except BaseException as error:
        unchanged, failure = False, failure or str(error)
    value = dict(status="PASS" if failure is None else "FAIL_RETAINED", command=argv,
        returncode=code, stop_reason=failure, source_unchanged=unchanged, wall_seconds=time.monotonic()-started,
        peak_owned_rss_bytes=peak, scratch_peak_bytes=scratch, prior_command_seconds=used,
        log_sha256=q.digest(out/"command.log") if (out/"command.log").exists() else None,
        financial_invocations_authorized=int(name in CASES), automatic_retry=False)
    q.save(out/"receipt.json", value)
    return value
