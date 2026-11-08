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
