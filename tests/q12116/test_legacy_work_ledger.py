"""Authored detached source facts only; no native owner, account or optimizer."""
from dataclasses import FrozenInstanceError, replace
import json
import pickle

import pytest

from quantbt.optimization.legacy_native_work import (
    NativeWorkBatch, NativeWorkRow, PROBE_SCHEMA, SCHEMA as NATIVE_SCHEMA, SCORING_UNIT,
    ROUTE_UNITS,
)
from quantbt.optimization.legacy_work_capture import (
    LegacyBridgeRecord, LegacyCaptureSnapshot, LegacyRequestIdentity,
)
from quantbt.optimization.legacy_work_ledger import (
    LegacyWorkLedgerV1, LegacyWorkUnitV1, build_legacy_work_ledger,
)
from quantbt.optimization.source_work_plan import WorkPlanSnapshotV1
from quantbt.optimization.work_capture import CapturedSpan
from quantbt.optimization.work_lineage import LogicalTask
from quantbt.optimization.work_telemetry import DEFINITIONS, ROLES, SOURCES

REVISION, SIGNATURE, FINGERPRINT = "a" * 64, "b" * 64, "c" * 64


def native_row(ordinal=0, *, prepared=False, **changes):
    values = dict(input_ordinal=ordinal, output_ordinal=ordinal,
        request_fingerprint=FINGERPRINT, route="DIRECT_TARGET",
        runtime_id=7 if prepared else None, runtime_generation=3 if prepared else None,
        candidate_id=ordinal + 11 if prepared else None, fold_id=2 if prepared else None,
        scenario_id=0 if prepared else None, received=True, outcome="NATIVE_SUCCESS",
        native_status="COMPLETE", native_capture_complete=True, progress_valid=True,
        scoring_unit=SCORING_UNIT, capture_status="COMPLETE", capture_complete=True,
        unavailable_reason=None, account_starts=1, entered_scoring_bars=2, scored_bars=2,
        opening_baseline_observations=1, commands=5, fills=3,
        last_entered_bar=1, last_completed_bar=1)
    values.update(changes)
    return NativeWorkRow(**values)


def batch(rows=None, *, call_id=71, call_status="COMPLETE", invalid_reason=None):
    rows = (native_row(),) if rows is None else rows
    complete = invalid_reason is None and all(row.capture_complete for row in rows)
    status = "INVALID" if invalid_reason is not None else "COMPLETE" if complete else "INCOMPLETE"
    return NativeWorkBatch(NATIVE_SCHEMA, PROBE_SCHEMA, call_id, call_status, status,
        complete, invalid_reason, len(rows), sum(row.received for row in rows), rows)


def bridge(invocation=1, *, task_ids=(1,), work=None, prepared=False, **changes):
    work = batch(call_id=70 + invocation) if work is None else work
    request = LegacyRequestIdentity("rust_prepared_batch" if prepared else "rust_direct_target",
        (SIGNATURE,) * len(work.rows), tuple(("d" * 64, row.candidate_id, row.fold_id, row.scenario_id)
            for row in work.rows) if prepared else ())
    values = dict(invocation=invocation, task_ids=task_ids, request=request,
        execution_crossings=1, execution_outcome="COMPLETE", closed=True,
        native_work=work, native_work_status=work.capture_status)
    values.update(changes)
    return LegacyBridgeRecord(**values)


def snapshots(*, role="candidate_is"):
    task = LogicalTask(1, role, (), (1,), outcome="COMPLETE", generations_bound=True)
    source = CapturedSpan(1, None, "strategy_evaluation", "cold.generate", (), outcome="COMPLETE")
    plan = WorkPlanSnapshotV1("cold", REVISION, (task,), (source,), True)
    return plan, LegacyCaptureSnapshot("cold", REVISION, (bridge(),), True)


def data(plan, legacy):
    return build_legacy_work_ledger(plan, legacy).metadata()


