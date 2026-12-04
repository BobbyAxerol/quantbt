"""Cold schema/ledger projection; no compiler, kernel, native or financial run."""
import ast
import builtins
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import importlib
from pathlib import Path
import pickle
import sys
from types import ModuleType, SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2] / "src/quantbt"
PACKAGE = "_q12116_numba_portfolio_ledger_cold"
REVISION, REQUEST = "a" * 64, "b" * 64
UNIT = "numba_portfolio_opening_exclusive_calendar_steps_v1"


@pytest.fixture
def cold(monkeypatch):
    for suffix, path in (("", ROOT), (".core", ROOT / "core"), (".optimization", ROOT / "optimization")):
        module = ModuleType(PACKAGE + suffix)
        module.__path__ = [str(path)]
        module.__package__ = module.__name__
        monkeypatch.setitem(sys.modules, module.__name__, module)
    original = builtins.__import__
    def guarded(name, *args, **kwargs):
        assert not {"quantbt", "numba", "quantbt_native", "_quantbt_native", "engine"}.intersection(name.split(".")), name
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", guarded)
    # Only the frozen raw-word schema/validators are needed. Keep their original
    # bodies; strip JIT import/decorators, and never call the loop hooks.
    path = ROOT / "core/numba_portfolio_work.py"
    tree = ast.parse(path.read_bytes())
    tree.body = [node for node in tree.body if not (isinstance(node, ast.ImportFrom) and node.module == "numba")]
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            node.decorator_list = []
    work = ModuleType(PACKAGE + ".core.numba_portfolio_work")
    work.__file__, work.__package__ = str(path), PACKAGE + ".core"
    monkeypatch.setitem(sys.modules, work.__name__, work)
    exec(compile(tree, str(path), "exec"), vars(work))
    loaded = {name:importlib.import_module(PACKAGE + ".optimization." + module) for name, module in (
        ("capture", "numba_portfolio_capture"), ("source", "work_capture"), ("lineage", "work_lineage"),
        ("plan", "source_work_plan"), ("telemetry", "work_telemetry"), ("ledger", "numba_portfolio_ledger"))}
    try:
        yield SimpleNamespace(work=work, **loaded)
    finally:
        for name in tuple(sys.modules):
            if name == PACKAGE or name.startswith(PACKAGE + "."):
                sys.modules.pop(name, None)


def owner(cold, *, steps=3, commands=4, fills=2, returned=True, unfinished=False, liquidation=0, tails=0):
    w = cold.work
    raw = w.new_numba_portfolio_work()
    for slot in (w.ENTERED, w.STARTED, w.OPENING):
        raw[slot] = 1
    raw[w.STEPS_ENTERED], raw[w.STEPS_COMPLETED] = steps + int(unfinished), steps
    raw[w.SUBMITTED_LEGS], raw[w.EXECUTED_LEGS] = commands, fills
    raw[w.REBALANCES] = steps - liquidation - tails if steps else 0
    raw[w.LIQUIDATIONS], raw[w.TAIL_STEPS] = liquidation, tails
    raw[w.LAST_ENTERED] = steps + int(unfinished) + 1 if steps or unfinished else 0
    raw[w.LAST_COMPLETED] = steps + 1 if steps else 0
    raw[w.RETURNED] = int(returned)
    return w.freeze_numba_portfolio_work(raw)


def record(cold, invocation=1, *, task=1, observed=None, **changes):
    observed = owner(cold) if observed is None else observed
    values = dict(invocation=invocation, task_ids=() if task is None else (task,), parent_span_id=None,
        request_sha256=REQUEST, dispatches=1, dispatch_outcome="COMPLETE", closed=True,
        owner=observed, raw_owner_words=observed.values)
    return cold.capture.NumbaPortfolioRecord(**(values | changes))


def plan(cold, *, role="candidate_is", tasks=None, sources=None, **changes):
    if tasks is None:
        tasks = (cold.lineage.LogicalTask(1, role, (), (1,), outcome="COMPLETE", generations_bound=True),)
    if sources is None:
        sources = (cold.source.CapturedSpan(1, None, "strategy_evaluation", "cold.generate", (), outcome="COMPLETE"),)
    return cold.plan.WorkPlanSnapshotV1("cold", REVISION, tasks, sources, True, **changes)


