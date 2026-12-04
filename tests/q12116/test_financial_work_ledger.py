"""Cold typed reconciliation, not native execution or producer attestation."""
from dataclasses import FrozenInstanceError, replace
import json

import pytest

from quantbt.optimization.financial_work_capture import (
    CALLS, FinancialBridgeRecord, FinancialCaptureSnapshot, NativeWorkBinding,
)
from quantbt.optimization.financial_work_ledger import build_financial_work_ledger
from quantbt.optimization.native_work_snapshot import NativeWorkSnapshotV1
from quantbt.optimization.work_capture import CapturedSpan, capture_actual_work, work_span
from quantbt.optimization.work_lineage import (
    LineageSnapshot, LogicalTask, PhysicalAccount, account_scope, task_scope,
)
from quantbt.optimization.work_telemetry import DEFINITIONS, ROLES, SOURCES

REVISION, REQUEST, NATIVE = "a" * 64, "b" * 64, "c" * 64
BINDING = NativeWorkBinding("/cold/unread-native.so", "d" * 64, NATIVE, "e" * 64)
PREBUILT = (("generation_contract", "prebuilt_financial_window_no_strategy_dispatch_v1"),)


def native(owner=1, *, generation=9, fills=3, commands=7, bars=False, order=True):
    return NativeWorkSnapshotV1(
        1, owner, generation, "committed_nonzero_execution_fill_events_v1",
        "submitted_execution_commands_including_rejected_v1", "actually_executed_scoring_bars_v1",
        fills, order, commands if order else None, "MEASURED" if order else "NOT_APPLICABLE",
        commands if order else 0, 0, 0, 0, 0, 0, 0, bars, None,
        "UNAVAILABLE" if bars else "NOT_APPLICABLE",
        "BAR_CONTROLLER_SCORING_CALENDAR_NOT_QUALIFIED" if bars else
        "EVENT_ONLY_FINANCIAL_OWNER_HAS_NO_SCORING_BAR_POPULATION_V1",
        fills is not None and not bars,
    )


def bridge(invocation=1, span=2, *, route="static", outcome="COMPLETE", work=None):
    values = {"batch": 1, "getter": 1} if route == "static" else {
        "construct": 1, "advance": 4, "submit": 2, "result": 1, "getter": 2, "close": 1}
    return FinancialBridgeRecord(invocation, span, REQUEST, route,
        tuple((name, values.get(name, 0)) for name in CALLS), 2 if route == "feedback" else 0,
        native(invocation) if work is None else work, outcome,
        None if outcome in {"COMPLETE", "PARTIAL"} else "builtins.LookupError", None, None)


def physical(row, task_id=1):
    return PhysicalAccount(row.invocation, row.source_span_id, task_id, row.request_contract,
        row.outcome, row.exception_type, row.capture_complete, row.capture_error_type, row.cleanup_error_type)


def snapshots(*, role="candidate_is", route="static", outcome="COMPLETE"):
    row = bridge(route=route, outcome=outcome)
    source = CapturedSpan(2, None, "financial_window", "cold.window", (), REQUEST, "execution",
        outcome, row.exception_type)
    task = LogicalTask(1, role, (), (1,), outcome=outcome, exception_type=row.exception_type,
        financial_span_id=2, request_contract=REQUEST, window_outcome=outcome,
        generations_bound=True, account_entered=True, account_outcome=outcome, bridge_invocations=(1,))
    lineage = LineageSnapshot("cold", REVISION, (task,), (
        CapturedSpan(1, None, "strategy_evaluation", "cold.generate", (), outcome="COMPLETE"), source),
        (physical(row),), True, ())
    return lineage, FinancialCaptureSnapshot("cold", REVISION, BINDING, (row,), "VERIFIED_CLOSED", None)


def data(lineage, financial):
    return build_financial_work_ledger(lineage, financial).metadata()


def counter(result, name, status, value):
    assert (result["counters"][name]["status"], result["counters"][name]["value"]) == (status, value)