def test_explicit_pre_task_price_rejection_retains_dispatch_without_fake_account():
    plan, legacy = snapshots()
    rejected = CapturedSpan(2, None, "strategy_evaluation", "cold.generate", (),
        outcome="FAILED", exception_type="quantbt.core.wfo_failures.NonPositiveExecutionPrice")
    result = data(replace(plan, source_spans=(*plan.source_spans, rejected)), legacy)
    assert result["capture_complete"] and result["counters_available"]
    counter(result, "strategy_evaluations", "MEASURED", 2)
    counter(result, "native_boundary_calls", "MEASURED", 1)
    counter(result, "commands", "MEASURED", 5)
    counter(result, "fills", "MEASURED", 3)
    counter(result, "callbacks", "NOT_APPLICABLE", None)
    failed = next(row for row in units(result, "strategy_dispatch") if row["source_span_id"] == 2)
    assert failed["outcome"] == "FAILED" and failed["task_ids"] == [] and failed["role"] is None
    assert result["source_spans"][1]["exception_type"] == rejected.exception_type
    assert result["native_input_rows"] == 1 and not result["full_study_qualified"]
    assert result["financial_qualification"] == "NOT_ESTABLISHED_BY_COUNTER_RECONCILIATION"


@pytest.mark.parametrize("outcome,exception_type", [
    ("COMPLETE", "quantbt.core.wfo_failures.NonPositiveExecutionPrice"),
    ("FAILED", "builtins.ValueError"),
    ("FAILED", "user.NonPositiveExecutionPrice"),
    ("FAILED", None),
    ("CANCELLED", "quantbt.core.wfo_failures.NonPositiveExecutionPrice"),
    ("PARTIAL", "quantbt.core.wfo_failures.NonPositiveExecutionPrice"),
])
def test_unbound_unknown_or_incomplete_dispatch_remains_unavailable(outcome, exception_type):
    plan, legacy = snapshots()
    if outcome in {"COMPLETE", "PARTIAL"}:
        with pytest.raises(ValueError, match="PARTIAL/COMPLETE cannot carry exception_type"):
            CapturedSpan(2, None, "strategy_evaluation", "cold.generate", (),
                outcome=outcome, exception_type=exception_type)
        return
    if exception_type is None:
        with pytest.raises(ValueError, match="exception_type: canonical nonempty text required"):
            CapturedSpan(2, None, "strategy_evaluation", "cold.generate", (),
                outcome=outcome, exception_type=exception_type)
        return
    rejected = CapturedSpan(2, None, "strategy_evaluation", "cold.generate", (),
        outcome=outcome, exception_type=exception_type)
    result = data(replace(plan, source_spans=(*plan.source_spans, rejected)), legacy)
    assert not result["capture_complete"] and "generation_consumers_missing:2" in result["reasons"]
    counter(result, "strategy_evaluations", "UNAVAILABLE", None)


def test_pre_task_price_rejection_does_not_hide_unbound_native_execution():
    plan, legacy = snapshots()
    rejected = CapturedSpan(2, None, "strategy_evaluation", "cold.generate", (),
        outcome="FAILED", exception_type="quantbt.core.wfo_failures.NonPositiveExecutionPrice")
    legacy = replace(legacy, records=(*legacy.records, bridge(2, task_ids=())))
    result = data(replace(plan, source_spans=(*plan.source_spans, rejected)), legacy)
    assert not result["capture_complete"] and "task_row_alignment_mismatch:2" in result["reasons"]
    counter(result, "fills", "UNAVAILABLE", None)


def test_nested_rejected_generation_does_not_claim_native_ancestry_or_zero():
    plan, legacy = snapshots()
    rejected = CapturedSpan(2, 1, "strategy_evaluation", "cold.generate", (),
        outcome="FAILED", exception_type="quantbt.core.wfo_failures.NonPositiveExecutionPrice")
    result = data(replace(plan, source_spans=(*plan.source_spans, rejected)), legacy)
    counter(result, "strategy_evaluations", "MEASURED", 2)
    counter(result, "native_boundary_calls", "MEASURED", 1)
    counter(result, "fills", "MEASURED", 3)
    assert units(result, "native_row")[0]["task_ids"] == [1]
    assert units(result, "strategy_dispatch")[1]["task_ids"] == []
    assert result["producer_attestation"] == "REQUIRES_SEPARATE_SOURCE_AND_ARTIFACT_QUALIFICATION"
    assert result["source_clock_qualification"] == "NOT_ESTABLISHED_BY_COUNTER_RECONCILIATION"
    assert result["financial_qualification"] == "NOT_ESTABLISHED_BY_COUNTER_RECONCILIATION"