def capture(cold, rows=None, **changes):
    values = dict(run_id="cold", producer_revision=REVISION, capture_closed=True,
                  records=(record(cold),) if rows is None else rows)
    return cold.capture.NumbaPortfolioCaptureSnapshot(**(values | changes))


def data(cold, source=None, snapshot=None, *, unit=UNIT):
    return cold.ledger.build_numba_portfolio_ledger(plan(cold) if source is None else source,
        capture(cold) if snapshot is None else snapshot, scoring_unit=unit).metadata()


def account(value):
    return next(u for u in value["work_units"] if u["kind"] != "strategy_dispatch")


@pytest.mark.parametrize("role", ["candidate_is", "counterfactual_forward", "history_label", "observer_forward", "deployment", "selected_replay"])
def test_disjoint_original_authorities_and_per_role_source(cold, role):
    value = data(cold, plan(cold, role=role))
    assert value["coverage_complete"] and value["counters_available"]
    assert value["scoring_unit"] == UNIT and value["schema"].endswith("v2")
    assert {n:c["value"] for n, c in value["counters"].items()} == dict(
        strategy_evaluations=1, callbacks=None, fills=2, commands=4, native_boundary_calls=None, scored_bars=3)
    for name in ("callbacks", "native_boundary_calls"):
        assert value["counters"][name]["status"] == "NOT_APPLICABLE"
    assert account(value)["role"] == role and account(value)["kernel_returned"] is True
    assert not value["full_study_qualified"] and not value["six_counter_complete"]
    assert not value["execution_calendar"]["opening_included"]
    assert not value["execution_calendar"]["external_metric_reducer_observed"]
    assert value["logical_tasks"][0]["account_entered"] is False


def test_default_keeps_scoring_unknown_and_original_raw_owner_unchanged(cold):
    observed = capture(cold)
    raw = observed.metadata()
    value = data(cold, snapshot=observed, unit=None)
    assert value["schema"].endswith("v1") and value["scoring_unit"] is None
    assert value["counters"]["scored_bars"]["status"] == "UNAVAILABLE"
    assert not value["coverage_complete"]
    assert observed.metadata() == raw and raw["scored_bars"] is None


@pytest.mark.parametrize("steps", [0, 1, 4])
def test_flat_or_opening_zero_is_observed_not_inferred(cold, steps):
    value = data(cold, snapshot=capture(cold, (record(cold, observed=owner(cold, steps=steps, commands=0, fills=0)),)))
    assert value["counters"]["scored_bars"]["value"] == steps
    assert value["counters"]["fills"]["value"] == value["counters"]["commands"]["value"] == 0
    assert value["counters"]["fills"]["status"] == "MEASURED"


def test_liquidation_and_tail_are_steps_not_additional_fills(cold):
    raw = owner(cold, steps=4, commands=1, fills=1, liquidation=1, tails=2)
    value = data(cold, snapshot=capture(cold, (record(cold, observed=raw),)))
    assert value["counters"]["scored_bars"]["value"] == 4
    assert value["counters"]["fills"]["value"] == 1


@pytest.mark.parametrize("outcome", ["FAILED", "CANCELLED"])
def test_terminal_failed_owner_retains_actual_completed_prefix(cold, outcome):
    source = plan(cold)
    source = replace(source, logical_tasks=(replace(source.logical_tasks[0], outcome=outcome),))
    raw = owner(cold, returned=False, unfinished=True)
    value = data(cold, source, capture(cold, (record(cold, observed=raw, dispatch_outcome=outcome,
                                                  dispatch_exception_type="builtins.RuntimeError"),)))
    assert value["coverage_complete"] and account(value)["outcome"] == outcome
    assert value["counters"]["scored_bars"]["value"] == 3
    assert account(value)["raw_owner_words"][cold.work.STEPS_ENTERED] == 4


def test_adapter_failure_is_not_a_failed_kernel_or_missing_work(cold):
    source = plan(cold)
    source = replace(source, logical_tasks=(replace(source.logical_tasks[0], outcome="FAILED"),))
    value = data(cold, source, capture(cold, (record(cold, adapter_exception_type="builtins.LookupError"),)))
    assert value["coverage_complete"] and account(value)["dispatch_outcome"] == "COMPLETE"
    assert value["logical_tasks"][0]["outcome"] == "FAILED"
    assert value["counters"]["commands"]["value"] == 4


