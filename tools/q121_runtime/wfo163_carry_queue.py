"""Fresh Carry-only queue after explicit owner approval, not WFO recovery."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import signal
import subprocess
from time import monotonic

from .wfo163_oos_admit import prior_carry_run
from .wfo163_resources import study_policy
from .wfo163_study_queue import save


ROOT = Path(__file__).resolve().parents[2]
LANE = ROOT/".maturin/q121-16-3/attempt-001"
QUEUE = LANE/"public-study-queue-v3"
PYTHON = "/root/bobby/pool_alpha/.venv/bin/python"
ORDER = ("carry-mode4", "carry-mode5")


def status(payload):
    path = QUEUE/"status-next.json"
    with path.open("w") as stream:
        json.dump(payload, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write("\n")
    path.replace(QUEUE/"status.json")


def stop(child):
    if child is not None and child.poll() is None:
        os.killpg(child.pid, signal.SIGTERM)
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait()


def run():
    prior = prior_carry_run(ROOT)
    started, outcomes, child = monotonic(), [], None
    state = dict(schema="quantbt.q121163.carry_successor_queue.v1", status="RUNNING",
        pid=os.getpid(), started_utc=datetime.now(timezone.utc).isoformat(),
        phase="Q121-16.3", order=ORDER, completed=outcomes, current=None,
        later_phase="NOT_STARTED", publication="NOT_AUTHORIZED", **prior)
    save(QUEUE/"run-owner.json", dict(pid=state["pid"], started_utc=state["started_utc"]))
    status(state)
    try:
        for key in ORDER:
            policy = study_policy(ROOT, "q121-16-3", key, admission_revision=3)
            remaining = 64800-prior["prior_elapsed_seconds"]-(monotonic()-started)
            maximum = policy["maximum_seconds"]
            if remaining < maximum:
                state.update(status="STOPPED_QUEUE_BUDGET_RETAINED", current=key)
                break
            state["current"] = key
            status(state)
            mode = key.split("-")[1]
            label = f"public-study-{key}-03"
            command = [PYTHON, "tools/q121_runtime/qualify.py", "--phase", "q121-16-3",
                "--name", label, "--candidate", "--candidate-revision", "5", "--study-class", key,
                "--study-admission-revision", "3", "--timeout", str(maximum), "--", PYTHON,
                "-m", "tools.q121_runtime.wfo163_study", "--recipe", "carry", "--mode", mode,
                "--output", str(LANE/f"public-study-{key}-v3")]
            if key == "carry-mode4":
                command.append("--preserve-undefined-oos")
            with (QUEUE/(key+"-supervisor.log")).open("x") as log:
                child = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
                    stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
                try:
                    child.wait(timeout=min(remaining, maximum+60))
                except subprocess.TimeoutExpired:
                    stop(child)
            path = LANE/label/"receipt.json"
            receipt = json.loads(path.read_text()) if path.is_file() else dict(status="FAIL_MISSING_CHILD_RECEIPT")
            row = dict(study=key, child_exit_code=child.returncode, status=receipt["status"],
                wall_seconds=receipt.get("wall_seconds"), receipt=str(path.relative_to(ROOT)))
            child = None
            outcomes.append(row)
            save(QUEUE/(key+"-completion.json"), row)
            if row["child_exit_code"] != 0 or row["status"] != "PASS":
                state["status"] = "STOPPED_FAILURE_RETAINED_NO_AUTOMATIC_RETRY"
                break
        else:
            state["status"] = "STUDIES_COMPLETE_PENDING_PHASE_REVIEW"
    except BaseException as error:
        state.update(status="STOPPED_EXCEPTION_RETAINED", error_type=type(error).__name__, reason=str(error))
    finally:
        stop(child)
    state.update(completed=outcomes, elapsed_seconds=monotonic()-started,
        total_queue_elapsed_seconds=prior["prior_elapsed_seconds"]+monotonic()-started)
    status(state)
    cleanup = [PYTHON, "-B", "-m", "tools.q121_runtime.cleanup161", "--phase", "q121-16-3",
        "--label", "public-studies-03", "--execute"]
    with (QUEUE/"terminal-cleanup.log").open("x") as log:
        finished = subprocess.run(cleanup, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    state.update(cleanup_exit_code=finished.returncode,
        phase_exit="NOT_AUTOMATICALLY_GRANTED_REVIEW_ACTUAL_SUPPORT_AND_RESULTS")
    save(QUEUE/"terminal-receipt.json", state)
    status(state)
    return 0 if state["status"] == "STUDIES_COMPLETE_PENDING_PHASE_REVIEW" and finished.returncode == 0 else 1


def launch():
    prior_carry_run(ROOT)
    for key in ORDER:
        study_policy(ROOT, "q121-16-3", key, admission_revision=3)
    QUEUE.mkdir(exist_ok=False)
    command = [PYTHON, "-B", "-m", "tools.q121_runtime.wfo163_carry_queue", "--run"]
    with (QUEUE/"supervisor.log").open("x") as log:
        child = subprocess.Popen(command, cwd=ROOT, stdin=subprocess.DEVNULL,
            stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
            env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1",
                MKL_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", NUMBA_NUM_THREADS="1"))
    value = dict(status="LAUNCHED_ADMITTED_CARRY_QUEUE_NOT_COMPLETED", pid=child.pid,
        command=command, scope="Q121-16.3_ONLY", queue=str(QUEUE.relative_to(ROOT)))
    save(QUEUE/"launch.json", value)
    print(json.dumps(value, sort_keys=True))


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
            raise InterruptedError("owned Carry queue interrupted")
        signal.signal(signal.SIGTERM, interrupted)
        raise SystemExit(run())
