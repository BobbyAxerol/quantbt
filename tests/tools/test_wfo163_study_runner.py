"""Small cold/fake runner checks; no optimizer or financial engine invocation."""
from copy import deepcopy
from dataclasses import dataclass
import json
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt.core.research_audit import ColumnarResearchTableV1
from quantbt.core.results import BacktestResultV2
from tools.q121_runtime import wfo163_study as study
from tools.q121_runtime import wfo163_study_reporting as reporting
from tools.q121_runtime.wfo163_study_archive import StudyEvidenceArchive


@pytest.mark.parametrize("mode,trials,schedule,metric", [
    ("mode4", 128, "per_fold_causal", "is_only_robust"),
    ("mode5", 256, "global", "full_robust"),
])
def test_public_endpoint_preserves_frozen_search(mode, trials, schedule, metric):
    endpoint = study.make_endpoint("ta", mode, None)
    wf = endpoint.config.walkforward_config
    assert wf.optuna_trials == trials and wf.random_seed == 731
    assert wf.optimization_schedule == schedule and wf.candidate_selection_metric == metric
    assert wf.optuna_early_stopping is None and wf.sampler_config is None
    assert wf.sampler_warm_start == () and wf.is_subperiods == 1
    assert wf.train_window == "730D" and wf.split_frequency == "monthly"
    assert wf.metadata["research_retention"] == "full_trial_ledger"
    assert wf.metadata["financial_retention"] == "score"
    assert (wf.meta_selection.mode == "active" if mode == "mode4" else wf.meta_selection is None)


def test_mode5_original_account_and_replay_share_full_development_scope():
    from quantbt.walkforward import WalkForwardEngine
    endpoint = study.make_endpoint("ta", "mode5", None)
    index = pd.date_range("2020-01-01T01:00Z", "2024-05-01T00:00Z", freq="h")
    def unused_scorer(**kwargs):
        pytest.fail("calendar construction must not execute a scorer")
    folds = WalkForwardEngine(strategy=object(), config=endpoint.config.walkforward_config,
        scorer=unused_scorer).build_folds(index)
    assert len(folds) == 1
    assert folds[0].train_index.equals(index) and folds[0].test_index.equals(index)


def test_output_rejects_noncanonical_existing_and_nested(tmp_path, monkeypatch):
    monkeypatch.setattr(study, "LANE", tmp_path)
    assert study.output_path(tmp_path/"new") == tmp_path/"new"
    for path in (tmp_path, tmp_path/"a/../b", tmp_path/"nested/child"):
        with pytest.raises(ValueError):
            study.output_path(path)
    (tmp_path/"link").symlink_to(tmp_path/"missing")
    with pytest.raises(ValueError):
        study.output_path(tmp_path/"link")


def artifact(rows):
    chunk = ColumnarResearchTableV1.from_records(table_name="trials", chunk_id="trials:0", records=rows)
    return SimpleNamespace(chunks=lambda name: (chunk,))


def test_mode5_attempts_exclude_retained_legacy_analysis():
    rows = [dict(record_ordinal=i, trial_id=i, study_id=0 if i % 2 else -1,
        status="pruned" if i % 2 else "complete") for i in range(256)]
    rows.append(dict(rows[0], record_ordinal=256))
    report = reporting.check_attempts(artifact(rows), "mode5", ())
    assert report["attempts"] == 256
    assert report["separately_retained_post_search_rows"] == 1
    with pytest.raises(AssertionError, match="incomplete"):
        reporting.check_attempts(artifact(rows[1:]), "mode5", ())


def test_mode4_requires_all_attempts_in_each_fold():
    rows = [dict(record_ordinal=i, trial_id=i, study_id=fold, status="pruned")
        for fold in (0, 1) for i in range(128)]
    folds = [SimpleNamespace(fold_id=i) for i in (0, 1)]
    assert reporting.check_attempts(artifact(rows), "mode4", folds)["attempts"] == 256
    with pytest.raises(AssertionError):
        reporting.check_attempts(artifact(rows[:-1]), "mode4", folds)


def test_raw_numeric_buffers_and_nonfinite_values_survive_xz(tmp_path):
    @dataclass
    class Numeric:
        array: np.ndarray
        objective: float
    archive = StudyEvidenceArchive(tmp_path/"evidence", maximum_bytes=1024**2, codec="xz")
    raw = np.array([float("nan"), float("inf"), -0.], dtype=np.float64)
    reporting.retain(archive, "numeric", Numeric(raw, -float("inf")))
    restored = archive.read("numeric").to_records()[0]["payload"]
    assert restored["array"].tobytes() == raw.tobytes()
    assert restored["objective"] == -float("inf")
    reporting.save(tmp_path/"report.json", dict(undefined=float("nan")))
    assert json.loads((tmp_path/"report.json").read_text())["undefined"]["value"] == "nan"


