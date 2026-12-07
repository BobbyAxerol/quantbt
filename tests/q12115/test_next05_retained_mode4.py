"""Cold metrics and result retention from one bounded public Mode 4 study."""

import json
import os
from hashlib import sha256
from pathlib import Path

import optuna
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.native_wfo_public import NativePreparedPublicWfoScorerV1
from quantbt.core.research_audit import _canonical_bytes
from quantbt.core.research_audit_artifact import ResearchAuditArtifactV1
from quantbt.endpoint import format_metrics_report
from quantbt.optimization.meta_selection.common import wire
from quantbt.optimization.work_capture import capture_actual_work
from quantbt.walkforward import WalkForwardEngine
from tests.q12115.test_wfo_contracts import PERIODS, _assert_complete_work, _bars, _run_study
from tools.q121_runtime.wfo163_study_archive import StudyEvidenceArchive, chunk_payload
from tools.q121_runtime.wfo163_study_reporting import TA_ECONOMICS, retain, retain_account, values


def _mode4():
    return _run_study(_bars(periods=PERIODS), mode="mode_4_is_only_robust",
                      schedule="per_fold_causal", native_policy="require")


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


@pytest.mark.parametrize("stage,error_type", (
    ("score", RuntimeError), ("score", KeyboardInterrupt), ("archive", RuntimeError),
), ids=("score-failure", "score-interrupted", "post-run-archive-failure"))
def test_live_mode4_releases_prepared_state_on_failure(monkeypatch, stage, error_type):
    failure = error_type("registered study fault")
    calls = []
    score_batch = NativePreparedPublicWfoScorerV1.score_batch
    close = NativePreparedPublicWfoScorerV1.close

    def observed_score(scorer, tasks):
        metrics = score_batch(scorer, tasks)
        assert metrics and not scorer._state.runtime.closed
        calls.append((scorer, scorer._state.runtime))
        if stage == "score":
            raise failure
        return metrics

    def fail_archive(audit, result):
        assert len(result.equity) == PERIODS
        raise failure

    def observed_close(scorer):
        close(scorer)
        if stage == "archive":
            raise OSError("registered cleanup fault after native release")

    monkeypatch.setattr(NativePreparedPublicWfoScorerV1, "score_batch", observed_score)
    monkeypatch.setattr(NativePreparedPublicWfoScorerV1, "close", observed_close)
    if stage == "archive":
        monkeypatch.setattr(ResearchAuditArtifactV1, "finalize_financial", fail_archive)

    with pytest.raises(error_type) as caught:
        _mode4()
    assert caught.value is failure
    assert len(calls) == (1 if stage == "score" else 5)
    assert all(scorer._state is None and runtime.closed for scorer, runtime in calls)
    if stage == "archive":
        assert caught.value.__notes__ == ["WFO prepared state cleanup failed: OSError"]


@pytest.mark.parametrize("failure", ("cancel", "unreturned", "short"))
def test_live_mode4_keeps_native_work_when_no_score_returns(monkeypatch, failure):
    error = LookupError("registered lost metric return")
    score_batch = NativePreparedPublicWfoScorerV1.score_batch

    def canceled_batch(scorer, tasks):
        scorer._state.runtime.cancel("registered cancel before dispatch")
        return score_batch(scorer, tasks)

    def lose_return(*args, **kwargs):
        raise error

    def short_batch(scorer, tasks):
        return score_batch(scorer, tasks)[:-1]

    if failure == "cancel":
        monkeypatch.setattr(NativePreparedPublicWfoScorerV1, "score_batch", canceled_batch)
    elif failure == "unreturned":
        monkeypatch.setattr("quantbt.backends.native_prepared_evaluation._adapt_native_score_columns", lose_return)
    else:
        monkeypatch.setattr(NativePreparedPublicWfoScorerV1, "score_batch", short_batch)
    with capture_actual_work(run_id=f"mode4-{failure}", producer_revision="a" * 64,
                             lineage=True, legacy=True) as capture:
        with pytest.raises(LookupError if failure == "unreturned" else RuntimeError) as caught:
            _mode4()
    bridge, = capture.legacy_snapshot().records
    assert bridge.closed and bridge.execution_crossings == 1
    assert bridge.request.route == "rust_prepared_batch"
    assert bridge.rows_complete and bridge.native_work.capture_complete
    tasks = {task.id: task for task in capture.source_plan_snapshot().logical_tasks}
    ledger = capture.legacy_work_ledger_snapshot()
    rows = [unit for unit in ledger.units if unit.kind == "native_row"]
    assert len(rows) == len(bridge.task_ids) > 0
    if failure == "cancel":
        assert "prepared native WFO scoring failed" in str(caught.value)
        assert {tasks[task_id].outcome for task_id in bridge.task_ids} == {"CANCELLED"}
        assert {unit.outcome for unit in rows} == {"CANCELLED"}
        assert all(row.account_starts == 0 and row.scored_bars == 0 for row in bridge.native_work.rows)
    else:
        if failure == "unreturned":
            assert caught.value is error
        else:
            assert str(caught.value) == "walk-forward scorer returned a metric row count different from its task batch"
        assert {tasks[task_id].outcome for task_id in bridge.task_ids} == {"PARTIAL"}
        assert {unit.outcome for unit in rows} == {"COMPLETE"}
        assert all(row.account_starts == 1 and row.scored_bars > 0 for row in bridge.native_work.rows)
        assert not ledger.metadata()["coverage_complete"]


