"""Budget approval is conditional; missing or changed admission stays blocked."""
import hashlib
import json
from pathlib import Path

import pytest

from tools.q121_runtime.wfo163_resources import STUDY_SECONDS, study_policy, validate_study_command


def fixture(root):
    original = Path(__file__).resolve().parents[2]/"docs/upgrades/q121-16-3/study_resource_amendment.json"
    path = root/"docs/upgrades/q121-16-3/study_resource_amendment.json"
    path.parent.mkdir(parents=True)
    path.write_bytes(original.read_bytes())
    lane = root/".maturin/q121-16-3/attempt-001"
    lane.mkdir(parents=True)
    return path, lane


def test_budget_approval_does_not_authorize_missing_admission(tmp_path):
    fixture(tmp_path)
    with pytest.raises(FileNotFoundError):
        study_policy(tmp_path, "q121-16-3", "carry-mode4")


@pytest.mark.parametrize("name,maximum", STUDY_SECONDS.items())
def test_exact_admission_and_owner_budget_bind_each_study(tmp_path, name, maximum):
    path, lane = fixture(tmp_path)
    witness = lane/"proof.json"
    witness.write_text("{}")
    admission = dict(status="ADMITTED_LOCAL_Q121163_ONLY",
        owner_amendment_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        input_sha256={str(witness.relative_to(tmp_path)):hashlib.sha256(witness.read_bytes()).hexdigest()},
        source_pins="source-pins.json")
    (lane/"final-study-admission-v1.json").write_text(json.dumps(admission))
    assert study_policy(tmp_path, "q121-16-3", name)["maximum_seconds"] == maximum
    witness.write_text('{"changed":true}')
    with pytest.raises(ValueError, match="dependency changed"):
        study_policy(tmp_path, "q121-16-3", name)


def test_other_phase_and_unknown_class_cannot_borrow_long_guard(tmp_path):
    for phase, name in (("q121-16-4", "carry-mode4"), ("q121-16-3", "other")):
        with pytest.raises(ValueError, match="unregistered"):
            study_policy(tmp_path, phase, name)


def test_long_guard_cannot_be_borrowed_by_a_different_recipe_or_command():
    command = ["python", "-m", "tools.q121_runtime.wfo163_study", "--recipe", "ta",
        "--mode", "mode4", "--output", "/tmp/not-executed"]
    validate_study_command(command, "ta-mode4")
    with pytest.raises(ValueError, match="differs"):
        validate_study_command(command, "carry-mode4")
    with pytest.raises(ValueError, match="entrypoint"):
        validate_study_command(["python", "other.py"], "ta-mode4")
