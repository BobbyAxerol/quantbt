"""Authored cold records only: no account, native producer, JIT or financial proof."""
import builtins
from dataclasses import FrozenInstanceError, replace
import importlib
from pathlib import Path
import pickle
import sys
from types import ModuleType, SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2] / "src/quantbt"
PACKAGE = "_q12116_numba_unit_ledger_cold"
REVISION, REQUEST = "a" * 64, "b" * 64
RUNTIME_MODULES = frozenset({"numba", "quantbt_native", "vectorized", "engine",
                             "native_vectorized", "financial_work", "legacy_native_work"})
KERNEL_NAMES = frozenset({"_engine_units_v2", "_engine_units", "_engine_pct_equity",
                          "_engine_portfolio", "_run_target_arrays", "run_financial_request"})


class NoNumba:
    def __init__(self, original):
        self.original = original

    def __call__(self, name, *args, **kwargs):
        if RUNTIME_MODULES.intersection(name.split(".")):
            raise AssertionError("runtime import forbidden in cold ledger tests: " + name)
        return self.original(name, *args, **kwargs)


@pytest.fixture
def cold(monkeypatch):
    # Empty package shells avoid core.__init__, which eagerly imports kernels.
    for suffix, path in (("", ROOT), (".core", ROOT / "core"),
                         (".optimization", ROOT / "optimization")):
        name = PACKAGE + suffix
        package = ModuleType(name)
        package.__path__ = [str(path)]
        package.__package__ = name
        monkeypatch.setitem(sys.modules, name, package)
    monkeypatch.setattr(builtins, "__import__", NoNumba(builtins.__import__))
    monkeypatch.setattr(importlib, "import_module", NoNumba(importlib.import_module))
    previous_profile = sys.getprofile()

    def deny_kernel(frame, event, arg):
        if event == "call" and frame.f_code.co_name in KERNEL_NAMES:
            raise AssertionError("kernel execution forbidden in cold ledger tests")
        if previous_profile is not None:
            previous_profile(frame, event, arg)

    sys.setprofile(deny_kernel)
    try:
        modules = {name: importlib.import_module(PACKAGE + path) for name, path in (
            ("work", ".core.numba_units_work"), ("capture", ".optimization.numba_unit_capture"),
            ("plan", ".optimization.source_work_plan"), ("source", ".optimization.work_capture"),
            ("lineage", ".optimization.work_lineage"), ("telemetry", ".optimization.work_telemetry"),
            ("ledger", ".optimization.numba_unit_ledger"))}
        yield SimpleNamespace(**modules, deny_kernel=deny_kernel)
    finally:
        sys.setprofile(previous_profile)
        for name in tuple(sys.modules):
            if name == PACKAGE or name.startswith(PACKAGE + "."):
                sys.modules.pop(name, None)


def owner(cold, *, steps=2, commands=3, fills=2, returned=True, unfinished=False,
          liquidation_reason=0, tails=0):
    c = cold.work
    raw = c.new_numba_units_work()
    for slot in (c.WORK_ENTERED, c.WORK_STARTED, c.WORK_OPENING_ENTERED, c.WORK_OPENING_COMPLETED):
        raw[slot] = 1
    raw[c.WORK_EXECUTABLE_ENTERED] = steps + int(unfinished)
    raw[c.WORK_EXECUTABLE_COMPLETED] = steps
    raw[c.WORK_LAST_ENTERED_BAR_PLUS_ONE] = steps + 1 + int(unfinished) if steps or unfinished else 0
    raw[c.WORK_LAST_COMPLETED_BAR_PLUS_ONE] = steps + 1 if steps else 0
    raw[c.WORK_SUBMITTED_COMMANDS] = commands
    raw[c.WORK_COMMITTED_FILLS] = fills
    raw[c.WORK_LIQUIDATION_REASON] = liquidation_reason
    raw[c.WORK_LIQUIDATION_COMPLETED] = int(liquidation_reason != 0)
    raw[c.WORK_TAIL_ENTERED] = raw[c.WORK_TAIL_COMPLETED] = tails
    raw[c.WORK_RETURNED] = int(returned)
    raw[c.WORK_STAGE] = (c.STAGE_RETURNED if returned else c.STAGE_EXECUTABLE if unfinished else
                         c.STAGE_EXECUTABLE_COMPLETED if steps else c.STAGE_OPENING_COMPLETED)
    return c.freeze_numba_units_work(raw)


