"""Authored maximum storage populations, never account or work attestation."""
from dataclasses import replace
from types import SimpleNamespace

from quantbt.optimization.financial_work_capture import (
    CALLS, FinancialBridgeRecord, FinancialCaptureSnapshot, NativeWorkBinding,
)
from quantbt.optimization.financial_work_ledger import build_financial_work_ledger
from quantbt.optimization.native_work_snapshot import NativeWorkSnapshotV1
from quantbt.optimization.work_capture import CapturedSpan, CaptureSnapshot
from quantbt.optimization.work_lineage import LineageSnapshot, LogicalTask, PhysicalAccount

REVISION, REQUEST, NATIVE = "a" * 64, "b" * 64, "c" * 64
SCOPE = "AUTHORED_STORAGE_ONLY_NOT_WORK_OR_FINANCIAL_AUTHORITY"
RUN = "whole-metadata-cold"
BINDING = NativeWorkBinding("/cold/never-opened-native.so", "d" * 64, NATIVE, "e" * 64)
PREBUILT = (("generation_contract", "prebuilt_financial_window_no_strategy_dispatch_v1"),)


def native(number):
    return NativeWorkSnapshotV1(1, number, 1,
        "committed_nonzero_execution_fill_events_v1",
        "submitted_execution_commands_including_rejected_v1", "actually_executed_scoring_bars_v1",
        3, True, 7, "MEASURED", 7, 0, 0, 0, 0, 0, 0, False, None,
        "NOT_APPLICABLE", "EVENT_ONLY_FINANCIAL_OWNER_HAS_NO_SCORING_BAR_POPULATION_V1", True)


def work_shape(*, proposals=3584, observers=504, selected=28, external=4,
        capture_closed=True, unavailable=False):
    """Construct typed immutable records; never invoke a producer or native owner."""
    if (any(type(v) is not int or v < 0 for v in (proposals, observers, selected, external))
            or proposals > 3584 or observers > 504 or not 1 <= selected <= 28 or external > 4
            or type(capture_closed) is not bool or type(unavailable) is not bool):
        raise ValueError("fixed bounded authored metadata roster required")
    spans, tasks, bridges, physical, selected_generations = [], [], [], [], []
    outcome = "FAILED" if unavailable else "COMPLETE"
    error = "builtins.LookupError" if unavailable else None

    def generation():
        number = len(spans) + 1
        spans.append(CapturedSpan(number, None, "strategy_evaluation", SCOPE, (), outcome="COMPLETE"))
        return number

    def account(role, generations, *, labels=()):
        number, span, task = len(bridges) + 1, len(spans) + 1, len(tasks) + 1
        spans.append(CapturedSpan(span, None, "financial_window", SCOPE, (), REQUEST,
            "execution", outcome, error))
        bridge = FinancialBridgeRecord(number, span, REQUEST, "static",
            tuple((name, int(name in {"batch", "getter"})) for name in CALLS), 0,
            None if unavailable else native(number), outcome, error,
            "builtins.ValueError" if unavailable else None, None)
        bridges.append(bridge)
        tasks.append(LogicalTask(task, role, labels, generations, outcome=outcome,
            exception_type=error, financial_span_id=span, request_contract=REQUEST,
            window_outcome=outcome, window_exception_type=error, generations_bound=True,
            account_entered=True, account_outcome=outcome, bridge_invocations=(number,)))
        physical.append(PhysicalAccount(number, span, task, REQUEST, outcome, error,
            bridge.capture_complete, bridge.capture_error_type, None))
        return task

    for _ in range(proposals):
        gid = generation()
        physical_task = account("candidate_is", (gid,))
        tasks.append(LogicalTask(len(tasks) + 1, "candidate_is", (), (gid,),
            disposition="ALIAS", outcome="REUSED", source_task_id=physical_task, generations_bound=True))
    for _ in range(observers):
        account("observer_forward", (generation(),))
    for _ in range(selected):
        gid = generation()
        selected_generations.append(gid)
        account("selected_replay", (gid,))
    account("deployment", tuple(selected_generations))
    for _ in range(external):
        account("selected_replay", (), labels=PREBUILT)
    lineage = LineageSnapshot(RUN, REVISION, tuple(tasks), tuple(spans), tuple(physical), capture_closed, ())
    financial = FinancialCaptureSnapshot(RUN, REVISION, BINDING, tuple(bridges),
        "VERIFIED_CLOSED" if capture_closed else "OPEN", None)
    source = CaptureSnapshot(RUN, REVISION, tuple(spans))
    work = build_financial_work_ledger(lineage, financial)
    return SimpleNamespace(source=source, financial=financial, lineage=lineage, work=work,
        scope=SCOPE, population=dict(generations=proposals + observers + selected,
            tasks=2 * proposals + observers + selected + 1 + external,
            spans=2 * (proposals + observers + selected) + 1 + external,
            accounts=proposals + observers + selected + 1 + external))