@pytest.mark.parametrize("role", sorted(ROLES))
@pytest.mark.parametrize("route", ["static", "feedback"])
def test_disjoint_units_use_real_authorities_and_exclude_getters_and_close(role, route):
    lineage, financial = snapshots(role=role, route=route)
    result = data(lineage, financial)
    assert result["coverage_complete"] and result["counters_available"]
    assert not result["full_study_qualified"]
    assert result["source_clock_qualification"] == "NOT_ESTABLISHED_BY_COUNTER_RECONCILIATION"
    assert result["generation_dispatches"] == result["native_invocations"] == 1
    assert len(result["work_units"]) == 2
    counter(result, "strategy_evaluations", "MEASURED", 1)
    counter(result, "callbacks", "MEASURED", 0 if route == "static" else 2)
    counter(result, "native_boundary_calls", "MEASURED", 1 if route == "static" else 8)
    counter(result, "fills", "MEASURED", 3)
    counter(result, "commands", "MEASURED", 7)
    counter(result, "scored_bars", "NOT_APPLICABLE", None)
    generation, account = result["work_units"]
    assert generation["request_contract"] is generation["bridge_invocation"] is None
    assert account["request_contract"] == REQUEST
    for observation in account["counters"]:
        if observation["status"] == "MEASURED":
            assert observation["source"] == SOURCES[observation["name"]]
            assert observation["producer_revision"] == (
                NATIVE if observation["name"] in {"fills", "commands"} else REVISION)


def shared():
    lineage, financial = snapshots()
    second = bridge(2, 3)
    first = replace(lineage.logical_tasks[0], execution_key="exact", execution_attempt_id="first")
    other = replace(first, id=2, financial_span_id=3, bridge_invocations=(2,), execution_attempt_id="second")
    alias = LogicalTask(3, "candidate_is", (), (1,), disposition="ALIAS", outcome="REUSED", source_task_id=1,
        generations_bound=True)
    cached = replace(alias, id=4, disposition="CACHE_HIT", execution_key="exact",
        execution_attempt_id="fourth", reused_from_execution_attempt_id="first")
    lineage = replace(lineage, logical_tasks=(first, other, alias, cached),
        source_spans=(*lineage.source_spans, replace(lineage.source_spans[1], id=3)),
        physical_accounts=(*lineage.physical_accounts, physical(second, 2)))
    return lineage, replace(financial, records=(*financial.records, second))


def test_shared_generation_alias_and_cache_do_not_manufacture_work():
    lineage, financial = shared()
    result = data(lineage, financial)
    assert result["coverage_complete"]
    assert result["generation_dispatches"] == 1 and result["native_invocations"] == 2
    assert len(result["work_units"]) == 3 and len(result["logical_tasks"]) == 4
    assert result["work_units"][0]["task_ids"] == [1, 2, 3, 4]
    counter(result, "strategy_evaluations", "MEASURED", 1)
    counter(result, "fills", "MEASURED", 6)
    counter(result, "commands", "MEASURED", 14)


@pytest.mark.parametrize("disposition", ["ALIAS", "CACHE_HIT"])
def test_unresolved_reuse_keeps_prefix_but_blocks_total(disposition):
    lineage, financial = shared()
    task = replace(lineage.logical_tasks[-1], disposition=disposition, source_task_id=99)
    result = data(replace(lineage, logical_tasks=(*lineage.logical_tasks[:-1], task)), financial)
    assert f"unresolved_{disposition.lower()}:4" in result["reasons"]
    assert not result["coverage_complete"]
    counter(result, "fills", "UNAVAILABLE", None)
    assert result["work_units"][1]["counters"][2]["value"] == 3


@pytest.mark.parametrize("outcome", ["FAILED", "CANCELLED"])
def test_failed_or_cancelled_account_can_have_complete_counter_evidence(outcome):
    lineage, financial = snapshots(outcome=outcome)
    result = data(lineage, financial)
    assert result["coverage_complete"] and result["counters_available"]
    assert result["work_units"][1]["outcome"] == outcome
    assert result["financial_records"][0]["exception_type"] == "builtins.LookupError"
    counter(result, "fills", "MEASURED", 3)


def test_metric_failure_does_not_relabel_completed_account_as_failed():
    lineage, financial = snapshots()
    source = replace(lineage.source_spans[1], phase="measurement", outcome="FAILED",
        exception_type="builtins.ArithmeticError")
    task = replace(lineage.logical_tasks[0], outcome="FAILED", window_outcome="FAILED",
        exception_type="builtins.ArithmeticError", window_exception_type="builtins.ArithmeticError")
    result = data(replace(lineage, logical_tasks=(task,), source_spans=(lineage.source_spans[0], source)), financial)
    assert result["coverage_complete"]
    assert result["work_units"][1]["outcome"] == "COMPLETE"
    assert result["logical_tasks"][0]["outcome"] == "FAILED"