def record(cold, invocation=1, *, task_id=1, raw_owner=None, **changes):
    raw_owner = owner(cold) if raw_owner is None else raw_owner
    values = dict(invocation=invocation, task_ids=() if task_id is None else (task_id,),
        parent_span_id=None, request_sha256=REQUEST, dispatches=1, dispatch_outcome="COMPLETE",
        owner=raw_owner, raw_owner_words=raw_owner.values, closed=True)
    values.update(changes)
    return cold.capture.NumbaUnitRecord(**values)


def plan(cold, *, role="candidate_is", tasks=None, sources=None, **changes):
    # The complete planner roster is authored independently of capture records.
    if tasks is None:
        tasks = (cold.lineage.LogicalTask(1, role, (), (1,), outcome="COMPLETE", generations_bound=True),)
    if sources is None:
        sources = (cold.source.CapturedSpan(1, None, "strategy_evaluation", "cold.generate", (),
                                           outcome="COMPLETE"),)
    return cold.plan.WorkPlanSnapshotV1("cold", REVISION, tasks, sources, True, **changes)


def capture(cold, rows=None, **changes):
    values = dict(run_id="cold", producer_revision=REVISION,
                  records=(record(cold),) if rows is None else rows, capture_closed=True)
    values.update(changes)
    return cold.capture.NumbaUnitCaptureSnapshot(**values)


def data(cold, source_plan=None, snapshot=None):
    return cold.ledger.build_numba_unit_ledger(
        plan(cold) if source_plan is None else source_plan,
        capture(cold) if snapshot is None else snapshot).metadata()


def counter(result, name, status, value):
    assert (result["counters"][name]["status"], result["counters"][name]["value"]) == (status, value)


def accounts(result):
    return [unit for unit in result["work_units"] if unit["kind"] != "strategy_dispatch"]


def evidence(unit, name):
    return next(c for c in unit["counters"] if c["name"] == name)


@pytest.mark.parametrize("role", ["candidate_is", "counterfactual_forward", "history_label",
                                  "observer_forward", "deployment", "selected_replay"])
def test_explicit_calendar_authorities_and_qualification_limits(cold, role):
    source_plan = plan(cold, role=role)
    result = data(cold, source_plan)
    assert result["coverage_complete"] and result["capture_complete"]
    assert result["source_plan_schema"] == source_plan.schema
    assert result["scoring_unit"] == "numba_units_executable_calendar_steps_v1"
    assert result["scoring_calendar"]["owner_field"] == "WORK_EXECUTABLE_COMPLETED"
    assert result["scoring_calendar"]["opening_included"] is False
    assert not result["full_study_qualified"]
    for name in ("source_clock_qualification", "financial_qualification"):
        assert result[name] == "NOT_ESTABLISHED_BY_COUNTER_RECONCILIATION"
    for name, value in (("strategy_evaluations", 1), ("commands", 3), ("fills", 2), ("scored_bars", 2)):
        counter(result, name, "MEASURED", value)
    for name in ("callbacks", "native_boundary_calls"):
        counter(result, name, "NOT_APPLICABLE", None)
    account = accounts(result)[0]
    assert account["role"] == role and account["kernel_returned"] == 1
    for name in ("fills", "commands", "scored_bars"):
        assert evidence(account, name)["source"] == cold.telemetry.SOURCES[name]
    assert not source_plan.logical_tasks[0].account_entered
    assert source_plan.logical_tasks[0].financial_span_id is None
    assert "financial_binding" not in result and "native_binding" not in result


def test_opening_only_and_flat_work_are_measured_zero_not_na(cold):
    row = record(cold, raw_owner=owner(cold, steps=0, commands=0, fills=0))
    assert row.owner.scored_bars is None
    assert row.owner.scored_bars_reason == cold.work.SCORING_CALENDAR_UNRATIFIED
    result = data(cold, snapshot=capture(cold, (row,)))
    for name in ("fills", "commands", "scored_bars"):
        counter(result, name, "MEASURED", 0)
    counter(result, "native_boundary_calls", "NOT_APPLICABLE", None)
    assert result["coverage_complete"]


