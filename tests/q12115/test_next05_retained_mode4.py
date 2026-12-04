"""Cold metrics and result retention from one bounded public Mode 4 study."""

import json
import os
from pathlib import Path

import optuna
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.endpoint import format_metrics_report
from quantbt.optimization.meta_selection.common import wire
from quantbt.walkforward import WalkForwardEngine
from tests.q12115.test_wfo_contracts import PERIODS, _assert_complete_work, _bars, _run_study


def _work_witness(metadata):
    cache = metadata["prepared_scoring_cache"]
    native = cache["native_prepared_wfo"]
    return wire({
        "prepared_work": {
            "released_after_run": cache["released_after_run"],
            **{field: native[field] for field in (
                "workers", "native_batches", "native_rows", "native_scored_bars", "native_boundary_calls",
                "fallback_batches", "fallback_rows",
            )},
        },
        "sampler_studies": [
            {field: study[field] for field in (
                "study_id", "recipe", "optuna_version", "seed", "is_cutoff", "space_identity",
                "attempts", "states", "rows", "ask_tell_digest",
            )}
            for study in metadata["sampler_studies"]
        ],
    })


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
    work_witness = _work_witness(metadata)
    prepared = work_witness["prepared_work"]
    assert prepared["released_after_run"] is True
    assert prepared["workers"] == 1
    assert prepared["native_boundary_calls"] == prepared["native_batches"] > 0
    assert prepared["fallback_batches"] == prepared["fallback_rows"] == 0
    assert [len(study["rows"]) for study in work_witness["sampler_studies"]] == [2, 2]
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
    assert _work_witness(result.metadata["walk_forward"]) == work_witness

    payload = {
        **work_witness,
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
    readback = json.loads(retained.read_text())
    assert readback["report"] == rendered
    assert {field: readback[field] for field in work_witness} == work_witness
    witness = os.environ.get("QBT_NEXT05_WITNESS")
    if witness:
        Path(witness).write_text(serialized + "\n")