@pytest.mark.parametrize("bound", [False, True])
@pytest.mark.parametrize("failure", [ValueError("private"), KeyboardInterrupt("private")])
def test_actual_collector_preflight_before_or_after_binding_has_no_invented_account(bound, failure):
    class EmptyFinancial:
        closed = False
        def close(self): self.closed = True
        def snapshot(self):
            return FinancialCaptureSnapshot("cold", REVISION, BINDING, (),
                "VERIFIED_CLOSED" if self.closed else "OPEN", None)
    with capture_actual_work(run_id="cold", producer_revision=REVISION, lineage=True) as capture:
        capture._financial_work = EmptyFinancial()
        with work_span("strategy_evaluation", "cold.generate") as generation:
            generation_id = generation.id
        with pytest.raises(type(failure)):
            with task_scope("candidate_is", generation_ids=(generation_id,)):
                with work_span("financial_window", "cold.prepare") as source, account_scope(source.id) as handle:
                    if bound:
                        source.bind_request(REQUEST)
                        handle.bind_request(REQUEST)
                    raise failure
    assert capture.lineage_snapshot().coverage_complete
    result = capture.financial_work_ledger_snapshot().metadata()
    assert result["coverage_complete"] and result["counters_available"]
    assert result["native_invocations"] == result["financial_bridge_records"] == 0
    assert result["preaccount_attempts"] == 1
    assert result["work_units"][1]["kind"] == "financial_preflight"
    assert result["work_units"][1]["request_contract"] == (REQUEST if bound else None)
    assert "private" not in json.dumps(result)
    counter(result, "strategy_evaluations", "MEASURED", 1)
    for name in set(DEFINITIONS) - {"strategy_evaluations"}:
        counter(result, name, "NOT_APPLICABLE", None)


def test_terminal_generation_failure_remains_one_actual_dispatch():
    lineage, financial = snapshots(outcome="FAILED")
    generation = replace(lineage.source_spans[0], outcome="FAILED", exception_type="builtins.LookupError")
    source = replace(lineage.source_spans[1], phase="prepare", request_contract=None)
    task = replace(lineage.logical_tasks[0], request_contract=None, account_entered=False,
        account_outcome=None, bridge_invocations=())
    result = data(replace(lineage, logical_tasks=(task,), source_spans=(generation, source), physical_accounts=()),
        replace(financial, records=()))
    assert result["coverage_complete"] and result["preaccount_attempts"] == 1
    assert result["work_units"][0]["outcome"] == "FAILED"
    counter(result, "strategy_evaluations", "MEASURED", 1)


@pytest.mark.parametrize("field", ["generation", "window", "source"])
def test_empty_reason_tuple_cannot_hide_missing_generation_or_partial_window(field):
    lineage, financial = snapshots()
    task = lineage.logical_tasks[0]
    spans = lineage.source_spans
    if field == "generation":
        task = replace(task, generation_ids=())
    elif field == "window":
        task = replace(task, window_outcome="PARTIAL")
    else:
        spans = (spans[0], replace(spans[1], outcome="PARTIAL"))
    result = data(replace(lineage, logical_tasks=(task,), source_spans=spans), financial)
    assert not result["coverage_complete"] and result["reasons"]
    counter(result, "fills", "UNAVAILABLE", None)


@pytest.mark.parametrize("role,labels,allowed", [
    ("selected_replay", PREBUILT, True), ("candidate_is", PREBUILT, False),
    ("selected_replay", (), False),
    ("selected_replay", (("generation_contract", "almost-prebuilt"),), False),
])
def test_generation_exception_is_exact_and_only_for_prebuilt_selected_replay(role, labels, allowed):
    lineage, financial = snapshots()
    task = replace(lineage.logical_tasks[0], role=role, labels=labels, generation_ids=(), financial_span_id=1)
    row = replace(financial.records[0], source_span_id=1)
    lineage = replace(lineage, logical_tasks=(task,), source_spans=(replace(lineage.source_spans[1], id=1),),
        physical_accounts=(physical(row),))
    result = data(lineage, replace(financial, records=(row,)))
    assert result["coverage_complete"] is allowed
    counter(result, "strategy_evaluations", "NOT_APPLICABLE" if allowed else "UNAVAILABLE", None)