@pytest.mark.parametrize("reason", [1, 2, 3])
def test_completed_liquidation_transition_and_tails_are_steps_not_extra_units(cold, reason):
    row = record(cold, raw_owner=owner(cold, steps=5, liquidation_reason=reason, tails=3))
    result = data(cold, snapshot=capture(cold, (row,)))
    counter(result, "scored_bars", "MEASURED", 5)
    counter(result, "fills", "MEASURED", 2)
    assert len(accounts(result)) == 1 and len(result["work_units"]) == 2


def test_shared_generation_and_alias_cache_have_all_consumers_but_two_accounts(cold):
    first = replace(plan(cold).logical_tasks[0], execution_key="same", execution_attempt_id="first")
    second = replace(first, id=2, role="counterfactual_forward", execution_attempt_id="second")
    alias = cold.lineage.LogicalTask(3, "history_label", (), (1,), disposition="ALIAS",
                                    outcome="REUSED", source_task_id=1, generations_bound=True)
    cached = replace(alias, id=4, disposition="CACHE_HIT", execution_key="same",
                     execution_attempt_id="fourth", reused_from_execution_attempt_id="first")
    source_plan = plan(cold, tasks=(first, second, alias, cached))
    result = data(cold, source_plan, capture(cold, (record(cold), record(cold, 2, task_id=2))))
    assert result["coverage_complete"] and result["expected_physical_tasks"] == 2
    generation = result["work_units"][0]
    assert generation["role"] == "candidate_is" and generation["task_ids"] == [1, 2, 3, 4]
    assert generation["request_contract"] is None and generation["invocation"] is None
    counter(result, "strategy_evaluations", "MEASURED", 1)
    counter(result, "commands", "MEASURED", 6)
    counter(result, "fills", "MEASURED", 4)


def test_record_order_does_not_define_expected_order_or_merge_replay_deployment(cold):
    first = replace(plan(cold).logical_tasks[0], execution_attempt_id="attempt-1", outcome="FAILED")
    second = replace(first, id=2, execution_attempt_id="attempt-2", role="selected_replay", outcome="COMPLETE")
    third = replace(second, id=3, execution_attempt_id="attempt-3", role="deployment")
    source_plan = plan(cold, tasks=(first, second, third))
    failed = record(cold, 2, task_id=1, dispatch_outcome="FAILED", dispatch_exception_type="cold.Failure")
    rows = (record(cold, 1, task_id=3), failed, record(cold, 3, task_id=2))
    result = data(cold, source_plan, capture(cold, rows))
    assert result["coverage_complete"]
    assert [u["task_ids"] for u in accounts(result)] == [[1], [2], [3]]
    assert [u["invocation"] for u in accounts(result)] == [2, 3, 1]
    assert result["expected_unit_ids"] == ["cold/generation/1", "cold/task/1", "cold/task/2", "cold/task/3"]
    counter(result, "strategy_evaluations", "MEASURED", 1)
    counter(result, "fills", "MEASURED", 6)


@pytest.mark.parametrize("missing_snapshot", [False, True])
def test_independent_missing_roster_never_becomes_a_smaller_observed_total(cold, missing_snapshot):
    first = plan(cold).logical_tasks[0]
    source_plan = plan(cold, tasks=(first, replace(first, id=2)))
    ledger = cold.ledger.build_numba_unit_ledger(source_plan, None if missing_snapshot else capture(cold))
    result = ledger.metadata()
    assert not result["coverage_complete"] and len(accounts(result)) == 2
    assert accounts(result)[-1]["invocation"] is None
    assert evidence(accounts(result)[-1], "fills")["status"] == "UNAVAILABLE"
    counter(result, "fills", "UNAVAILABLE", None)
    counter(result, "strategy_evaluations", "MEASURED", 1)
    if not missing_snapshot:
        assert evidence(accounts(result)[0], "fills")["value"] == 2


def test_planned_unentered_task_does_not_certify_zero_from_account_entered_false(cold):
    task = replace(plan(cold).logical_tasks[0], outcome="NOT_STARTED")
    result = data(cold, plan(cold, tasks=(task,)), capture(cold, ()))
    assert "task_not_started:1" in result["reasons"]
    assert not result["coverage_complete"]
    assert all(evidence(accounts(result)[0], name)["value"] is None
               for name in ("fills", "commands", "scored_bars"))


