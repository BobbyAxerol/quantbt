"""Current Carry research coordination over existing public WFO owners only."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
from time import perf_counter, time

from quantbt.optimization.work_capture import _exception_type, _safe_note

CONTRACT = dict(recipe="q121-public-carry-committed-risk-v3", mode="mode_4_is_only_robust",
    schedule="per_fold_causal", folds=28, attempts_per_fold=128, proposals=3584,
    maximum_windows=4121, seed=731, train_window="730D", selected_replays=4)
REQUIRED_TABLES = frozenset({"trials", "evaluations", "analysis", "objective_components",
    "selection", "deployment", "replay", "performance", "financial"})
OPS = frozenset({"scope", "writer", "sink", "capture", "record", "meta", "history", "deployment",
    "execute", "parity", "oracle", "attempts", "report", "save", "readback", "summary", "param_ranges"})
ACTUAL = "ORIGINAL_PUBLIC_CARRY_BACKTEST"
AUTHORED = "AUTHORED_INJECTED_NO_NATIVE"
_RUNTIME_TOKEN = object()


@dataclass(frozen=True)
class StudyInputs:
    frame: object
    facts: object
    endpoint: object
    folds: tuple
    market_identity: str
    custody_identity: str
    source_identity: str


def _need(ok, reason):
    if not ok: raise ValueError("Carry coordinator: " + reason)


def validate(inputs):
    wf = inputs.endpoint.config.walkforward_config
    expected = dict(optimization_mode=CONTRACT["mode"], optimization_schedule=CONTRACT["schedule"],
        optuna_trials=128, random_seed=731, optuna_early_stopping=None, sampler_config=None,
        sampler_warm_start=(), is_subperiods=1, top_is_fraction=0.10, flat_selector="medoid",
        flat_eps=0.15, flat_min_samples=3, window_mode="rolling", train_window="730D",
        split_frequency="monthly", target_mode="event_driven", calendar_contract="exact_v2",
        fold_account_policy="carry_position", candidate_selection_metric="is_only_robust")
    _need(all(getattr(wf, k) == v for k, v in expected.items()), "frozen method/search/selector/calendar differs")
    meta = wf.meta_selection
    _need(meta is not None and meta.mode == "active" and meta.learner == "ridge_origin_sum_v1"
        and meta.lambda_reg == 10.0 and meta.min_matured_origins == 12 and meta.q_hat_floor == -0.10
        and meta.label_observer is True and meta.full_ranking is True, "original active RidgeV1/label policy required")
    _need(wf.metadata.get("deterministic_is_shard_reuse") == "no_rng_v1"
        and wf.metadata.get("financial_undefined_is_policy") == "prune_undefined_v1"
        and wf.metadata.get("financial_undefined_oos_policy") == "preserve_undefined_v1"
        and wf.metadata.get("research_retention") == "full_trial_ledger"
        and wf.metadata.get("financial_retention") == "score", "original retention/reuse/undefined policies required")
    folds = tuple(inputs.folds)
    _need(len(folds) == 28 and tuple(f.fold_id for f in folds) == tuple(range(28))
        and all(len(f.train_index) == 730 * 24 for f in folds)
        and folds[0].test_index[0].isoformat() == "2022-01-01T01:00:00+00:00"
        and folds[-1].test_index[-1].isoformat() == "2024-05-01T00:00:00+00:00",
        "original 28monthly/730D windows required")
    for previous, current in zip(folds, folds[1:]):
        _need(previous.test_index[-1].value + 3_600_000_000_000 == current.test_index[0].value,
            "continuous original OOS calendar required")
    _need(all(type(v) is str and len(v) == 64 and all(c in "0123456789abcdef" for c in v)
        for v in (inputs.market_identity, inputs.custody_identity, inputs.source_identity)),
        "original market/custody/source identities required")
    return folds


def _selected_replays(inputs, result, sink, ops):
    meta = result.metadata["walk_forward"]["meta_selection"]
    records = meta["records"]
    applied = {row["fold_id"]: row["selected_params"] for row in records}
    native = {row["fold_id"]: row["native_selected_params"] for row in records}
    reports = {}
    for label, params in (("applied", applied), ("same-pool-native", native)):
        payload = ops.deployment(inputs, params)
        score = ops.execute(inputs, payload, "score", label)
        audit = ops.execute(inputs, payload, "audit", label)
        # Both outputs already belong to the live recorder before any checker.
        parity, oracle = ops.parity(score, audit), ops.oracle(audit, payload, inputs.facts)
        original = ops.parity(result, score) if label == "applied" else None
        sink.value("selected_replay_metrics", label, score.full_report())
        reports[label] = dict(parity=parity, oracle=oracle, original_final_parity=original,
            account=ops.summary(score), native_executions=2,
            account_policy="ONE_CONTINUOUS_NATIVE_ACCOUNT_NOT_DIAGNOSTIC_NAV_CONCAT")
    return reports


def _failure(output, capture, error, ops, run_binding):
    """Original error wins; available work is cold custody, never another run."""
    notes = dict(status="FAIL_RETAINED_NO_RETRY", exception_type=_exception_type(error),
        completed_attempt_ledger="NOT_IMPLIED", checkpoint_recovery="NOT_PROVIDED")
    if capture is not None:
        try:
            from .carry167_study_archive import Limits
            writer = ops.writer(output / "failure-work", binding=dict(run=run_binding, failure=_exception_type(error)),
                limits=Limits(max_bytes=64 * 1024**2, max_records=16384, max_accounts=1))
            sink = ops.sink(writer)
            work = sink.export_work(capture, require_complete=False)
            notes["work_status"] = work.get("status", "AVAILABLE_WITH_ORIGINAL_DISPOSITIONS")
            notes["cold_work_archive"] = writer.finalize(expected_chunks=dict(sink.chunks))
        except BaseException as auxiliary:
            _safe_note(error, "Carry failure-work custody: " + _exception_type(auxiliary))
            notes["work_capture_error_type"] = _exception_type(auxiliary)
    try: ops.save(output / "failure.json", notes)
    except BaseException as auxiliary: _safe_note(error, "Carry failure receipt: " + _exception_type(auxiliary))


def coordinate(inputs, output, *, ops, run_binding, native_binding, limits, _runtime_token=None):
    """Internal orchestration; actual callers require the separate run() admission."""
    _need(set(vars(ops)) == OPS, "complete original or authored source bindings required")
    _need(ops.scope == AUTHORED or (ops.scope == ACTUAL and _runtime_token is _RUNTIME_TOKEN),
        "actual source scope requires the admitted runtime entry")
    folds = validate(inputs)
    output = Path(output)
    _need(output.is_absolute() and not output.is_symlink() and output.resolve() == output
        and not output.exists() and output.parent.is_dir(), "new canonical admitted output required")
    output.mkdir()
    writer = ops.writer(output / "evidence", binding=run_binding, limits=limits)
    sink, capture, recorder = ops.sink(writer), None, None
    started = perf_counter()
    manifest = dict(schema="quantbt.q121167.current_carry_study.v1", **CONTRACT,
        market_identity=inputs.market_identity, custody_identity=inputs.custody_identity,
        source_identity=inputs.source_identity, execution_scope=ops.scope,
        clock="DEFAULT_ELAPSED_HISTORICAL_REPLAY_NO_BACKDATE", corpus="historical_counterfactual",
        checkpoint_recovery="NOT_PROVIDED", publication="NOT_AUTHORIZED")
    ops.save(output / "manifest.json", manifest)
    try:
        with ops.capture(run_binding, native_binding) as capture, ops.record(sink, run_binding) as recorder, \
                ops.meta(sink, tuple(f.fold_id for f in folds)):
            history = ops.history(inputs, output, sink)
            result = inputs.endpoint.backtest(data=inputs.frame, param_ranges=ops.param_ranges, meta_history=history)
            artifact = result.metadata["walk_forward"]["research_audit"]
            sink.export_public(result)
            _need(REQUIRED_TABLES <= set(artifact.table_names), "mandatory final research tables missing")
            attempts = ops.attempts(artifact, "mode4", folds)
            replays = _selected_replays(inputs, result, sink, ops)
        ledger = sink.export_work(capture)
        census = sink.final_census(recorder=recorder, expected_fold_ids=tuple(f.fold_id for f in folds),
            attempts_per_fold=128, work_ledger=ledger)
        support = ops.report(result, output)
        sink.value("study_reports", "support", support)
        sink.value("study_reports", "original_final_metrics", result.full_report())
        sink.value("study_reports", "selected_replays", replays)
        summary = dict(**manifest, status=("COMPLETE_CURRENT_CARRY_STUDY_PENDING_ACCEPTANCE"
            if ops.scope == ACTUAL else "PASS_AUTHORED_COORDINATOR_NOT_ACTUAL_STUDY"),
            attempts=attempts, support=support, applied=replays["applied"], same_pool_native=replays["same-pool-native"],
            original_account=ops.summary(result), source_census=census,
            actual_native_invocations=ledger["native_invocations"], actual_counters=ledger["counters"],
            seconds=perf_counter() - started, economic_superiority="NOT_REQUIRED",
            whole_phase_qualified=False, public_speedup_qualified=False)
        sink.value("study_reports", "preseal_summary", summary)
        archived = writer.finalize(expected_chunks=dict(sink.chunks))
        ops.save(output / "archive.json", archived)
        # Exhaust the existing reader: a correct prefix is not a full readback.
        readback = ops.readback(writer, archived)
        summary.update(archive=archived, archive_readback=readback, seconds=perf_counter() - started)
        candidate = output / "result.unqualified.json"
        ops.save(candidate, summary)
        _need(not candidate.is_symlink() and candidate.is_file() and candidate.stat().st_size <= 256 * 1024,
            "financial summary overflow retained without success publication")
        # Only the exact size-qualified bytes get the final create-only name.
        os.link(candidate, output / "result.json", follow_symlinks=False)
        return summary
    except BaseException as error:
        _failure(output, capture, error, ops, run_binding)
        raise


def require_runtime(context):
    """No finance from a source-only/expired/unsealed or already used entry."""
    from .carry167_full_lane import verify
    sealed = verify(context)
    name = "study-carry-mode4"
    entry = context.lane / "commands" / name / "entry.json"
    _need(sealed.get("current_carry_contract") == CONTRACT
        and sealed.get("runtime_admission") == "ADMITTED_CURRENT_CARRY_AFTER_ALL_GATES"
        and time() < sealed["deadline"] and entry.is_file() and not entry.with_name("receipt.json").exists(),
        "fresh separately admitted current Carry runtime entry required")
    record = json.loads(entry.read_bytes())
    owner = json.loads((context.root / ".maturin/q121-runtime-owner.lock").read_bytes())
    _need(record["command"] == context.command(name)
        and record["financial_attempt_slots_debited"] == 4121
        and owner == dict(pid=os.getppid(), phase="Q121-16.7-current-carry", command=context.command(name)),
        "durable whole-study debit and exact controlling owner required")
    from .carry167_full_run import worker_admission
    worker_admission(context, name, sealed)
    return sealed


def run(context):
    sealed = require_runtime(context)
    from .carry167_coordinator_bindings import actual_inputs, actual_ops
    from .carry167_study_archive import Limits
    ops = actual_ops(supplement_encoding=sealed.get("study_supplement_encoding", "inline_v1"))
    inputs = actual_inputs()
    return coordinate(inputs, context.lane / "study", ops=ops,
        run_binding=sealed["run_binding"], native_binding=context.native_binding(),
        limits=Limits(**sealed["study_archive_limits"]), _runtime_token=_RUNTIME_TOKEN)