@pytest.mark.parametrize("state", ["native_missing", "fills_missing", "bars_unsupported", "capture_error", "partial"])
def test_missing_or_partial_producer_never_becomes_measured_zero(state):
    lineage, financial = snapshots()
    row = financial.records[0]
    if state == "native_missing": row = replace(row, native_work=None)
    elif state == "fills_missing": row = replace(row, native_work=native(fills=None))
    elif state == "bars_unsupported": row = replace(row, native_work=native(bars=True))
    elif state == "capture_error": row = replace(row, capture_error_type="builtins.LookupError")
    else: row = replace(row, outcome="PARTIAL")
    task = replace(lineage.logical_tasks[0], account_outcome=row.outcome)
    result = data(replace(lineage, logical_tasks=(task,), physical_accounts=(physical(row),)),
        replace(financial, records=(row,)))
    assert not result["coverage_complete"] and not result["counters_available"]
    counter(result, "fills", "UNAVAILABLE", None)
    assert result["work_units"][0]["counters"][0]["value"] == 1


def test_command_inapplicability_and_observed_zero_remain_distinct():
    lineage, financial = snapshots()
    row = replace(financial.records[0], native_work=native(fills=0, commands=0, order=False))
    result = data(replace(lineage, physical_accounts=(physical(row),)), replace(financial, records=(row,)))
    assert result["coverage_complete"]
    counter(result, "fills", "MEASURED", 0)
    counter(result, "commands", "NOT_APPLICABLE", None)


@pytest.mark.parametrize("mutation", ["role", "unstarted", "orphan", "bridge", "request", "span", "window_status"])
def test_unresolved_lineage_blocks_totals_but_preserves_known_units(mutation):
    lineage, financial = snapshots()
    task = lineage.logical_tasks[0]
    if mutation == "role": task = replace(task, role=None)
    elif mutation == "unstarted": task = replace(task, outcome="NOT_STARTED")
    elif mutation == "orphan": task = replace(task, generation_ids=())
    elif mutation == "bridge": task = replace(task, bridge_invocations=(99,))
    elif mutation == "request": task = replace(task, request_contract="f" * 64)
    elif mutation == "span": task = replace(task, financial_span_id=99)
    else: task = replace(task, window_outcome="FAILED")
    result = data(replace(lineage, logical_tasks=(task,)), financial)
    assert not result["coverage_complete"]
    assert len(result["work_units"]) >= 2
    counter(result, "commands", "UNAVAILABLE", None)


@pytest.mark.parametrize("new_generation", [9, 10])
def test_same_native_owner_is_overlap_even_with_a_new_commit_cursor(new_generation):
    lineage, financial = shared()
    first, second = financial.records
    second = replace(second, native_work=native(owner=1, generation=new_generation))
    result = data(lineage, replace(financial, records=(first, second)))
    assert "overlapping_native_owner:2" in result["reasons"]
    counter(result, "fills", "UNAVAILABLE", None)


@pytest.mark.parametrize("dispatch", [{}, {"batch": 2}, {"construct": 1}, {"batch": 1, "construct": 1}])
def test_native_owner_requires_exact_route_dispatch_census(dispatch):
    lineage, financial = snapshots()
    row = replace(financial.records[0], calls=tuple((name, dispatch.get(name, 0)) for name in CALLS))
    result = data(lineage, replace(financial, records=(row,)))
    assert "native_dispatch_population_mismatch:1" in result["reasons"]
    assert not result["coverage_complete"]


@pytest.mark.parametrize("mutation", ["run", "revision", "duplicate_task", "duplicate_source", "unordered_source", "mutable_labels"])
def test_invalid_identity_or_immutable_census_is_rejected(mutation):
    lineage, financial = snapshots()
    if mutation == "run": financial = replace(financial, run_id="other")
    elif mutation == "revision": financial = replace(financial, producer_revision="f" * 64)
    elif mutation == "duplicate_task": lineage = replace(lineage, logical_tasks=lineage.logical_tasks * 2)
    elif mutation == "duplicate_source": lineage = replace(lineage, source_spans=lineage.source_spans * 2)
    elif mutation == "unordered_source": lineage = replace(lineage, source_spans=lineage.source_spans[::-1])
    else: lineage = replace(lineage, logical_tasks=(replace(lineage.logical_tasks[0], labels=[]),))
    with pytest.raises(ValueError): data(lineage, financial)