def test_unbound_record_is_retained_but_cannot_supply_its_own_roster(cold):
    result = data(cold, snapshot=capture(cold, (record(cold, task_id=None),)))
    assert "numba_task_unbound:1" in result["reasons"]
    assert accounts(result)[0]["kind"] == "numba_unresolved"
    assert result["numba_records"][0]["task_ids"] == []
    counter(result, "fills", "UNAVAILABLE", None)


@pytest.mark.parametrize("case", ["foreign_task", "nonphysical", "duplicate_owner", "duplicate_attempt"])
def test_conflicting_task_or_owner_identities_are_rejected(cold, case):
    source_plan, rows = plan(cold), (record(cold),)
    if case == "foreign_task":
        rows = (record(cold, task_id=99),)
    elif case == "nonphysical":
        alias = replace(source_plan.logical_tasks[0], id=2, disposition="ALIAS", outcome="REUSED", source_task_id=1)
        source_plan = plan(cold, tasks=(*source_plan.logical_tasks, alias))
        rows = (record(cold, task_id=2),)
    elif case == "duplicate_owner":
        rows = (*rows, record(cold, 2))
    else:
        first = replace(source_plan.logical_tasks[0], execution_attempt_id="same")
        source_plan = plan(cold, tasks=(first, replace(first, id=2)))
    with pytest.raises(ValueError):
        cold.ledger.build_numba_unit_ledger(source_plan, capture(cold, rows))


@pytest.mark.parametrize("conflicting", [False, True])
def test_duplicate_delivery_ids_are_rejected_not_implicitly_deduplicated(cold, conflicting):
    row = record(cold)
    copy = replace(row, request_sha256="c" * 64) if conflicting else row
    with pytest.raises(ValueError):
        cold.ledger.build_numba_unit_ledger(plan(cold), capture(cold, (row, copy)))


@pytest.mark.parametrize("changes", [dict(run_id="foreign"), dict(producer_revision="c" * 64)])
def test_foreign_run_and_producer_revision_are_rejected(cold, changes):
    with pytest.raises(ValueError, match="producer identities"):
        cold.ledger.build_numba_unit_ledger(plan(cold), capture(cold, **changes))


def test_explicit_request_is_compared_without_demanding_a_financial_span(cold):
    task = replace(plan(cold).logical_tasks[0], request_contract=REQUEST)
    source_plan = plan(cold, tasks=(task,))
    assert data(cold, source_plan)["coverage_complete"]
    assert task.financial_span_id is None
    with pytest.raises(ValueError, match="request identity mismatch"):
        data(cold, source_plan, capture(cold, (record(cold, request_sha256="c" * 64),)))


@pytest.mark.parametrize("parent", [None, 1])
def test_original_parent_span_is_optional_and_not_a_financial_window(cold, parent):
    result = data(cold, snapshot=capture(cold, (record(cold, parent_span_id=parent),)))
    assert result["coverage_complete"] and accounts(result)[0]["source_span_id"] == parent


@pytest.mark.parametrize("foreign", [False, True])
def test_foreign_or_unrelated_generation_parent_is_rejected(cold, foreign):
    source_plan = plan(cold)
    other = replace(source_plan.source_spans[0], id=2)
    source_plan = plan(cold, sources=(*source_plan.source_spans, other))
    with pytest.raises(ValueError, match="source|generation"):
        data(cold, source_plan, capture(cold, (record(cold, parent_span_id=99 if foreign else 2),)))


def test_first_consumer_role_is_not_replaced_by_a_later_bound_role(cold):
    first = plan(cold, role=None).logical_tasks[0]
    second = replace(first, id=2, role="deployment")
    result = data(cold, plan(cold, tasks=(first, second)),
                  capture(cold, (record(cold), record(cold, 2, task_id=2))))
    assert result["work_units"][0]["role"] is None
    assert result["work_units"][0]["task_ids"] == [1, 2]
    assert not result["coverage_complete"] and "task_role_unbound:1" in result["reasons"]