def test_explicit_predispatch_failure_measures_no_account_work(cold):
    source = plan(cold)
    source = replace(source, logical_tasks=(replace(source.logical_tasks[0], outcome="FAILED"),))
    row = cold.capture.NumbaPortfolioRecord(1, (1,), None, closed=True,
        preparation_exception_type="builtins.ValueError")
    value = data(cold, source, capture(cold, (row,)))
    assert account(value)["kind"] == "portfolio_preflight" and value["coverage_complete"]
    assert all(value["counters"][n]["value"] == 0 for n in ("commands", "fills", "scored_bars"))


def test_portfolio_predispatch_cannot_borrow_units_fresh_word_convention(cold):
    with pytest.raises(ValueError, match="raw owner follows dispatch"):
        cold.capture.NumbaPortfolioRecord(1, (1,), None, closed=True,
            preparation_exception_type="builtins.ValueError", raw_owner_words=(1,) + (0,) * 15)


@pytest.mark.parametrize("slot", ["snapshot", "source"])
def test_open_capture_never_advertises_complete_totals(cold, slot):
    source, observed = plan(cold), capture(cold)
    if slot == "snapshot":
        observed = replace(observed, capture_closed=False)
    else:
        source = replace(source, capture_closed=False)
    value = data(cold, source, observed)
    assert not value["coverage_complete"]
    assert all(c["status"] == "UNAVAILABLE" and c["value"] is None for c in value["counters"].values())


def test_missing_capture_does_not_become_measured_zero(cold):
    value = cold.ledger.build_numba_portfolio_ledger(plan(cold), None, scoring_unit=UNIT).metadata()
    assert "portfolio_capture_missing" in value["population_reasons"]
    assert not value["coverage_complete"] and value["counters"]["fills"]["value"] is None


def test_unknown_original_owner_keeps_raw_prefix_and_null_values(cold):
    row = record(cold, owner=None, owner_error_type="builtins.ValueError")
    value = data(cold, snapshot=capture(cold, (row,)))
    assert not account(value)["capture_complete"] and account(value)["raw_owner_words"] is not None
    assert all(value["counters"][n]["value"] is None for n in ("commands", "fills", "scored_bars"))
    assert value["counters"]["strategy_evaluations"]["value"] == 1
    assert all(value["counters"][n]["status"] == "NOT_APPLICABLE" for n in ("callbacks", "native_boundary_calls"))


def test_partial_generation_does_not_erase_independent_account_progress(cold):
    source = plan(cold)
    source = replace(source, source_spans=(replace(source.source_spans[0], outcome="PARTIAL"),))
    value = data(cold, source)
    assert not value["coverage_complete"] and value["counters"]["strategy_evaluations"]["value"] is None
    assert value["counters"]["fills"]["value"] == 2 and value["counters"]["scored_bars"]["value"] == 3
    assert all(value["counters"][n]["status"] == "NOT_APPLICABLE" for n in ("callbacks", "native_boundary_calls"))


@pytest.mark.parametrize("slot", ["commands", "fills"])
def test_overflow_and_integrity_are_unavailable_not_saturated_values(cold, slot):
    w = cold.work
    raw = list(owner(cold).values)
    target = w.SUBMITTED_LEGS if slot == "commands" else w.EXECUTED_LEGS
    raw[w.SUBMITTED_LEGS] = raw[target] = w.UINT64_MAX
    raw[w.OVERFLOW] = 1 << target
    observed = w.NumbaPortfolioOwnerSnapshot(tuple(raw))
    value = data(cold, snapshot=capture(cold, (record(cold, observed=observed),)))
    assert value["counters"][slot]["value"] is None and not value["coverage_complete"]
    assert account(value)["raw_owner_words"][target] == w.UINT64_MAX


def test_nonfinite_submitted_leg_count_keeps_independent_fill_count(cold):
    raw = list(owner(cold).values)
    raw[cold.work.INTEGRITY] = 1 << cold.work.SUBMITTED_LEGS
    observed = cold.work.NumbaPortfolioOwnerSnapshot(tuple(raw))
    value = data(cold, snapshot=capture(cold, (record(cold, observed=observed),)))
    assert value["counters"]["commands"]["value"] is None
    assert value["counters"]["fills"]["value"] == 2