@pytest.mark.parametrize("route", ["GENERIC_EXECUTION", "INTRABAR"])
def test_extended_owner_keeps_its_observed_unit_without_target_conversion(route):
    plan, legacy = snapshots()
    row = native_row(route=route, scoring_unit=ROUTE_UNITS[route])
    legacy = replace(legacy, records=(bridge(work=batch((row,))),))
    result = data(plan, legacy)
    assert result["coverage_complete"]
    assert result["scoring_unit"] == ROUTE_UNITS[route]
    assert result["counters"]["scored_bars"]["value"] == 2
    assert units(result, "native_row")[0]["scoring_unit"] == ROUTE_UNITS[route]


def test_mixed_owner_metric_steps_are_not_silently_added():
    plan, _ = snapshots()
    rows = (native_row(0, prepared=True), native_row(1, prepared=True,
        route="INTRABAR", scoring_unit=ROUTE_UNITS["INTRABAR"]))
    tasks = tuple(replace(plan.logical_tasks[0], id=i + 1,
        labels=(("candidate_id", i + 11), ("fold_id", 2), ("scenario_id", 0))) for i in range(2))
    plan = replace(plan, logical_tasks=tasks)
    legacy = LegacyCaptureSnapshot("cold", REVISION,
        (bridge(task_ids=(1, 2), work=batch(rows), prepared=True),), True)
    result = data(plan, legacy)
    assert result["scoring_unit"] is None
    assert result["counters"]["scored_bars"]["status"] == "UNAVAILABLE"
    assert result["counters"]["scored_bars"]["value"] is None
    assert "incompatible_scoring_units" in result["reasons"]
    assert [next(c["value"] for c in u["counters"] if c["name"] == "scored_bars")
            for u in units(result, "native_row")] == [2, 2]
    assert result["counters"]["commands"]["value"] == 10
    assert result["counters"]["fills"]["value"] == 6
    bridge_metadata = legacy.metadata()["records"][0]
    assert bridge_metadata["scored_bars"] is None
    assert bridge_metadata["scored_bars_status"] == "INCOMPATIBLE_NATIVE_SCORING_UNITS"
    assert bridge_metadata["native_account_starts"] == 2


def counter(result, name, status, value):
    assert (result["counters"][name]["status"], result["counters"][name]["value"]) == (status, value)


def units(result, kind):
    return [unit for unit in result["work_units"] if unit["kind"] == kind]


@pytest.mark.parametrize("role", sorted(ROLES))
def test_direct_native_row_has_disjoint_counters_and_explicit_limits(role):
    plan, legacy = snapshots(role=role)
    result = data(plan, legacy)
    assert result["capture_complete"] and result["coverage_complete"] and result["counters_available"]
    assert not result["full_study_qualified"]
    assert result["generation_dispatches"] == result["native_invocations"] == result["native_input_rows"] == 1
    assert len(result["work_units"]) == 3
    assert result["source_plan_schema"] == plan.schema
    assert result["producer_revision"] == result["legacy_producer_revision"] == REVISION
    assert result["native_producer_revision"] == "NOT_ATTESTED_BY_DETACHED_LEGACY_SCHEMA"
    assert result["source_clock_qualification"] == "NOT_ESTABLISHED_BY_COUNTER_RECONCILIATION"
    assert result["financial_qualification"] == "NOT_ESTABLISHED_BY_COUNTER_RECONCILIATION"
    assert result["scoring_unit"] == SCORING_UNIT
    for name, value in (("strategy_evaluations", 1), ("native_boundary_calls", 1),
                        ("fills", 3), ("commands", 5), ("scored_bars", 2)):
        counter(result, name, "MEASURED", value)
    counter(result, "callbacks", "NOT_APPLICABLE", None)
    row = units(result, "native_row")[0]
    for observation in row["counters"]:
        if observation["name"] in {"fills", "commands", "scored_bars"}:
            assert observation["source"] == SOURCES[observation["name"]]
        else:
            assert observation["status"] == "NOT_APPLICABLE" and observation["value"] is None
    assert row["native_call_id"] == 71 and row["input_ordinal"] == 0
    assert all(task.financial_span_id is None and not task.account_entered for task in plan.logical_tasks)