@pytest.mark.parametrize("outcome", ["FAILED", "CANCELLED"])
@pytest.mark.parametrize("tuple_ready", [False, True])
def test_terminal_failed_or_cancelled_prefix_counts_do_not_require_body_return(cold, outcome, tuple_ready):
    task = replace(plan(cold).logical_tasks[0], outcome=outcome)
    prefix = owner(cold, steps=2, commands=6, fills=2, returned=tuple_ready, unfinished=not tuple_ready)
    row = record(cold, raw_owner=prefix, dispatch_outcome=outcome, dispatch_exception_type="cold.CustomError")
    result = data(cold, plan(cold, tasks=(task,)), capture(cold, (row,)))
    assert result["coverage_complete"] and accounts(result)[0]["outcome"] == outcome
    assert accounts(result)[0]["dispatch_outcome"] == outcome
    assert accounts(result)[0]["kernel_returned"] == int(tuple_ready)
    counter(result, "commands", "MEASURED", 6)
    counter(result, "fills", "MEASURED", 2)
    counter(result, "scored_bars", "MEASURED", 2)


def test_post_return_adapter_failure_does_not_erase_completed_kernel_counts(cold):
    task = replace(plan(cold).logical_tasks[0], outcome="FAILED", exception_type="cold.AdapterError")
    row = record(cold, adapter_exception_type="cold.AdapterError")
    result = data(cold, plan(cold, tasks=(task,)), capture(cold, (row,)))
    assert result["coverage_complete"]
    assert accounts(result)[0]["outcome"] == "COMPLETE" and accounts(result)[0]["kernel_returned"] == 1
    assert result["logical_tasks"][0]["outcome"] == "FAILED"
    assert result["numba_records"][0]["adapter_exception_type"] == "cold.AdapterError"
    counter(result, "fills", "MEASURED", 2)


def test_dispatcher_return_does_not_invent_a_raw_tuple_ready_marker(cold):
    row = record(cold, raw_owner=owner(cold, returned=False))
    result = data(cold, snapshot=capture(cold, (row,)))
    assert accounts(result)[0]["dispatch_outcome"] == "COMPLETE"
    assert accounts(result)[0]["kernel_returned"] == 0
    counter(result, "scored_bars", "MEASURED", 2)


def test_unavailable_raw_return_marker_is_not_python_dispatch_failure(cold):
    words = list(owner(cold).values)
    words[cold.work.WORK_INTEGRITY_MASK] = 1 << cold.work.WORK_RETURNED
    prefix = cold.work.NumbaUnitOwnerSnapshot(tuple(words))
    result = data(cold, snapshot=capture(cold, (record(cold, raw_owner=prefix),)))
    assert accounts(result)[0]["dispatch_outcome"] == "COMPLETE"
    assert accounts(result)[0]["kernel_returned"] is None
    assert "numba_owner_flags_present:1" in result["reasons"]
    assert not result["coverage_complete"]
    counter(result, "fills", "MEASURED", 2)


def test_unclosed_prefix_remains_in_units_but_not_total(cold):
    task = replace(plan(cold).logical_tasks[0], outcome="FAILED")
    row = record(cold, raw_owner=owner(cold, returned=False, unfinished=True),
                 dispatch_outcome="FAILED", dispatch_exception_type="cold.Error", closed=False)
    result = data(cold, plan(cold, tasks=(task,)), capture(cold, (row,)))
    assert not result["coverage_complete"]
    assert evidence(accounts(result)[0], "fills")["status"] == "MEASURED"
    assert evidence(accounts(result)[0], "fills")["value"] == 2
    counter(result, "fills", "UNAVAILABLE", None)
    counter(result, "strategy_evaluations", "MEASURED", 1)


def test_dispatcher_failure_before_kernel_entry_has_observed_zero_not_guessed_zero(cold):
    fresh = cold.work.freeze_numba_units_work(cold.work.new_numba_units_work())
    task = replace(plan(cold).logical_tasks[0], outcome="FAILED")
    row = record(cold, raw_owner=fresh, dispatch_outcome="FAILED", dispatch_exception_type="cold.ConversionError")
    result = data(cold, plan(cold, tasks=(task,)), capture(cold, (row,)))
    assert result["coverage_complete"] and accounts(result)[0]["kernel_returned"] == 0
    for name in ("fills", "commands", "scored_bars"):
        counter(result, name, "MEASURED", 0)