def test_aggregate_overflow_keeps_raw_counts_without_wrapping(cold):
    raw = list(owner(cold).values)
    raw[cold.work.SUBMITTED_LEGS] = cold.work.UINT64_MAX
    observed = cold.work.NumbaPortfolioOwnerSnapshot(tuple(raw))
    first = plan(cold).logical_tasks[0]
    source = plan(cold, tasks=(first, replace(first, id=2)))
    rows = (record(cold, observed=observed), record(cold, invocation=2, task=2, observed=observed))
    value = data(cold, source, capture(cold, rows))
    assert value["counters"]["commands"]["value"] is None and not value["coverage_complete"]
    assert value["counters"]["commands"]["qualification_reasons"] == ["counter_overflow:commands"]
    assert value["counters"]["fills"]["value"] == 4


def test_empty_capture_preserves_expected_missing_task(cold):
    value = data(cold, snapshot=capture(cold, ()))
    assert value["expected_physical_tasks"] == 1 and value["portfolio_records_received"] == 0
    assert account(value)["kind"] == "portfolio_unresolved"
    assert value["counters"]["scored_bars"]["value"] is None


@pytest.mark.parametrize("role", [None, "candidate_is"])
def test_unbound_generation_blocks_all_population_totals(cold, role):
    task = replace(plan(cold).logical_tasks[0], role=role, generation_ids=(), generations_bound=False)
    value = data(cold, plan(cold, tasks=(task,)))
    assert not value["coverage_complete"] and value["counters"]["commands"]["value"] is None
    assert any(r.startswith("generation_binding_missing") for r in value["reasons"])


@pytest.mark.parametrize("outcome", ["NOT_STARTED", "PARTIAL"])
def test_missing_expected_physical_owner_is_not_dropped(cold, outcome):
    first = plan(cold).logical_tasks[0]
    source = plan(cold, tasks=(first, replace(first, id=2, outcome=outcome)))
    value = data(cold, source)
    assert value["expected_physical_tasks"] == 2 and value["portfolio_records_received"] == 1
    assert value["counters"]["scored_bars"]["value"] is None
    assert len(value["work_units"]) == 3


@pytest.mark.parametrize("disposition", ["CACHE_HIT", "ALIAS"])
def test_known_reuse_does_not_duplicate_execution_or_generation(cold, disposition):
    first = replace(plan(cold).logical_tasks[0], execution_key="key", execution_attempt_id="attempt")
    reused = replace(first, id=2, disposition=disposition, outcome="REUSED", source_task_id=1,
                     execution_attempt_id=None, reused_from_execution_attempt_id="attempt")
    value = data(cold, plan(cold, tasks=(first, reused)))
    assert value["coverage_complete"] and value["expected_physical_tasks"] == 1
    assert value["counters"]["strategy_evaluations"]["value"] == 1
    assert value["counters"]["scored_bars"]["value"] == 3


@pytest.mark.parametrize("disposition", ["ALIAS", "CACHE_HIT"])
def test_reuse_cannot_claim_unbound_nonempty_generation(cold, disposition):
    first = replace(plan(cold).logical_tasks[0], execution_key="key", execution_attempt_id="attempt")
    reused = replace(first, id=2, disposition=disposition, outcome="REUSED", source_task_id=1,
        generation_ids=(2,), generations_bound=False, execution_attempt_id=None,
        reused_from_execution_attempt_id="attempt")
    second_generation = replace(plan(cold).source_spans[0], id=2)
    source = plan(cold, tasks=(first, reused), sources=(*plan(cold).source_spans, second_generation))
    value = data(cold, source)
    assert not value["coverage_complete"] and "generation_binding_missing:2" in value["reasons"]
    assert value["counters"]["scored_bars"]["value"] is None