def test_shared_generation_retains_alias_and_cache_consumers_without_extra_work():
    plan, legacy = snapshots()
    first = replace(plan.logical_tasks[0], execution_key="same", execution_attempt_id="first")
    second = replace(first, id=2, execution_attempt_id="second")
    alias = LogicalTask(3, "candidate_is", (), (1,), disposition="ALIAS", outcome="REUSED", source_task_id=1)
    cached = replace(alias, id=4, disposition="CACHE_HIT", execution_key="same",
        execution_attempt_id="fourth", reused_from_execution_attempt_id="first")
    plan = replace(plan, logical_tasks=(first, second, alias, cached))
    legacy = replace(legacy, records=(*legacy.records, bridge(2, task_ids=(2,))))
    result = data(plan, legacy)
    assert result["coverage_complete"]
    assert units(result, "strategy_dispatch")[0]["task_ids"] == [1, 2, 3, 4]
    assert result["generation_dispatches"] == 1 and result["native_input_rows"] == 2
    counter(result, "strategy_evaluations", "MEASURED", 1)
    counter(result, "native_boundary_calls", "MEASURED", 2)
    counter(result, "fills", "MEASURED", 6)


def test_prepared_rows_follow_input_not_output_order_and_count_bridge_once():
    plan, _ = snapshots()
    rows = (native_row(0, prepared=True, output_ordinal=1),
            native_row(1, prepared=True, output_ordinal=0))
    tasks = tuple(replace(plan.logical_tasks[0], id=i + 1,
        labels=(("candidate_id", i + 11), ("fold_id", 2), ("scenario_id", 0))) for i in range(2))
    plan = replace(plan, logical_tasks=tasks)
    legacy = LegacyCaptureSnapshot("cold", REVISION,
        (bridge(task_ids=(1, 2), prepared=True, work=batch(rows)),), True)
    result = data(plan, legacy)
    assert result["coverage_complete"] and result["native_input_rows"] == 2
    assert [row["task_ids"] for row in units(result, "native_row")] == [[1], [2]]
    counter(result, "native_boundary_calls", "MEASURED", 1)
    counter(result, "fills", "MEASURED", 6)
    counter(result, "scored_bars", "MEASURED", 4)


@pytest.mark.parametrize("case", ["missing", "duplicate", "foreign", "unbound", "alignment"])
def test_missing_duplicate_foreign_or_misaligned_leaves_fail_closed(case):
    plan, legacy = snapshots()
    if case == "missing":
        legacy = replace(legacy, records=())
    elif case == "duplicate":
        legacy = replace(legacy, records=(*legacy.records, bridge(2)))
    else:
        ids = {"foreign": (99,), "unbound": (), "alignment": (1, 2)}[case]
        legacy = replace(legacy, records=(replace(legacy.records[0], task_ids=ids),))
    result = data(plan, legacy)
    assert not result["coverage_complete"] and not result["counters_available"]
    assert result["reasons"]
    counter(result, "fills", "UNAVAILABLE", None)
    if case != "missing":
        assert next(c for c in units(result, "native_row")[0]["counters"] if c["name"] == "fills")["value"] == 3


@pytest.mark.parametrize("disposition", ["ALIAS", "CACHE_HIT"])
def test_unresolved_or_executed_reuse_is_not_another_account(disposition):
    plan, legacy = snapshots()
    alias = replace(plan.logical_tasks[0], id=2, disposition=disposition, outcome="REUSED", source_task_id=99)
    result = data(replace(plan, logical_tasks=(*plan.logical_tasks, alias)), legacy)
    assert f"unresolved_{disposition.lower()}:2" in result["reasons"]
    assert result["native_input_rows"] == 1
    alias = replace(alias, source_task_id=1)
    result = data(replace(plan, logical_tasks=(*plan.logical_tasks, alias)),
                  replace(legacy, records=(replace(legacy.records[0], task_ids=(2,)),)))
    assert "nonphysical_bridge_task:1:2" in result["reasons"]


def test_native_failed_prefix_is_authoritative_not_success_or_rerun():
    plan, legacy = snapshots()
    row = native_row(output_ordinal=None, native_status="FAILED", outcome="NATIVE_ERROR",
        entered_scoring_bars=3, scored_bars=2, last_entered_bar=2, last_completed_bar=1,
        commands=8, fills=2)
    record = bridge(work=batch((row,), call_status="FAILED"), execution_outcome="FAILED",
        execution_exception_type="builtins.ValueError")
    plan = replace(plan, logical_tasks=(replace(plan.logical_tasks[0], outcome="FAILED",
                                              exception_type="builtins.ValueError"),))
    result = data(plan, replace(legacy, records=(record,)))
    assert result["capture_complete"] and result["native_invocations"] == 1
    assert units(result, "native_row")[0]["outcome"] == "FAILED"
    counter(result, "fills", "MEASURED", 2)
    counter(result, "commands", "MEASURED", 8)
    counter(result, "scored_bars", "MEASURED", 2)