@pytest.mark.parametrize("outcome", ["ACTIVE", "COMPLETE"])
def test_unreceived_owner_is_unavailable_not_an_empty_account(cold, outcome):
    row = record(cold, owner=None, raw_owner_words=None, closed=False, dispatch_outcome=outcome)
    result = data(cold, snapshot=capture(cold, (row,)))
    assert not result["coverage_complete"]
    assert accounts(result)[0]["kernel_returned"] is None
    for name in ("fills", "commands", "scored_bars"):
        counter(result, name, "UNAVAILABLE", None)
    counter(result, "callbacks", "NOT_APPLICABLE", None)


@pytest.mark.parametrize("outcome", ["FAILED", "CANCELLED"])
@pytest.mark.parametrize("bound_request", [None, REQUEST])
def test_preparation_failure_needs_closed_positive_no_dispatch_record_for_zero(cold, outcome, bound_request):
    task = replace(plan(cold).logical_tasks[0], outcome=outcome)
    source_plan = plan(cold, tasks=(task,))
    row = cold.capture.NumbaUnitRecord(1, (1,), None, request_sha256=bound_request,
        preparation_exception_type="cold.PreparationError", closed=True)
    result = data(cold, source_plan, capture(cold, (row,)))
    assert result["coverage_complete"] and accounts(result)[0]["kind"] == "numba_preflight"
    assert accounts(result)[0]["outcome"] == outcome
    for name in ("fills", "commands", "scored_bars"):
        counter(result, name, "MEASURED", 0)
    missing = data(cold, source_plan, capture(cold, ()))
    counter(missing, "fills", "UNAVAILABLE", None)
    unclosed = data(cold, source_plan, capture(cold, (replace(row, closed=False),)))
    counter(unclosed, "fills", "UNAVAILABLE", None)


@pytest.mark.parametrize("case", ["owner_error", "positive_raw", "flagged_raw", "intent_only"])
def test_unqualified_predispatch_records_do_not_certify_zero(cold, case):
    task = replace(plan(cold).logical_tasks[0], outcome="FAILED")
    values = dict(preparation_exception_type="cold.PreparationError", closed=True)
    if case == "owner_error":
        values["owner_error_type"] = "cold.CaptureError"
    elif case == "positive_raw":
        values["raw_owner_words"] = owner(cold).values
    elif case == "flagged_raw":
        words = list(cold.work.freeze_numba_units_work(cold.work.new_numba_units_work()).values)
        words[cold.work.WORK_INTEGRITY_MASK] = 1 << cold.work.WORK_SUBMITTED_COMMANDS
        values["raw_owner_words"] = tuple(words)
    else:
        values["preparation_exception_type"] = None
    row = cold.capture.NumbaUnitRecord(1, (1,), None, **values)
    result = data(cold, plan(cold, tasks=(task,)), capture(cold, (row,)))
    assert not result["coverage_complete"]
    for name in ("fills", "commands", "scored_bars"):
        counter(result, name, "UNAVAILABLE", None)


def test_owner_error_keeps_raw_words_without_promoting_them_to_authority(cold):
    words = list(owner(cold).values)
    words[cold.work.WORK_RESERVED[0]] = 9
    row = record(cold, owner=None, raw_owner_words=tuple(words), owner_error_type="cold.InvalidRawOwner")
    result = data(cold, snapshot=capture(cold, (row,)))
    assert not result["coverage_complete"]
    assert accounts(result)[0]["raw_owner_words"] == words
    assert result["numba_records"][0]["raw_owner_words"] == words
    for name in ("fills", "commands", "scored_bars"):
        counter(result, name, "UNAVAILABLE", None)
    counter(result, "strategy_evaluations", "MEASURED", 1)


@pytest.mark.parametrize("name", ["fills", "commands", "scored_bars"])
@pytest.mark.parametrize("flag", ["overflow", "integrity"])
def test_raw_flags_make_only_affected_counter_unavailable_and_preserve_raw_prefix(cold, name, flag):
    slot = {"fills": cold.work.WORK_COMMITTED_FILLS, "commands": cold.work.WORK_SUBMITTED_COMMANDS,
            "scored_bars": cold.work.WORK_EXECUTABLE_COMPLETED}[name]
    words = list(owner(cold).values)
    mask = cold.work.WORK_OVERFLOW_MASK if flag == "overflow" else cold.work.WORK_INTEGRITY_MASK
    words[mask] = 1 << slot
    if flag == "overflow":
        words[slot] = cold.work.UINT64_MAX
    prefix = cold.work.NumbaUnitOwnerSnapshot(tuple(words))
    result = data(cold, snapshot=capture(cold, (record(cold, raw_owner=prefix),)))
    assert not result["coverage_complete"] and accounts(result)[0]["raw_owner_words"][slot] == words[slot]
    counter(result, name, "UNAVAILABLE", None)
    for other, value in (("fills", 2), ("commands", 3), ("scored_bars", 2)):
        if other != name:
            counter(result, other, "MEASURED", value)