def test_mixed_pandas_columns_retain_strings_timestamps_and_explicit_nulls(tmp_path):
    frame = pd.DataFrame({"side": ["buy", pd.NA], "at": [pd.Timestamp("2022-01-01T00:00Z"), pd.NaT],
        "fee": [1., float("nan")]})
    archive = StudyEvidenceArchive(tmp_path/"evidence", maximum_bytes=1024**2, codec="xz")
    reporting.retain(archive, "fills-report", frame)
    payload = archive.read("fills-report").to_records()[0]["payload"]
    assert payload["data"][0]["items"] == ("buy", {"pandas_null": "NA"})
    assert payload["data"][1]["items"][0] == pd.Timestamp("2022-01-01T00:00Z")
    assert payload["data"][1]["items"][1] == {"pandas_null": "NaT"}
    assert np.isnan(payload["data"][2][1])


def test_retention_identity_differences_do_not_override_economic_parity():
    native = SimpleNamespace(**{k: np.array([1.]) for k in reporting.NATIVE_ECONOMICS})
    score = SimpleNamespace(**{k: np.array([2.]) for k in reporting.SCORE_ECONOMICS})
    left = SimpleNamespace(native=native, score=score)
    right = deepcopy(left)
    left.score.source_identity, right.score.source_identity = "score", "audit"
    assert reporting.account_parity(left, right)["status"] == "PASS"
    right.score.nav[0] += 1.
    with pytest.raises(AssertionError):
        reporting.account_parity(left, right)


def test_literal_ta_result_retains_account_and_uses_declared_fields(tmp_path):
    index = pd.date_range("2022-01-01", periods=2, freq="h", tz="UTC")
    path = pd.Series([20000., 19999.], index=index)
    result = BacktestResultV2(equity=path, returns=path.pct_change(),
        positions=pd.DataFrame({"Position_ETHUSDT": [0., 1.]}, index=index),
        closes=pd.DataFrame({"ETHUSDT": [100., 101.]}, index=index),
        symbols=["ETHUSDT"], initial_capital=20000.,
        fees=pd.Series([0., 1.], index=index), funding=pd.Series(0., index=index))
    archive = StudyEvidenceArchive(tmp_path/"evidence", maximum_bytes=1024**2, codec="xz")
    reporting.retain_account(archive, "ta", result)
    payload = archive.read("ta").to_records()[0]["payload"]
    assert payload["equity"]["values"].tobytes() == path.to_numpy().tobytes()
    assert payload["fills"] == payload["orders"] == payload["trades"] == ()
    assert reporting.account_parity(result, deepcopy(result))["status"] == "PASS"


def test_support_counts_actual_activity_not_calendar_or_positive_sharpe():
    records = [dict(fold_id=i, meta_proposal_uses_past_matured_forward=True, matured_origins=12)
        for i in range(13)]
    rows = [dict(status="OBSERVED", fold_id=str(i),
        origin=(pd.Timestamp("2022-01-01T00:00Z")+pd.DateOffset(months=i)).isoformat(),
        policies={p:dict(measurement_status="VALID", observations=dict(
            selected_forward=dict(activity_count=1, raw_sharpe=-2.))) for p in ("native", "applied")})
        for i in range(13)]
    detail = dict(payload=dict(rows=rows))
    assert reporting.support_counts(detail, records)["status"] == "SUPPORTED_DESCRIPTIVE_ONLY"
    cold = [dict(r, meta_proposal_uses_past_matured_forward=r["fold_id"] >= 10) for r in records]
    report = reporting.support_counts(detail, cold)
    assert report["paired_origins"] == 13 and report["learned_paired_origins"] == 3
    assert report["status"] == "INCONCLUSIVE"
    rows[-1]["policies"]["applied"]["observations"]["selected_forward"]["activity_count"] = 0
    assert reporting.support_counts(detail, records)["status"] == "INCONCLUSIVE"


def test_fake_replay_archives_both_accounts_before_parity_failure(tmp_path, monkeypatch):
    archive = StudyEvidenceArchive(tmp_path/"evidence", maximum_bytes=1024**2, codec="xz")
    events = []
    monkeypatch.setattr(study, "execute_window", lambda *a, **k: SimpleNamespace())
    monkeypatch.setattr(study, "retain_account", lambda a, label, r: events.append(label))
    def fail(*args):
        assert events == ["fake:score", "fake:audit"]
        raise AssertionError("parity")
    monkeypatch.setattr(study, "account_parity", fail)
    endpoint = study.make_endpoint("ta", "mode4", None)
    with pytest.raises(AssertionError, match="parity"):
        study.replay("ta", endpoint, None, None, "fake", archive, None, tmp_path)
    assert (tmp_path/"fake-archive.json").is_file()


def test_fake_preparation_failure_retains_receipt(tmp_path, monkeypatch):
    monkeypatch.setattr(study, "LANE", tmp_path)
    def fail(*args, **kwargs):
        raise RuntimeError("fixture preparation failed")
    monkeypatch.setattr(study, "prepare", fail)
    with pytest.raises(RuntimeError):
        study.run("ta", "mode4", tmp_path/"failed")
    receipt = json.loads((tmp_path/"failed/failure.json").read_text())
    assert receipt["status"] == "FAIL_RETAINED"
    assert receipt["checkpoint_recovery"] == "NOT_PROVIDED"