def capture_view(shape):
    return SimpleNamespace(_open=False, snapshot=lambda: shape.source,
        financial_snapshot=lambda: shape.financial, lineage_snapshot=lambda: shape.lineage,
        financial_work_ledger_snapshot=lambda: shape.work)


def original_revisions(root):
    """Decode retained research metadata only, explicitly UNVERIFIED for fit."""
    import json
    from tools.q121_runtime import qualify as q
    from tools.q121_runtime.wfo163_study_archive import StudyEvidenceArchive
    from quantbt.optimization.meta_selection.persistence import restore_chunk
    old = root / ".maturin/q121-16-3/attempt-001/public-study-carry-mode4-v3"
    manifest = old / "archive.json"
    sha = "7082dabdad9731d1d5f7ef6ad59505a6e02abd027279d9e3b3fb4877b0fd86fc"
    if q.digest(manifest) != sha:
        raise ValueError("exact original metadata manifest required")
    rows = json.loads(manifest.read_bytes())["chunks"]
    selected = {k:v for k,v in rows.items() if v["table"] == "meta_task_revisions"}
    if len(selected) != 28 or sum(r["raw_bytes"] for r in selected.values()) != 3133548:
        raise ValueError("original28revision metadata census differs")
    archive = StudyEvidenceArchive.from_manifest(old / "evidence", manifest_path=manifest,
        manifest_sha256=sha, maximum_bytes=48 * 1024**2, maximum_raw_bytes=1024**2,
        maximum_packed_bytes=1024**2, maximum_total_raw_bytes=4 * 1024**2)
    revisions = []
    for key in selected:
        chunk = archive.read(key)
        items = restore_chunk(chunk, expected_logical_digest=chunk.logical_digest)
        if len(items) != 1 or items[0].verification != "unverified":
            raise ValueError("retained revisions must remain unverified, not training authority")
        revisions.append(items[0])
    revisions.sort(key=lambda value:value.task.origin)
    return revisions