def test_python_integer_reduction_does_not_wrap_unflagged_owner_values(cold):
    first = plan(cold).logical_tasks[0]
    source_plan = plan(cold, tasks=(first, replace(first, id=2)))
    prefix = owner(cold, commands=cold.work.UINT64_MAX)
    rows = (record(cold, raw_owner=prefix), record(cold, 2, task_id=2, raw_owner=prefix))
    result = data(cold, source_plan, capture(cold, rows))
    counter(result, "commands", "MEASURED", 2 * cold.work.UINT64_MAX)


def test_partial_source_dispatch_has_known_unit_prefix_not_complete_strategy_total(cold):
    source_plan = plan(cold)
    source_plan = replace(source_plan, source_spans=(replace(source_plan.source_spans[0], outcome="PARTIAL"),))
    result = data(cold, source_plan)
    counter(result, "strategy_evaluations", "UNAVAILABLE", None)
    counter(result, "fills", "MEASURED", 2)
    assert evidence(result["work_units"][0], "strategy_evaluations")["value"] == 1


@pytest.mark.parametrize("kind", ["financial_window", "user_callback", "execution_crossing", "external_submission"])
def test_other_source_owner_scopes_block_all_route_claims(cold, kind):
    source_plan = plan(cold)
    other = cold.source.CapturedSpan(2, None, kind, "cold.other_owner", (), outcome="COMPLETE",
                                    phase="prepare" if kind == "financial_window" else None)
    result = data(cold, replace(source_plan, source_spans=(*source_plan.source_spans, other)))
    assert not result["coverage_complete"]
    assert f"unsupported_source_owner_scope:2:{kind}" in result["reasons"]
    assert all(c["status"] == "UNAVAILABLE" for c in result["counters"].values())
    assert evidence(accounts(result)[0], "fills")["value"] == 2


@pytest.mark.parametrize("changes", [dict(financial_span_id=2), dict(account_entered=True),
    dict(window_outcome="FAILED"), dict(account_outcome="COMPLETE"), dict(bridge_invocations=(1,))])
def test_other_account_owner_claims_do_not_impersonate_financial_reconciliation(cold, changes):
    task = replace(plan(cold).logical_tasks[0], **changes)
    result = data(cold, plan(cold, tasks=(task,)))
    assert not result["coverage_complete"] and "unsupported_financial_owner_scope:1" in result["reasons"]


@pytest.mark.parametrize("case", ["missing_generation", "unbound_generation", "source_open", "capture_open", "capacity"])
def test_incomplete_censuses_and_binding_are_not_qualified(cold, case):
    source_plan, snapshot = plan(cold), capture(cold)
    if case == "missing_generation":
        source_plan = replace(source_plan, source_spans=())
    elif case == "unbound_generation":
        source_plan = replace(source_plan, logical_tasks=(replace(source_plan.logical_tasks[0], generations_bound=False),))
    elif case == "source_open":
        source_plan = replace(source_plan, capture_closed=False)
    elif case == "capture_open":
        snapshot = replace(snapshot, capture_closed=False)
    else:
        source_plan = replace(source_plan, reasons=("capacity_exceeded",))
    result = data(cold, source_plan, snapshot)
    assert not result["coverage_complete"] and result["reasons"]
    counter(result, "fills", "UNAVAILABLE", None)


@pytest.mark.parametrize("disposition", ["ALIAS", "CACHE_HIT"])
def test_unresolved_reuse_has_no_additional_account(cold, disposition):
    first = plan(cold).logical_tasks[0]
    reused = replace(first, id=2, disposition=disposition, outcome="REUSED", source_task_id=99)
    result = data(cold, plan(cold, tasks=(first, reused)))
    assert f"unresolved_{disposition.lower()}:2" in result["reasons"]
    assert len(accounts(result)) == 1