@pytest.mark.parametrize("change", [{"execution_key":"foreign"}, {"reused_from_execution_attempt_id":"foreign"}])
def test_alias_supplied_execution_identity_must_match_origin(cold, change):
    first = replace(plan(cold).logical_tasks[0], execution_key="key", execution_attempt_id="attempt")
    alias = replace(first, **(dict(id=2, disposition="ALIAS", outcome="REUSED", source_task_id=1,
                    execution_attempt_id=None, reused_from_execution_attempt_id="attempt") | change))
    with pytest.raises(ValueError, match="alias.*identity mismatch"):
        data(cold, plan(cold, tasks=(first, alias)))


def test_qualified_unit_cannot_silently_follow_a_changed_producer_unit(cold, monkeypatch):
    monkeypatch.setattr(cold.ledger, "STEP_UNIT", "a_different_calendar_unit")
    with pytest.raises(ValueError, match="qualified unit must match"):
        data(cold)


@pytest.mark.parametrize("change", [{"task_ids": (9,)}, {"parent_span_id": 9}, {"invocation": 2}])
def test_foreign_record_identity_rejects(cold, change):
    row = record(cold, **change)
    with pytest.raises(ValueError):
        data(cold, snapshot=capture(cold, (row,)))


def test_two_records_cannot_claim_one_physical_task(cold):
    with pytest.raises(ValueError, match="duplicate/conflicting owner"):
        data(cold, snapshot=capture(cold, (record(cold), record(cold, invocation=2))))


def test_foreign_request_contract_rejects(cold):
    source = plan(cold)
    source = replace(source, logical_tasks=(replace(source.logical_tasks[0], request_contract="c" * 64),))
    with pytest.raises(ValueError, match="request identity mismatch"):
        data(cold, source)


@pytest.mark.parametrize("field,value", [("run_id", "other"), ("producer_revision", "c" * 64)])
def test_foreign_snapshot_source_rejects(cold, field, value):
    with pytest.raises(ValueError, match="source/capture identity mismatch"):
        data(cold, snapshot=replace(capture(cold), **{field:value}))


def test_snapshot_and_metadata_are_immutable_detached_and_pickleable(cold):
    ledger = cold.ledger.build_numba_portfolio_ledger(plan(cold), capture(cold), scoring_unit=UNIT)
    assert deepcopy(ledger) == pickle.loads(pickle.dumps(ledger)) == ledger
    with pytest.raises(FrozenInstanceError):
        ledger.scoring_unit = None
    before = ledger.metadata()
    changed = ledger.metadata()
    changed["counters"]["scored_bars"]["value"] = -1
    changed["portfolio_records"][0]["owner"]["values"].clear()
    assert ledger.metadata() == before


@pytest.mark.parametrize("value", [True, False, 0, 1, "", "bar_returns", UNIT + " ", [], {}])
def test_unit_is_strict_and_keyword_only(cold, value):
    with pytest.raises(ValueError, match="exact supported portfolio scoring unit"):
        data(cold, unit=value)
    with pytest.raises(TypeError):
        cold.ledger.NumbaPortfolioLedgerV1(plan(cold), capture(cold), UNIT)


def test_disabled_reader_is_lazy_with_strict_pure_unit_validation(cold, monkeypatch):
    original = builtins.__import__
    def guarded(name, *args, **kwargs):
        assert not name.endswith("numba_portfolio_ledger"), "disabled accessor imported a JIT-dependent ledger"
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", guarded)
    with cold.source.capture_actual_work(run_id="off", producer_revision=REVISION) as captured:
        assert captured.numba_portfolio_ledger_snapshot() is None
        assert captured.numba_portfolio_ledger_snapshot(scoring_unit=UNIT) is None
        with pytest.raises(ValueError, match="exact supported portfolio scoring unit"):
            captured.numba_portfolio_ledger_snapshot(scoring_unit=True)


def test_enabled_reader_only_joins_existing_snapshots(cold, monkeypatch):
    source, observed = plan(cold), capture(cold)
    with cold.source.capture_actual_work(run_id="off", producer_revision=REVISION) as captured:
        captured._lineage = captured._numba_portfolio = object()
        monkeypatch.setattr(captured, "source_plan_snapshot", lambda:source)
        monkeypatch.setattr(captured, "numba_portfolio_snapshot", lambda:observed)
        assert captured.numba_portfolio_ledger_snapshot(scoring_unit=UNIT).metadata()["coverage_complete"]
        captured._lineage = captured._numba_portfolio = None