def large_revisions(revisions):
    """128x18 storage-only shape, separate from actual alpha/search outcomes."""
    import hashlib
    from quantbt.optimization.meta_selection.history import SealedTaskRevision
    from quantbt.optimization.meta_selection.panel import FrozenLabelPanel
    from quantbt.optimization.meta_selection.records import CandidateForwardRecord, CandidateRoleRef, OutcomeStatus
    result = []
    for fi, revision in enumerate(revisions):
        source, candidates = revision.task.candidates[0], []
        for ci in range(128):
            identity = hashlib.sha256(f"{SCOPE}:{fi}:{ci}".encode()).hexdigest()
            observation = replace(source.observation, status=OutcomeStatus.UNVERIFIED,
                verification="unverified", output_ref="authored-" + identity,
                input_signature=f"authored-is-{fi}", raw_sharpe=(ci + 1) / 137,
                sample_std=0.00123456789)
            params = dict(funding_lookback=3 * (ci // 21 + 1), entry_bps=(ci % 21) / 10)
            candidates.append(replace(source, evaluation_id=identity, candidate_id=identity,
                native_trial_id=ci, requested_params=params, effective_params=params,
                observation=observation, objective=(ci + 1) / 137))
        task = replace(revision.task, family=replace(revision.task.family, strategy_id=SCOPE),
            corpus_id="authored-storage-not-training", run_id=RUN, candidates=tuple(candidates),
            anchor_candidate_evaluation_id=candidates[0].evaluation_id,
            roles=(CandidateRoleRef("native_anchor", "authored", candidates[0].evaluation_id),),
            sampling_provenance=dict(scope=SCOPE))
        base, extras = tuple(c.evaluation_id for c in candidates[:16]), tuple(c.evaluation_id for c in candidates[-2:])
        panel = FrozenLabelPanel(task.task_id, base, (base[0], *extras), extras,
            task.decision_sealed_at, tuple(("storage", key) for key in base), policy_id=SCOPE)
        outcomes = []
        for candidate in candidates:
            if candidate.evaluation_id not in panel.members:
                continue
            observation = replace(candidate.observation, window_start=task.forward_start,
                window_end=task.forward_end, input_frontier=task.forward_end,
                input_signature="authored-forward-" + task.task_id)
            template = revision.outcomes[0]
            outcomes.append(CandidateForwardRecord(task.task_id, candidate.evaluation_id,
                observation, template.label_available_at, template.reporting_lag_seconds,
                template.publication_order))
        result.append(SealedTaskRevision(task, panel, tuple(outcomes), revision.revision_available_at,
            verification="unverified"))
    return result


def history_shapes(revisions):
    from dataclasses import fields
    from quantbt.optimization.meta_selection.history import HistorySnapshot
    result = []
    for fi, revision in enumerate(revisions):
        task = revision.task
        # Maximal storage envelope, not a decision-time permission or fit snapshot.
        values = dict(family_id=task.family.family_id, authorized_corpora=(task.corpus_id,),
            outcome_origins=(task.outcome_origin,), research_exposures=(task.research_exposure,),
            information_as_of=task.data_cutoff, revisions=tuple(revisions[:fi]), snapshot_order=None)
        if set(values) != {f.name for f in fields(HistorySnapshot)}:
            raise ValueError("exact original HistorySnapshot storage fields required")
        result.append(dict(ordinal=fi, payload=dict(scope=SCOPE,
            kind="quantbt.optimization.meta_selection.history.HistorySnapshot", fields=values)))
    return result


def forbidden_build(_):
    raise RuntimeError("storage fixture must never prepare a financial request")


def public_shape(shape, revisions):
    """Original WFO dataclasses with authored tables and no account execution."""
    from dataclasses import dataclass
    from hashlib import sha256
    import numpy as np
    import pandas as pd
    from quantbt.contracts._shared import content_digest
    from quantbt.core.financial_wfo import FinancialWfoProviderV1
    from quantbt.core.research_audit import ColumnarResearchTableV1
    from quantbt.financial_wfo import FinancialWfoWindowV1
    from quantbt.walkforward import WalkForwardFold, WalkForwardResult, WalkForwardTrialRecord

    @dataclass(frozen=True)
    class Decision:
        decision_id: str
        model_id: str
        full_ranking: tuple

    @dataclass(frozen=True)
    class Model:
        model_id: str
        coefficients: np.ndarray
        scope: str = SCOPE

    @dataclass(frozen=True)
    class Snapshot:
        snapshot_id: str
        fields: dict

    provider = FinancialWfoProviderV1(provider_id="authored-storage-provider", economics_id=REQUEST,
        build=forbidden_build)
    folds, windows, params, trials = [], [], {}, []
    for fi, start in enumerate(pd.date_range("2022-01-01", periods=28, freq="MS", tz="UTC")):
        end = start + pd.offsets.MonthBegin(1)
        train = pd.date_range(start - pd.Timedelta(days=730), start, freq="h", inclusive="left")
        test = pd.date_range(start, end, freq="h", inclusive="left")
        folds.append(WalkForwardFold(fi, train[0], train[-1], test[0], test[-1], train, test))
        params[fi] = dict(funding_lookback=33, entry_bps=1.2)
        windows.append(FinancialWfoWindowV1(route="event_driven",
            index=pd.date_range(start, end, freq="h", inclusive="right"), provider=provider,
            params=params[fi], source_signature=sha256(f"{SCOPE}:{fi}".encode()).hexdigest(),
            interval_ns=3_600_000_000_000))
        for ci in range(128):
            trial = WalkForwardTrialRecord(ci,
                dict(funding_lookback=3 * (ci // 21 + 1), entry_bps=(ci % 21) / 10),
                (ci + 1) / 137, (ci + 1) / 137, float("nan"), float("nan"), 0.0,
                [dict(fold_id=fi, is_sharpe=(ci + 1) / 137, oos_sharpe=None,
                    decay=None, status="AUTHORED_STORAGE_NOT_ECONOMICS")],
                selection_metadata=dict(scope=SCOPE, optional=None))
            trials.append(dict(study_id=fi, **vars(trial)))
    index = pd.date_range("2022-01-01 01:00", "2024-05-01", freq="h", tz="UTC")
    oos = FinancialWfoWindowV1(route="event_driven", index=index, provider=provider, params={},
        source_signature=content_digest([w.source_signature for w in windows]),
        interval_ns=3_600_000_000_000, parts=tuple(windows))
    trial_table = pd.DataFrame(trials)
    fold_table = pd.DataFrame([dict(fold_id=f.fold_id, train_start=f.train_start,
        train_end=f.train_end, test_start=f.test_start, test_end=f.test_end,
        params=params[f.fold_id], is_sharpe=0.1, oos_sharpe=None, decay=None,
        selection_metadata=dict(scope=SCOPE)) for f in folds])
    snapshots = tuple(Snapshot(f"authored-snapshot-{fi}", row["payload"]["fields"])
        for fi, row in enumerate(history_shapes(revisions)))
    records, models = [], {}
    for fi in range(28):
        model_id, decision_id = f"authored-model-{fi}", f"authored-decision-{fi}"
        records.append(dict(fold_id=fi, proposal=Decision(decision_id, model_id,
            tuple((c.evaluation_id, (ci + 1) / 137) for ci, c in enumerate(revisions[fi].task.candidates))),
            selected_params=params[fi], scope=SCOPE, task_id=revisions[fi].task.task_id,
            training_snapshot_id=snapshots[fi].snapshot_id))
        coefficients = np.arange(17, dtype=np.float64)
        coefficients.setflags(write=False)
        models[model_id] = Model(model_id, coefficients)
    meta = dict(records=tuple(records), tasks=tuple(r.task for r in revisions),
        snapshots=snapshots, models=models,
        observed_revisions=tuple(revisions), elapsed_seconds=dict(scope=SCOPE, fit=0.0))

    class Artifact:
        table_names = ("trials", "candidates", "folds")
        run_manifest = dict(scope=SCOPE, trials=3584, fit_authority=False)
        search_space_manifest = dict(funding_lookback=(3, 60, 3), entry_bps=(0.0, 2.0, 0.1))
        instrument_manifest = dict(symbol="ETHUSDT", timeframe="1h", scope=SCOPE)
        def chunks(self, name):
            rows = fold_table.to_dict("records") if name == "folds" else trials
            for start in range(0, len(rows), 256):
                yield ColumnarResearchTableV1.from_records(table_name=name,
                    chunk_id=f"authored-original:{name}:{start}", records=rows[start:start + 256])

    wf = dict(research_audit=Artifact(), meta_selection=meta,
        actual_work_lineage={**shape.lineage.metadata(),
            "scope":"THROUGH_PUBLIC_DEPLOYMENT_NOT_EXTERNAL_REPLAYS"},
        params=params, fold_table=fold_table, trial_table=trial_table,
        candidate_table=trial_table.copy(deep=False), best_trial=trials[0], report_scope="oos",
        prepared_scoring_cache=dict(scope=SCOPE, hits=0))
    original = WalkForwardResult(folds, oos, fold_table, params,
        trial_table=trial_table, candidate_table=wf["candidate_table"], best_trial=trials[0], metadata=wf)
    result = SimpleNamespace(native=object(), metadata=dict(walk_forward=wf,
        walk_forward_result=original, scope=SCOPE, account_validity="NOT_ESTABLISHED_BY_FIXTURE"))
    original.backtest_result = result
    return result


def live_meta(sink, result):
    """Exercise the original injected stage tap, without learner/financial work."""
    from tools.q121_runtime.carry167_study_provenance import capture_meta
    meta, original = result.metadata["walk_forward"]["meta_selection"], result.metadata["walk_forward_result"]
    class Runtime:
        def __init__(self): self.records, self.tasks, self.models, self.observed_revisions = [], [], {}, []
        def begin_fold(self, fold): self.snapshot = meta["snapshots"][fold.fold_id]
        def select(self, fold, native):
            fi = fold.fold_id
            self.records.append(meta["records"][fi])
            self.tasks.append(meta["tasks"][fi])
            self.panel = meta["observed_revisions"][fi].panel
            model_id = meta["records"][fi]["proposal"].model_id
            self.models[model_id] = meta["models"][model_id]
        def observe(self, data, fold): self.observed_revisions.append(meta["observed_revisions"][fold.fold_id])
        def finalize(self, result): result.metadata["meta_selection"] = meta
    runtime = Runtime()
    with capture_meta(sink, expected_fold_ids=tuple(f.fold_id for f in original.folds), runtime_type=Runtime):
        for fold in original.folds:
            runtime.begin_fold(fold)
            runtime.select(fold, None)
            runtime.observe(None, fold)
        runtime.finalize(SimpleNamespace(metadata={}))