def test_complete_native_failed_adapter_retains_one_original_row():
    plan, legacy = snapshots()
    plan = replace(plan, logical_tasks=(replace(plan.logical_tasks[0], outcome="FAILED",
        exception_type="builtins.LookupError"),))
    record = replace(legacy.records[0], post_execution_exception_type="builtins.LookupError")
    result = data(plan, replace(legacy, records=(record,)))
    assert result["capture_complete"] and result["native_input_rows"] == 1
    assert units(result, "native_row")[0]["outcome"] == "COMPLETE"
    counter(result, "fills", "MEASURED", 3)


@pytest.mark.parametrize("status", ["NOT_REQUESTED", "UNAVAILABLE", "ERROR"])
def test_missing_native_authority_never_uses_raw_owner_or_metrics(status):
    plan, legacy = snapshots()
    record = replace(legacy.records[0], native_work=None, native_work_status=status,
        native_work_unavailable_reason="B0_CAPABILITY_ABSENT" if status == "UNAVAILABLE" else None,
        native_work_error_type="builtins.ValueError" if status == "ERROR" else None,
        raw_owner_commands=900, raw_owner_fills=800)
    result = data(plan, replace(legacy, records=(record,)))
    assert not result["capture_complete"] and not result["counters_available"]
    for name in ("fills", "commands", "scored_bars"):
        counter(result, name, "UNAVAILABLE", None)
    counter(result, "native_boundary_calls", "MEASURED", 1)
    counter(result, "strategy_evaluations", "MEASURED", 1)
    counter(result, "callbacks", "NOT_APPLICABLE", None)


def test_incomplete_native_prefix_is_retained_but_not_a_total():
    plan, legacy = snapshots()
    plan = replace(plan, logical_tasks=(replace(plan.logical_tasks[0], outcome="FAILED"),))
    row = native_row(output_ordinal=None, native_status="FAILED", outcome="NATIVE_ERROR",
        native_capture_complete=False, capture_complete=False, capture_status="INCOMPLETE",
        unavailable_reason="NATIVE_CAPTURE_INCOMPLETE")
    record = bridge(work=batch((row,), call_status="FAILED"), execution_outcome="FAILED",
        execution_exception_type="builtins.ValueError")
    result = data(plan, replace(legacy, records=(record,)))
    assert not result["coverage_complete"]
    counter(result, "fills", "UNAVAILABLE", None)
    prefix = next(c for c in units(result, "native_row")[0]["counters"] if c["name"] == "fills")
    assert prefix["status"] == "MEASURED" and prefix["value"] == 3
    counter(result, "native_boundary_calls", "MEASURED", 1)


def test_unreceived_native_leaf_blocks_totals_without_fabricating_zero():
    plan, legacy = snapshots()
    row = native_row(output_ordinal=None, received=False, outcome=None, native_status=None,
        native_capture_complete=None, progress_valid=None, scoring_unit=None,
        capture_status="UNRECEIVED", capture_complete=False, unavailable_reason="NOT_RECEIVED",
        account_starts=None, entered_scoring_bars=None, scored_bars=None,
        opening_baseline_observations=None, commands=None, fills=None,
        last_entered_bar=None, last_completed_bar=None)
    plan = replace(plan, logical_tasks=(replace(plan.logical_tasks[0], outcome="FAILED"),))
    record = bridge(work=batch((row,), call_status="FAILED"), execution_outcome="FAILED",
        execution_exception_type="builtins.ValueError")
    result = data(plan, replace(legacy, records=(record,)))
    assert not result["capture_complete"]
    assert units(result, "native_row")[0]["outcome"] == "PARTIAL"
    for name in ("fills", "commands", "scored_bars"):
        counter(result, name, "UNAVAILABLE", None)
    counter(result, "native_boundary_calls", "MEASURED", 1)


