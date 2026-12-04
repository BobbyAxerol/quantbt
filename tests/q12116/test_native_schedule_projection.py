"""Native-only projection never feeds future outcomes to the coordinator."""
from copy import deepcopy
import hashlib
import json

import pandas as pd
import pytest

from tools.q121_runtime.apf166_schedule import project


def fixture():
    rows = []
    for i in range(28):
        cutoff = pd.Timestamp("2022-01-01", tz="UTC") + pd.DateOffset(months=i)
        params = {"channel_bars": 36, "stop_atr_mult": 1.75}
        identity = hashlib.sha256(json.dumps(params, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        rows.append(dict(fold_id=str(i), task_id=f"task-{i}", revision_id=f"rev-{i}", origin=cutoff.isoformat(),
            is_start=(cutoff-pd.Timedelta(days=730)).isoformat(), is_end=(cutoff-pd.Timedelta(1, "ns")).isoformat(),
            forward_start=(cutoff+pd.Timedelta(hours=1)).isoformat(),
            forward_end=(cutoff+pd.DateOffset(months=1)-pd.Timedelta(1, "ns")).isoformat(),
            decision_clock=dict(clock_mode="historical_replay", cutoff=cutoff.isoformat(),
                sealed=(cutoff+pd.Timedelta(1, "ns")).isoformat(),
                first_forward_action=(cutoff+pd.Timedelta(hours=1)).isoformat(), outcome_available="FUTURE"),
            policies=dict(native=dict(params=params, params_identity=identity, candidate_id=f"candidate-{i}",
                evaluation_id=f"evaluation-{i}", objective=999, observations={"FORWARD": 1}),
                applied=dict(params={"wrong": True}))))
    return {"rows": rows}


def test_exact_24_native_schedules_without_outcomes_or_applied_params():
    result = project(fixture())
    assert len(result) == 24 and result[-1]["fold_id"] == "23"
    assert result[0]["params"] == {"channel_bars": 36, "stop_atr_mult": 1.75}
    assert "observations" not in result[0] and "objective" not in result[0]
    assert "outcome_available" not in result[0]["decision_clock"]


def test_forward_mutation_does_not_change_native_schedule():
    data = fixture()
    before = project(data)
    for row in data["rows"]:
        row["policies"]["native"]["observations"] = {"FORWARD": -1000000}
        row["policies"]["applied"] = {"params": {"channel_bars": 1000}}
    assert project(data) == before


@pytest.mark.parametrize("reason", ["params", "identity", "late_seal", "wrong_month", "early_forward", "duplicate_fold", "missing_fold"])
def test_invalid_schedule_blocks(reason):
    data = deepcopy(fixture())
    row = data["rows"][0]
    if reason == "params":
        row["policies"]["native"]["params"]["channel_bars"] = 37
    elif reason == "identity":
        row["policies"]["native"]["params_identity"] = "wrong"
    elif reason == "late_seal":
        row["decision_clock"]["sealed"] = "2022-01-01T02:00:00+00:00"
    elif reason == "wrong_month":
        row["decision_clock"]["cutoff"] = "2021-01-01T00:00:00+00:00"
    elif reason == "early_forward":
        row["forward_start"] = row["decision_clock"]["cutoff"]
    elif reason == "duplicate_fold":
        data["rows"][1]["fold_id"] = "0"
    else:
        data["rows"].pop()
    with pytest.raises(ValueError):
        project(data)