@pytest.mark.parametrize("disposition", ["ALIAS", "CACHE_HIT"])
def test_reused_generation_relation_must_be_explicitly_bound(cold, disposition):
    first = replace(plan(cold).logical_tasks[0], execution_key="key", execution_attempt_id="attempt")
    reused = replace(first, id=2, disposition=disposition, outcome="REUSED", source_task_id=1,
        generation_ids=(2,), generations_bound=False, execution_attempt_id=None,
        reused_from_execution_attempt_id="attempt")
    source_plan = plan(cold, tasks=(first, reused), sources=(plan(cold).source_spans[0],
        replace(plan(cold).source_spans[0], id=2)))
    result = data(cold, source_plan)
    assert not result["coverage_complete"] and "generation_binding_missing:2" in result["reasons"]


@pytest.mark.parametrize("changes", [{"execution_key":"foreign"}, {"reused_from_execution_attempt_id":"foreign"}])
def test_alias_supplied_identity_cannot_conflict_with_origin(cold, changes):
    first = replace(plan(cold).logical_tasks[0], execution_key="key", execution_attempt_id="attempt")
    alias = replace(first, **(dict(id=2, disposition="ALIAS", outcome="REUSED", source_task_id=1,
        execution_attempt_id=None, reused_from_execution_attempt_id="attempt") | changes))
    with pytest.raises(ValueError, match="alias.*identity mismatch"):
        data(cold, plan(cold, tasks=(first, alias)))


def test_existing_reducer_receives_planner_roster_including_missing_unit(cold, monkeypatch):
    original = cold.ledger._reduce_counter_evidence
    calls = []

    def observe(**kwargs):
        calls.append(kwargs)
        return original(**kwargs)

    monkeypatch.setattr(cold.ledger, "_reduce_counter_evidence", observe)
    first = plan(cold).logical_tasks[0]
    data(cold, plan(cold, tasks=(first, replace(first, id=2))))
    assert len(calls) == 1
    assert calls[0]["expected_ids"] == ("cold/generation/1", "cold/task/1", "cold/task/2")
    assert all(type(c) is cold.telemetry.CounterEvidence for row in calls[0]["records"].values() for c in row)


@pytest.mark.parametrize("changes", [dict(task_ids=[1]), dict(task_ids=(True,)), dict(invocation=True),
    dict(terminal=1), dict(capture_complete=0), dict(kernel_returned=True), dict(raw_owner_words=[]),
    dict(request_contract="bad"), dict(counters=[])])
def test_work_unit_fields_are_strict_and_immutable(cold, changes):
    unit = cold.ledger.build_numba_unit_ledger(plan(cold), capture(cold)).units[-1]
    with pytest.raises(ValueError):
        replace(unit, **changes)


def test_frozen_pickle_and_deep_detached_metadata_preserve_declared_capture_fields(cold):
    source_plan, snapshot = plan(cold), capture(cold)
    original = (source_plan.metadata(), snapshot.metadata())
    ledger = cold.ledger.build_numba_unit_ledger(source_plan, snapshot)
    assert type(ledger) is cold.ledger.NumbaUnitLedgerV1
    assert all(type(u) is cold.ledger.NumbaUnitWorkUnitV1 for u in ledger.units)
    assert pickle.loads(pickle.dumps(ledger)) == ledger
    with pytest.raises(FrozenInstanceError):
        ledger.plan = source_plan
    result = ledger.metadata()
    result["logical_tasks"][0]["generation_ids"].append(99)
    result["work_units"][0]["task_ids"].append(99)
    result["numba_records"][0]["owner"]["values"][11] = 99
    assert (source_plan.metadata(), snapshot.metadata()) == original
    assert ledger.metadata() != result
    assert set(ledger.metadata()["counters"]) == set(cold.telemetry.DEFINITIONS)


def test_no_numba_import_and_dynamic_kernel_denials_are_live(cold):
    with pytest.raises(AssertionError, match="runtime import forbidden"):
        importlib.import_module("numba")

    def _engine_units_v2():
        raise AssertionError("unreachable kernel body")

    with pytest.raises(AssertionError, match="kernel execution forbidden"):
        _engine_units_v2()
    sys.setprofile(cold.deny_kernel)