@pytest.mark.parametrize("case", ["logical_ids", "runtime_owner", "unsupported_owner"])
def test_prepared_identity_or_owner_mismatch_fails_closed(case):
    plan, _ = snapshots()
    rows = (native_row(0, prepared=True), native_row(1, prepared=True))
    tasks = tuple(replace(plan.logical_tasks[0], id=i + 1,
        labels=(("candidate_id", i + 11),)) for i in range(2))
    if case == "logical_ids":
        tasks = (replace(tasks[0], labels=(("native_candidate_id", 99),)), tasks[1])
    elif case == "runtime_owner":
        rows = (rows[0], replace(rows[1], runtime_id=99))
    else:
        rows = (rows[0], replace(rows[1], route=None, native_status=None,
            native_capture_complete=None, progress_valid=None, scoring_unit=None,
            outcome="UNAVAILABLE_OWNER", capture_status="UNAVAILABLE", capture_complete=False,
            unavailable_reason="UNQUALIFIED_OWNER", account_starts=None,
            entered_scoring_bars=None, scored_bars=None, opening_baseline_observations=None,
            commands=None, fills=None, last_entered_bar=None, last_completed_bar=None))
    legacy = LegacyCaptureSnapshot("cold", REVISION,
        (bridge(task_ids=(1, 2), prepared=True, work=batch(rows)),), True)
    result = data(replace(plan, logical_tasks=tasks), legacy)
    assert not result["capture_complete"] and result["reasons"]
    counter(result, "native_boundary_calls", "UNAVAILABLE", None)


def test_aggregate_uint64_overflow_retains_rows_but_blocks_counter_total():
    plan, legacy = snapshots()
    row = native_row(commands=(1 << 64) - 1)
    first = bridge(work=batch((row,)))
    second = bridge(2, task_ids=(2,), work=batch((row,), call_id=72))
    plan = replace(plan, logical_tasks=(*plan.logical_tasks, replace(plan.logical_tasks[0], id=2)))
    result = data(plan, replace(legacy, records=(first, second)))
    assert not result["capture_complete"]
    assert "counter_overflow:commands" in result["reasons"]
    counter(result, "commands", "UNAVAILABLE", None)
    counter(result, "fills", "MEASURED", 6)


def test_pre_execution_failure_requires_observed_zero_crossing_not_task_failure_alone():
    plan, legacy = snapshots()
    plan = replace(plan, logical_tasks=(replace(plan.logical_tasks[0], outcome="FAILED",
        exception_type="builtins.ValueError"),))
    preflight = LegacyBridgeRecord(1, (1,), legacy.records[0].request,
        pre_execution_exception_type="builtins.ValueError", closed=True)
    result = data(plan, replace(legacy, records=(preflight,)))
    assert result["capture_complete"] and result["native_input_rows"] == 0
    counter(result, "native_boundary_calls", "MEASURED", 0)
    for name in ("fills", "commands", "scored_bars", "callbacks"):
        counter(result, name, "NOT_APPLICABLE", None)
    result = data(plan, replace(legacy, records=()))
    assert not result["capture_complete"]
    counter(result, "native_boundary_calls", "UNAVAILABLE", None)


def test_pre_execution_cancel_keeps_source_outcome_without_guessing_exception_class():
    plan, legacy = snapshots()
    plan = replace(plan, logical_tasks=(replace(plan.logical_tasks[0], outcome="CANCELLED",
        exception_type="cold.CustomCancellation"),))
    preflight = LegacyBridgeRecord(1, (1,), legacy.records[0].request,
        pre_execution_exception_type="cold.CustomCancellation", closed=True)
    result = data(plan, replace(legacy, records=(preflight,)))
    assert result["capture_complete"]
    assert units(result, "legacy_preflight")[0]["outcome"] == "CANCELLED"
    counter(result, "native_boundary_calls", "MEASURED", 0)


def test_prepared_research_candidate_hash_is_not_a_native_batch_ordinal():
    plan, _ = snapshots()
    rows = (native_row(0, prepared=True), native_row(1, prepared=True))
    tasks = tuple(replace(plan.logical_tasks[0], id=i + 1,
        labels=(("candidate_id", "f" * 64), ("fold_id", 2))) for i in range(2))
    legacy = LegacyCaptureSnapshot("cold", REVISION,
        (bridge(task_ids=(1, 2), prepared=True, work=batch(rows)),), True)
    result = data(replace(plan, logical_tasks=tasks), legacy)
    assert result["coverage_complete"]
    assert result["native_input_rows_scope"] == "DETACHED_NATIVE_INPUT_SLOTS_NOT_EXECUTED_ACCOUNT_COUNT"


def test_native_measured_zero_differs_from_not_applicable():
    plan, legacy = snapshots()
    row = native_row(fills=0, commands=0)
    result = data(plan, replace(legacy, records=(bridge(work=batch((row,))),)))
    counter(result, "fills", "MEASURED", 0)
    counter(result, "commands", "MEASURED", 0)
    counter(result, "callbacks", "NOT_APPLICABLE", None)


