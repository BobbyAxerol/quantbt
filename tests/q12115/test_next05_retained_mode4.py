"""Cold metrics and result retention from one bounded public Mode 4 study."""

import json
import os
from pathlib import Path

import optuna
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.endpoint import format_metrics_report
from quantbt.walkforward import WalkForwardEngine
from tests.q12115.test_wfo_contracts import PERIODS, _assert_complete_work, _bars, _run_study


def test_live_mode4_retains_money_trials_and_renders_cold(monkeypatch, tmp_path):
    output = _run_study(
        _bars(periods=PERIODS), mode="mode_4_is_only_robust",
        schedule="per_fold_causal", native_policy="require",
    )
    _assert_complete_work(output, native_policy="require")
    result = output.result
    metadata = result.metadata["walk_forward"]
    audit = metadata["research_audit"]
    assert [study["attempts"] for study in metadata["sampler_studies"]] == [2, 2]
    assert metadata["prepared_scoring_cache"]["released_after_run"]
    retained_paths = {
        field: getattr(result, field).copy(deep=True)
        for field in ("equity", "positions", "fees", "funding")
    }
    trials = audit.legacy_exports()["trial_table_full"]
    money = audit.to_pandas("financial_path")
    rendered = format_metrics_report(result.full_report(scope="full"))
    assert len(trials) > 0 and len(money) == len(result.equity)
    assert rendered.strip()

    def unexpected(*args, **kwargs):
        pytest.fail("retained result readback executed another strategy or search")

    for owner, method in (
        (QuantBTEndpoint, "simulate"), (QuantBTEndpoint, "backtest"),
        (WalkForwardEngine, "run"), (optuna, "create_study"),
    ):
        monkeypatch.setattr(owner, method, unexpected)

    audit.clear_materialized()
    pd.testing.assert_frame_equal(audit.legacy_exports()["trial_table_full"], trials)
    pd.testing.assert_frame_equal(audit.to_pandas("financial_path"), money)
    assert format_metrics_report(result.full_report(scope="full")) == rendered
    for field, original in retained_paths.items():
        assert getattr(result, field).equals(original)

    payload = {
        "attempts": [study["attempts"] for study in metadata["sampler_studies"]],
        "ask_tell": output.order,
        "economics": {
            field: json.loads(path.to_json(date_format="iso", double_precision=15))
            for field, path in retained_paths.items()
        },
        "retained_rows": {"trials": len(trials), "financial_path": len(money)},
        "report": rendered,
    }
    serialized = json.dumps(payload, sort_keys=True, allow_nan=False)
    retained = tmp_path / "retained-result.json"
    retained.write_text(serialized + "\n")
    assert json.loads(retained.read_text())["report"] == rendered
    witness = os.environ.get("QBT_NEXT05_WITNESS")
    if witness:
        Path(witness).write_text(serialized + "\n")