def test_live_mode4_retains_money_trials_and_renders_cold(monkeypatch, tmp_path):
    closures = []
    close = NativePreparedPublicWfoScorerV1.close

    def observed_close(scorer):
        state = scorer._state
        if state is not None:
            assert not state.runtime.closed
        close(scorer)
        if state is not None:
            assert state.runtime.closed
            assert scorer._state is None
            closures.append(scorer)

    monkeypatch.setattr(NativePreparedPublicWfoScorerV1, "close", observed_close)
    with capture_actual_work(run_id="mode4-retained", producer_revision="a" * 64,
                             lineage=True, legacy=True) as capture:
        output = _mode4()
    source_plan = capture.source_plan_snapshot()
    ledger = capture.legacy_work_ledger_snapshot().metadata()
    assert source_plan.capture_closed
    assert all(task.outcome == "COMPLETE" for task in source_plan.logical_tasks
               if task.disposition == "PHYSICAL")
    assert ledger["coverage_complete"], ledger["reasons"]
    (tmp_path / "r3-d-wfo-work.json").write_text(json.dumps(ledger, sort_keys=True, allow_nan=False))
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
    report = result.full_report(scope="full")
    rendered = format_metrics_report(report)
    assert len(trials) > 0 and len(money) == len(result.equity)
    assert rendered.strip()
    assert len(closures) == 1
    used, = closures
    fresh = NativePreparedPublicWfoScorerV1(config=used.config, target_mode=used.target_mode,
                                           wf_config=used.wf_config)
    for scorer in (used, fresh):
        before = scorer.metadata()
        scorer.close()
        scorer.close()
        assert scorer.metadata() == before
    assert closures == [used]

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

    # Qualify the configured public retention, including both legacy aliases,
    # without elevating compact score/finance output to fill-audit authority.
    workflow = result.metadata["walk_forward_result"]
    archive = StudyEvidenceArchive(tmp_path / "study-evidence", maximum_bytes=4 * 1024**2)
    chunks = {chunk.chunk_id: chunk for name in audit.table_names for chunk in audit.chunks(name)}
    assert {chunk.table_name for chunk in chunks.values()} == set(audit.table_names)
    for chunk in chunks.values():
        archive.append(chunk)
    retain_account(archive, "account", result)
    saved = dict(
        manifests=dict(run=audit.run_manifest, search=audit.search_space_manifest,
                       instrument=audit.instrument_manifest),
        retention=audit.plan.metadata(),
        folds=workflow.fold_table, fold_selection=metadata["fold_selection_table"],
        fold_boundaries=metadata["fold_boundary_table"],
        trial_alias=trials, candidate_alias=audit.legacy_exports()["candidate_table_full"],
        work=work_witness, report=report,
        feature_status="NOT_REQUESTED" if "meta_selection" not in metadata else "RETAINED",
    )
    assert saved["feature_status"] == "NOT_REQUESTED"
    assert len(saved["fold_selection"]) == len(workflow.folds) == 2
    retain(archive, "completed-result", saved)
    manifest = tmp_path / "study-manifest.json"
    manifest.write_text(json.dumps(archive.manifest(), sort_keys=True, allow_nan=False))
    restored = StudyEvidenceArchive.from_manifest(
        archive.root, manifest_path=manifest,
        manifest_sha256=sha256(manifest.read_bytes()).hexdigest(), maximum_bytes=4 * 1024**2,
    )
    assert set(restored.entries) == set(chunks) | {"account", "completed-result"}
    for key, original in chunks.items():
        assert _canonical_bytes(chunk_payload(restored.read(key))) == _canonical_bytes(chunk_payload(original))
    cold_account = restored.read("account").to_records()[0]["payload"]
    assert _canonical_bytes({field: cold_account[field] for field in TA_ECONOMICS}) == _canonical_bytes(
        {field: values(getattr(result, field)) for field in TA_ECONOMICS}
    )
    cold = restored.read("completed-result").to_records()[0]["payload"]
    assert _canonical_bytes(cold) == _canonical_bytes(values(saved))
    assert format_metrics_report(cold["report"]) == rendered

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