@pytest.mark.parametrize("case", ["source_open", "legacy_open", "not_started", "partial_task",
    "partial_source", "overflow", "missing_generation", "unbound_generation", "missing_producer"])
def test_incomplete_or_unavailable_planner_population_blocks_coverage(case):
    plan, legacy = snapshots()
    if case == "source_open":
        plan = replace(plan, capture_closed=False)
    elif case == "legacy_open":
        legacy = replace(legacy, capture_closed=False)
    elif case in {"not_started", "partial_task"}:
        plan = replace(plan, logical_tasks=(replace(plan.logical_tasks[0],
            outcome="NOT_STARTED" if case == "not_started" else "PARTIAL"),))
    elif case == "partial_source":
        plan = replace(plan, source_spans=(replace(plan.source_spans[0], outcome="PARTIAL"),))
    elif case == "overflow":
        plan = replace(plan, reasons=("capacity_exceeded",))
    elif case == "missing_generation":
        plan = replace(plan, source_spans=())
    elif case == "unbound_generation":
        plan = replace(plan, logical_tasks=(replace(plan.logical_tasks[0], generations_bound=False),))
    else:
        legacy = None
    result = data(plan, legacy)
    assert not result["capture_complete"] and result["reasons"]


@pytest.mark.parametrize("kind", ["financial_window", "user_callback", "execution_crossing", "external_submission"])
def test_financial_and_mixed_source_owners_cannot_bypass_binding_checks(kind):
    plan, legacy = snapshots()
    source = CapturedSpan(2, None, kind, "cold.unsupported", (),
        phase="prepare" if kind == "financial_window" else None, outcome="COMPLETE")
    result = data(replace(plan, source_spans=(*plan.source_spans, source)), legacy)
    assert not result["coverage_complete"]
    assert f"unsupported_source_owner_scope:2:{kind}" in result["reasons"]
    counter(result, "callbacks", "UNAVAILABLE", None)


@pytest.mark.parametrize("changes", [dict(financial_span_id=2), dict(request_contract=SIGNATURE),
    dict(account_entered=True), dict(window_outcome="FAILED"), dict(account_outcome="COMPLETE")])
def test_financial_task_claims_fail_closed(changes):
    plan, legacy = snapshots()
    plan = replace(plan, logical_tasks=(replace(plan.logical_tasks[0], **changes),))
    result = data(plan, legacy)
    assert "unsupported_financial_owner_scope:1" in result["reasons"]
    assert not result["capture_complete"]


def test_producer_identity_mismatch_is_not_reconciled():
    plan, legacy = snapshots()
    for changes in (dict(run_id="foreign"), dict(producer_revision="e" * 64)):
        with pytest.raises(ValueError, match="producer identities"):
            data(plan, replace(legacy, **changes))


@pytest.mark.parametrize("changes", [dict(task_ids=[1]), dict(task_ids=(True,)),
    dict(terminal=1), dict(capture_complete=0), dict(input_ordinal=True), dict(bridge_invocation=True)])
def test_unit_identity_and_completeness_are_strict(changes):
    plan, legacy = snapshots()
    ledger = build_legacy_work_ledger(plan, legacy)
    with pytest.raises(ValueError):
        replace(ledger.units[-1], **changes)


def test_frozen_ownership_pickle_and_metadata_have_no_mutation_or_fake_bindings():
    plan, legacy = snapshots()
    original = (plan.metadata(), legacy.metadata())
    ledger = build_legacy_work_ledger(plan, legacy)
    assert type(ledger) is LegacyWorkLedgerV1
    assert all(type(unit) is LegacyWorkUnitV1 for unit in ledger.units)
    assert pickle.loads(pickle.dumps(ledger)) == ledger
    with pytest.raises(FrozenInstanceError):
        ledger.plan = plan
    first = ledger.metadata()
    first["logical_tasks"][0]["generation_ids"].append(900)
    first["work_units"][0]["task_ids"].append(901)
    first["legacy_records"][0]["native_work"]["rows"][0]["fills"] = 999
    assert (plan.metadata(), legacy.metadata()) == original
    assert ledger.metadata() != first
    assert "FinancialWorkUnit" not in json.dumps(ledger.metadata())
    assert set(ledger.metadata()["counters"]) == set(DEFINITIONS)