def test_missing_binding_and_open_capture_do_not_certify_known_prefix():
    lineage, financial = snapshots()
    for source, native_capture in ((lineage, None), (replace(lineage, capture_closed=False), financial),
        (lineage, replace(financial, identity_status="OPEN"))):
        result = data(source, native_capture)
        assert not result["coverage_complete"] and not result["counters_available"]
        assert result["reasons"]


def test_account_join_preserves_error_provenance_and_execution_phase():
    lineage, financial = snapshots(outcome="FAILED")
    wrong = replace(lineage.physical_accounts[0], exception_type="builtins.ValueError")
    result = data(replace(lineage, physical_accounts=(wrong,)), financial)
    assert "physical_account_join_mismatch:1" in result["reasons"]
    result = data(replace(lineage, source_spans=(lineage.source_spans[0],
        replace(lineage.source_spans[1], phase="prepare"))), financial)
    assert "bridge_before_execution_phase:1" in result["reasons"]


def test_exports_are_detached_and_original_snapshots_and_units_are_frozen():
    lineage, financial = snapshots()
    ledger = build_financial_work_ledger(lineage, financial)
    before = ledger.metadata()
    exported = ledger.metadata()
    exported["counters"]["fills"]["value"] = 999
    exported["work_units"][0]["counters"][0]["value"] = 999
    exported["logical_tasks"][0]["generation_ids"].append(999)
    assert ledger.metadata() == before
    with pytest.raises(FrozenInstanceError): ledger.units[0].role = "deployment"
    with pytest.raises(FrozenInstanceError): ledger.lineage.capture_closed = False


@pytest.mark.parametrize("changes", [
    {"request_contract": REQUEST}, {"bridge_invocation": 1}, {"task_ids": [1]},
    {"task_ids": (1, 1)}, {"role": "unqualified"}, {"terminal": 1},
    {"outcome": "PARTIAL"}, {"source_span_id": 0}, {"reasons": ["mutable"]},
])
def test_work_unit_rejects_invented_identity_or_mutable_fields(changes):
    lineage, financial = snapshots()
    unit = build_financial_work_ledger(lineage, financial).units[0]
    with pytest.raises(ValueError): replace(unit, **changes)


def test_source_reasons_cannot_be_cleared_by_a_later_successful_account():
    lineage, financial = snapshots()
    result = data(replace(lineage, reasons=("retained_source_failure",)), financial)
    assert result["reasons"] == ["retained_source_failure"]
    assert not result["coverage_complete"]
    counter(result, "fills", "UNAVAILABLE", None)


def test_derived_units_and_reasons_cannot_be_replaced_to_hide_source_work():
    lineage, financial = snapshots()
    ledger = build_financial_work_ledger(lineage, financial)
    with pytest.raises((ValueError, TypeError), match=r"field units .*init=False"):
        replace(ledger, units=ledger.units[:1])
    with pytest.raises((ValueError, TypeError), match=r"field reasons .*init=False"):
        replace(ledger, reasons=())
    assert replace(ledger).metadata() == ledger.metadata()


@pytest.mark.parametrize("reference", [None, "second", "nonexistent"])
def test_cache_attempt_reference_must_match_the_named_origin(reference):
    lineage, financial = shared()
    task = replace(lineage.logical_tasks[-1], reused_from_execution_attempt_id=reference)
    result = data(replace(lineage, logical_tasks=(*lineage.logical_tasks[:-1], task)), financial)
    assert "unresolved_cache_hit:4" in result["reasons"]
    assert not result["coverage_complete"]


def test_capture_without_lineage_never_builds_financial_ledger(monkeypatch):
    import quantbt.optimization.financial_work_ledger as module
    monkeypatch.setattr(module, "build_financial_work_ledger", lambda *args: pytest.fail("disabled dispatch"))
    with capture_actual_work(run_id="disabled", producer_revision=REVISION) as capture:
        assert capture.financial_work_ledger_snapshot() is None
    assert capture.financial_work_ledger_snapshot() is None
