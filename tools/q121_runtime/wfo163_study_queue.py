"""Serial admitted public studies with immutable child receipts and terminal cleanup."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
from time import monotonic

from tools.q121_runtime.wfo163_resources import STUDY_SECONDS, study_policy

ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-16-3/attempt-001"
ATTEMPT = 2
QUEUE = LANE/f"public-study-queue-v{ATTEMPT}"
PYTHON = "/root/bobby/pool_alpha/.venv/bin/python"
ORDER = ("ta-mode4", "ta-mode5", "carry-mode4", "carry-mode5")


def save(path, payload):
    with path.open("x") as stream:
        json.dump(payload, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")


def status(payload):
    temporary = QUEUE/"status-next.json"
    with temporary.open("w") as stream:
        json.dump(payload, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    temporary.replace(QUEUE/"status.json")


def run_studies(state, started, outcomes):
    active = None
    try:
        for key in ORDER:
            study_policy(ROOT, "q121-16-3", key)
            remaining = 64800-state.get("prior_elapsed_seconds", 0)-(monotonic()-started)
            if remaining < STUDY_SECONDS[key]:
                state.update(status="STOPPED_QUEUE_BUDGET_RETAINED", current=key)
                return
            recipe, mode = key.split("-")
            label = f"public-study-{key}-{ATTEMPT:02d}"
            state["current"] = key
            status(state)
            command = [PYTHON, "tools/q121_runtime/qualify.py", "--phase", "q121-16-3",
                "--name", label, "--candidate", "--candidate-revision", "5", "--study-class", key,
                "--timeout", str(STUDY_SECONDS[key]), "--", PYTHON, "-m",
                "tools.q121_runtime.wfo163_study", "--recipe", recipe, "--mode", mode,
                "--output", str(LANE/f"public-study-{key}-v{ATTEMPT}")]
            with (QUEUE/(key+"-supervisor.log")).open("x") as log:
                active = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                    stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
                try:
                    active.wait(timeout=min(remaining, STUDY_SECONDS[key]+60))
                except subprocess.TimeoutExpired:
                    os.killpg(active.pid, signal.SIGTERM)
                    try:
                        active.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        os.killpg(active.pid, signal.SIGKILL)
                        active.wait()
            path = LANE/label/"receipt.json"
            receipt = json.loads(path.read_text()) if path.is_file() else {"status":"FAIL_MISSING_CHILD_RECEIPT"}
            row = dict(study=key, child_exit_code=active.returncode, receipt=str(path.relative_to(ROOT)),
                status=receipt["status"], wall_seconds=receipt.get("wall_seconds"))
            active = None
            outcomes.append(row)
            save(QUEUE/(key+"-completion.json"), row)
            if row["child_exit_code"] != 0 or receipt["status"] != "PASS":
                state["status"] = "STOPPED_FAILURE_RETAINED_NO_AUTOMATIC_RETRY"
                return
        state["status"] = "STUDIES_COMPLETE_PENDING_PHASE_REVIEW"
    except BaseException as error:
        state.update(status="STOPPED_EXCEPTION_RETAINED", error_type=type(error).__name__, reason=str(error))
    finally:
        if active is not None and active.poll() is None:
            os.killpg(active.pid, signal.SIGTERM)
            try:
                active.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(active.pid, signal.SIGKILL)
                active.wait()


def run():
    started, outcomes = monotonic(), []
    state = dict(schema="quantbt.q121163.study_queue.v1", status="RUNNING",
        pid=os.getpid(), started_utc=datetime.now(timezone.utc).isoformat(),
        order=ORDER, completed=outcomes, current=None, phase="Q121-16.3",
        later_phase="NOT_STARTED", publication="NOT_AUTHORIZED")
    state.update(prior_elapsed_seconds=previous_failure()["elapsed_seconds"],
        recovery="FRESH_AFTER_LOGGING_FIX_NOT_CHECKPOINT_RESTORE")
    save(QUEUE/"run-owner.json", dict(pid=os.getpid(), started_utc=state["started_utc"]))
    status(state)
    run_studies(state, started, outcomes)
    state.update(completed=outcomes, elapsed_seconds=monotonic()-started)
    status(state)
    # The supervisor does not import native/CMA-ES or hold scratch descriptors.
    # Child owners have exited; cleanup still independently checks host owners.
    cleanup = [PYTHON, "-m", "tools.q121_runtime.cleanup161", "--phase", "q121-16-3",
        "--label", f"public-studies-{ATTEMPT:02d}", "--execute"]
    with (QUEUE/"terminal-cleanup.log").open("x") as log:
        finished = subprocess.run(cleanup, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    state["cleanup_exit_code"] = finished.returncode
    state["phase_exit"] = "NOT_AUTOMATICALLY_GRANTED_REVIEW_ACTUAL_SUPPORT_AND_RESULTS"
    save(QUEUE/"terminal-receipt.json", state)
    status(state)
    return 0 if state["status"] == "STUDIES_COMPLETE_PENDING_PHASE_REVIEW" and finished.returncode == 0 else 1


def launch():
    previous_failure()
    for key in ORDER:
        study_policy(ROOT, "q121-16-3", key)
    QUEUE.mkdir(exist_ok=False)
    command = [PYTHON, "-m", "tools.q121_runtime.wfo163_study_queue", "--run"]
    with (QUEUE/"supervisor.log").open("x") as log:
        child = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
            stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1",
                MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", NUMBA_NUM_THREADS="1"))
    value = dict(status="LAUNCHED_ADMITTED_QUEUE_NOT_COMPLETED", pid=child.pid,
        command=command, scope="Q121-16.3_ONLY", queue=str(QUEUE.relative_to(ROOT)))
    save(QUEUE/"launch.json", value)
    print(json.dumps(value, sort_keys=True))


def previous_failure():
    """Only the retained first-attempt logger failure authorizes this successor."""
    prior = LANE/"public-study-queue-v1/terminal-receipt.json"
    value = json.loads(prior.read_text())
    completed = value["completed"]
    if (value["status"] != "STOPPED_FAILURE_RETAINED_NO_AUTOMATIC_RETRY"
            or value["cleanup_exit_code"] != 0 or len(completed) != 1
            or completed[0]["study"] != "ta-mode4" or completed[0]["status"] != "FAIL_RETAINED"
            or not 0 <= value["elapsed_seconds"] < 30):
        raise ValueError("queue successor requires the exact retained early logger failure")
    failure = json.loads((LANE/"public-study-ta-mode4-v1/failure.json").read_text())
    if (failure["error_type"] != "ValueError" or failure["message"] != "No trials are completed yet."
            or failure["archive"]["row_count"] != 0):
        raise ValueError("not the reviewed no-completed-trials failure")
    return value


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--launch", action="store_true")
    group.add_argument("--run", action="store_true")
    args = parser.parse_args()
    if args.launch:
        launch()
    else:
        def interrupted(_number, _frame):
            raise InterruptedError("owned queue interrupted")
        signal.signal(signal.SIGTERM, interrupted)
        raise SystemExit(run())
