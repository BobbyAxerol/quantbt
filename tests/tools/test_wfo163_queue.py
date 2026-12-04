"""No financial work: simulated supervisors cannot skip failure or restart work."""
import json
from types import SimpleNamespace

import pytest

from tools.q121_runtime import wfo163_study_queue as queue


@pytest.mark.parametrize("failure", [False, True])
def test_serial_queue_keeps_four_budgets_and_stops_on_first_failure(tmp_path, monkeypatch, failure):
    lane, calls = tmp_path/"lane", []
    root = lane/"queue"
    root.mkdir(parents=True)
    monkeypatch.setattr(queue, "ROOT", tmp_path)
    monkeypatch.setattr(queue, "LANE", lane)
    monkeypatch.setattr(queue, "QUEUE", root)
    monkeypatch.setattr(queue, "study_policy", lambda *a: {})
    monkeypatch.setattr(queue, "previous_failure", lambda: dict(elapsed_seconds=6.56))

    class Child:
        def __init__(self, command, **kwargs):
            calls.append(command)
            self.returncode = 1 if failure and len(calls) == 2 else 0
            name = command[command.index("--name")+1]
            path = lane/name
            path.mkdir()
            (path/"receipt.json").write_text(json.dumps(dict(
                status="FAIL_RETAINED" if self.returncode else "PASS", wall_seconds=.1)))

        def wait(self, timeout=None):
            return self.returncode

        def poll(self):
            return self.returncode

    monkeypatch.setattr(queue.subprocess, "Popen", Child)
    cleanup = []
    def finish(command, **kwargs):
        cleanup.append(command)
        return SimpleNamespace(returncode=0)
    monkeypatch.setattr(queue.subprocess, "run", finish)
    assert queue.run() == (1 if failure else 0)
    assert len(calls) == (2 if failure else 4)
    for command, key in zip(calls, queue.ORDER):
        assert command[command.index("--study-class")+1] == key
        assert int(command[command.index("--timeout")+1]) == queue.STUDY_SECONDS[key]
        assert command[command.index("--candidate-revision")+1] == "5"
    assert len(cleanup) == 1 and "cleanup161" in cleanup[0][2]
    final = json.loads((root/"terminal-receipt.json").read_text())
    assert final["later_phase"] == "NOT_STARTED" and final["publication"] == "NOT_AUTHORIZED"
    assert final["status"] == ("STOPPED_FAILURE_RETAINED_NO_AUTOMATIC_RETRY" if failure
        else "STUDIES_COMPLETE_PENDING_PHASE_REVIEW")
    with pytest.raises(FileExistsError):
        queue.run()


@pytest.mark.parametrize("mutation", [None, "cleanup", "message", "evidence", "duration"])
def test_successor_requires_reviewed_early_failure_not_a_general_retry(tmp_path, monkeypatch, mutation):
    monkeypatch.setattr(queue, "LANE", tmp_path)
    previous = tmp_path/"public-study-queue-v1"
    previous.mkdir()
    state = dict(status="STOPPED_FAILURE_RETAINED_NO_AUTOMATIC_RETRY", cleanup_exit_code=0,
        completed=[dict(study="ta-mode4", status="FAIL_RETAINED")], elapsed_seconds=6.56)
    failure = dict(error_type="ValueError", message="No trials are completed yet.", archive=dict(row_count=0))
    if mutation == "cleanup": state["cleanup_exit_code"] = 1
    if mutation == "duration": state["elapsed_seconds"] = 3600
    if mutation == "message": failure["message"] = "different financial failure"
    if mutation == "evidence": failure["archive"]["row_count"] = 128
    (previous/"terminal-receipt.json").write_text(json.dumps(state))
    output = tmp_path/"public-study-ta-mode4-v1"
    output.mkdir()
    (output/"failure.json").write_text(json.dumps(failure))
    if mutation is None:
        assert queue.previous_failure() == state
    else:
        with pytest.raises(ValueError):
            queue.previous_failure()
