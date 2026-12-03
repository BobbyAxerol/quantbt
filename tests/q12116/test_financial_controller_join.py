"""Closed scalar controller/source joins; no native imports or execution."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, asdict, replace
import pickle

import pytest

from quantbt.optimization.financial_controller_capture import (
    FinancialControllerCaptureV1, FinancialControllerObservationV1,
)
from quantbt.optimization.financial_controller_ledger import FinancialControllerWorkLedgerV3
from quantbt.optimization.financial_controller_work import NativeControllerWorkSnapshotV1
from quantbt.optimization.financial_metric_work import FinancialMetricWorkLedgerV2
from quantbt.optimization.financial_work_ledger import FinancialWorkLedgerV1, build_financial_work_ledger
from .test_financial_metric_join import metric
from .test_financial_work_ledger import BINDING, REVISION, bridge, native, physical, snapshots

UNIT = "native_bar_controller_completed_ohlc_range_phases_v1"
DEFAULT = object()


def controller_work(*, owner=1, generation=9, count=3, **changes):
    values = dict(schema_version=1, unit=UNIT, account_owner=owner, account_generation=generation,
        request_declares_controller=True, configured=True, controller_state_present=True,
        policy_id=7, policy_account=2, symbol=3, instrument=4,
        open_dispatch_attempts=count, range_dispatch_attempts=count, opened_bar_phases=count,
        started_range_phases=count, completed_range_phases=count, duplicate_open_dispatches=0,
        duplicate_range_dispatches=0, last_open_bar_id=91 if count else None,
        last_range_bar_id=91 if count else None, last_completed_bar_id=91 if count else None,
        failed_event=None, uncertain_event=None, capture_complete=True)
    return NativeControllerWorkSnapshotV1(**{**values, **changes})


def observation(row, work=DEFAULT, *, observed=True, error=None):
    if work is DEFAULT:
        legacy = row.native_work
        work = (controller_work(owner=legacy.account_owner, generation=legacy.account_generation)
                if legacy is not None and legacy.bar_controller_contract else None)
    return FinancialControllerObservationV1(row.invocation, row.source_span_id, row.request_contract,
        row.route, observed, work, error)


def capture(financial, records=None, *, closed=True):
    return FinancialControllerCaptureV1(financial.run_id, financial.producer_revision, financial.binding,
        tuple(observation(r) for r in financial.records) if records is None else records, closed)


def packet(*, bars=True, route="static", outcome="COMPLETE"):
    lineage, financial = snapshots(route=route, outcome=outcome)
    row = replace(financial.records[0], native_work=native(bars=bars))
    return replace(lineage, physical_accounts=(physical(row),)), replace(financial, records=(row,))


def view(lineage, financial, controller=None, *, metrics=False):
    base = build_financial_work_ledger(lineage, financial, metric=metric() if metrics else None)
    return FinancialControllerWorkLedgerV3(base, capture(financial) if controller is None else controller)


def section(ledger):
    return ledger.metadata()["native_controller_work"]


def original_capture(section):
    header={name:value for name,value in section['capture'].items() if name!='record_count'}
    records=[dict(invocation=row['bridge_invocation'],source_span_id=row['source_span_id'],
        request_contract=row['request_contract'],route=row['route'],
        getter_observed=row['getter_observed'],native_work=row['raw_work'],
        capture_error_type=row['capture_error_type']) for row in section['records']]
    return {**header,'records':tuple(records)}


@pytest.mark.parametrize("route", ["static", "feedback"])
@pytest.mark.parametrize("metrics", [False, True])
def test_additive_v3_preserves_every_base_field_and_delegates_identity(route, metrics):
    lineage, financial = packet(route=route)
    result = view(lineage, financial, metrics=metrics)
    expected, actual = result.base.metadata(), result.metadata()
    assert {k:actual[k] for k in expected if k != "schema"} == {
        k:v for k, v in expected.items() if k != "schema"}
    assert actual["schema"] == "quantbt.actual_work.financial_ledger.v3"
    assert result.lineage is lineage and result.financial is financial
    assert result.units is result.base.units and result.reasons is result.base.reasons
    assert type(result.base) is (FinancialMetricWorkLedgerV2 if metrics else FinancialWorkLedgerV1)
    assert actual["counters"]["scored_bars"]["status"] == "UNAVAILABLE"
    assert actual["counters"]["scored_bars"]["value"] is None
    assert not actual["coverage_complete"] and not actual["counters_available"]
    raw = section(result)
    assert raw["unit"] == UNIT and raw["source_binding_complete"]
    assert raw["records"][0]["support"]["value"] == 3
    assert raw["records"][0]["disposition"] == "BOUND_PHYSICAL_ACCOUNT_PREFIX"
    assert raw["records"][0]["raw_work"]["last_completed_bar_id"] == 91
    assert original_capture(raw)==result.controller.metadata()
    assert 'records' not in raw['capture'] and raw['capture']['record_count']==1
    if metrics:
        assert actual["external_metric_return_sample_support"]["value"] == 3


def test_prefixes_never_claim_new_work_whole_study_or_financial_samples():
    lineage, financial = packet()
    result = section(view(lineage, financial))
    row = result["records"][0]
    assert "INHERITED_CHECKPOINT" in row["prefix_semantics"]
    assert row["newly_executed_work"] is None and not row["checkpoint_delta_qualified"]
    assert result["aggregate_status"] == "UNAVAILABLE" and result["aggregate_value"] is None
    assert not result["full_study_qualified"] and not result["required_population_qualified"]
    assert result["scored_bars"] is result["daily_nav_samples"] is result["sharpe_input_samples"] is None


@pytest.mark.parametrize("field", ["run_id", "producer_revision", "binding"])
def test_foreign_capture_identity_rejected(field):
    lineage, financial = packet()
    changed = {"run_id":"other", "producer_revision":"f" * 64,
               "binding":replace(BINDING, qualification_sha256="f" * 64)}[field]
    with pytest.raises(ValueError):
        view(lineage, financial, replace(capture(financial), **{field:changed}))


@pytest.mark.parametrize("field,value", [
    ("source_span_id", None), ("source_span_id", 1),
    ("request_contract", "f" * 64), ("route", "feedback"),
])
def test_controller_record_must_match_original_bridge_exactly(field, value):
    lineage, financial = packet()
    row = replace(observation(financial.records[0]), **{field:value})
    with pytest.raises(ValueError, match="original bridge"):
        view(lineage, financial, capture(financial, (row,)))


@pytest.mark.parametrize("population", ["missing", "extra"])
def test_full_original_bridge_population_cannot_be_shortened_or_expanded(population):
    lineage, financial = packet()
    row = observation(financial.records[0])
    rows = () if population == "missing" else (row, replace(row, invocation=2))
    with pytest.raises(ValueError, match="population"):
        view(lineage, financial, capture(financial, rows))


@pytest.mark.parametrize("field,value", [("account_owner", 2), ("account_generation", 10)])
def test_actual_native_account_identity_not_just_bridge_labels(field, value):
    lineage, financial = packet()
    wrong = replace(controller_work(), **{field:value})
    with pytest.raises(ValueError, match="owner, generation or contract"):
        view(lineage, financial, capture(financial, (observation(financial.records[0], wrong),)))


def test_event_only_contract_cannot_borrow_a_controller_prefix():
    lineage, financial = packet(bars=False)
    with pytest.raises(ValueError, match="contract differs"):
        view(lineage, financial, capture(financial, (observation(financial.records[0], controller_work()),)))


@pytest.mark.parametrize("kind", ["unobserved", "missing", "error", "uncertain", "overflow", "state_missing"])
def test_missing_uncertain_or_failed_capture_is_unavailable_never_zero(kind):
    lineage, financial = packet()
    row = financial.records[0]
    if kind == "unobserved":
        observed = observation(row, None, observed=False)
    elif kind == "missing":
        observed = observation(row, None)
    elif kind == "error":
        observed = observation(row, error="builtins.LookupError")
    else:
        changes = {"uncertain":{"uncertain_event":12}, "overflow":{"completed_range_phases":None},
                   "state_missing":{"controller_state_present":False}}[kind]
        observed = observation(row, controller_work(**changes, capture_complete=False))
    actual = section(view(lineage, financial, capture(financial, (observed,))))
    support = actual["records"][0]["support"]
    assert support["status"] == "UNAVAILABLE" and support["value"] is None and support["reasons"]
    assert not actual["instrumented_capture_complete"]
    assert original_capture(actual)['records'][0] == asdict(observed)


@pytest.mark.parametrize("state", ["controller_open", "source_open", "identity_open", "identity_invalid"])
def test_open_or_invalid_custody_preserves_prefix_without_qualification(state):
    lineage, financial = packet()
    observed = capture(financial, closed=state != "controller_open")
    if state == "source_open":
        lineage = replace(lineage, capture_closed=False)
    elif state.startswith("identity_"):
        financial = replace(financial, identity_status="OPEN" if state == "identity_open" else "INVALID",
                            identity_error_type=None if state == "identity_open" else "builtins.ValueError")
    result = section(view(lineage, financial, observed))
    assert result["records"][0]["raw_work"]["completed_range_phases"] == 3
    assert result["records"][0]["support"]["value"] is None
    assert not result["instrumented_capture_complete"]


@pytest.mark.parametrize("observed", [False, True])
def test_event_only_observed_none_is_not_applicable_but_missing_getter_is_unavailable(observed):
    lineage, financial = packet(bars=False)
    result = view(lineage, financial, capture(financial, (
        observation(financial.records[0], None, observed=observed),)))
    support = section(result)["records"][0]["support"]
    assert support["status"] == ("NOT_APPLICABLE" if observed else "UNAVAILABLE")
    assert support["value"] is None
    assert result.metadata()["coverage_complete"]


def test_known_zero_is_measured_only_for_an_observed_declared_controller():
    lineage, financial = packet()
    result = section(view(lineage, financial, capture(financial, (
        observation(financial.records[0], controller_work(count=0)),))))
    assert result["records"][0]["support"]["status"] == "MEASURED"
    assert result["records"][0]["support"]["value"] == 0


@pytest.mark.parametrize("outcome", ["FAILED", "CANCELLED"])
def test_known_failed_prefix_is_preserved_not_mislabelled_as_completed_account(outcome):
    lineage, financial = packet(outcome=outcome)
    work = controller_work(count=2, failed_event=17)
    result = view(lineage, financial, capture(financial, (observation(financial.records[0], work),)))
    row = section(result)["records"][0]
    assert row["outcome"] == outcome and row["exception_type"] == "builtins.LookupError"
    assert row["raw_work"]["failed_event"] == 17
    assert row["support"]["status"] == "MEASURED" and row["support"]["value"] == 2
    assert not result.metadata()["coverage_complete"]


@pytest.mark.parametrize("disposition", ["ALIAS", "CACHE_HIT"])
def test_alias_and_cache_are_consumers_not_additional_controller_execution(disposition):
    lineage, financial = packet()
    origin = replace(lineage.logical_tasks[0], execution_key="same", execution_attempt_id="original")
    alias = replace(origin, id=2, disposition=disposition, outcome="REUSED", source_task_id=1,
        financial_span_id=None, window_outcome=None, bridge_invocations=(), account_entered=False,
        account_outcome=None, execution_attempt_id="reader", reused_from_execution_attempt_id="original")
    result = section(view(replace(lineage, logical_tasks=(origin, alias)), financial))
    assert result["original_bridge_records"] == len(result["records"]) == 1
    assert result["records"][0]["physical_task_id"] == 1
    assert result["records"][0]["consumers"] == [dict(task_id=2, disposition=disposition,
                                                    ownership="CONSUMER_NOT_NEW_EXECUTION")]


@pytest.mark.parametrize("field,value", [
    ("request_contract", "f" * 64), ("financial_span_id", 1), ("bridge_invocations", (99,)),
])
def test_conflicting_original_task_identity_is_rejected(field, value):
    lineage, financial = packet()
    task = replace(lineage.logical_tasks[0], **{field:value})
    with pytest.raises(ValueError):
        view(replace(lineage, logical_tasks=(task,)), financial)


@pytest.mark.parametrize("missing", ["task", "source", "physical", "native", "generation", "source_reason"])
def test_lineage_gaps_remain_visible_and_keep_raw_prefix(missing):
    lineage, financial = packet()
    observed = capture(financial)
    if missing == "task": lineage = replace(lineage, logical_tasks=())
    elif missing == "source": lineage = replace(lineage, source_spans=lineage.source_spans[:1])
    elif missing == "physical": lineage = replace(lineage, physical_accounts=())
    elif missing == "native":
        row = replace(financial.records[0], native_work=None)
        financial = replace(financial, records=(row,))
        lineage = replace(lineage, physical_accounts=(physical(row),))
    elif missing == "generation":
        lineage = replace(lineage, logical_tasks=(replace(lineage.logical_tasks[0], generation_ids=()),))
    else: lineage = replace(lineage, reasons=("retained_source_failure",))
    result = view(lineage, financial, observed)
    raw = section(result)
    assert raw["records"][0]["support"]["status"] == "UNAVAILABLE"
    assert raw["records"][0]["raw_work"]["completed_range_phases"] == 3
    assert raw["base_reasons"] == result.metadata()["reasons"]


def test_multiple_original_accounts_retain_prefixes_without_summing_them():
    lineage, financial = packet()
    second = bridge(2, 3, work=native(2, bars=True))
    task = replace(lineage.logical_tasks[0], id=2, financial_span_id=3, bridge_invocations=(2,))
    lineage = replace(lineage, logical_tasks=(*lineage.logical_tasks, task),
        source_spans=(*lineage.source_spans, replace(lineage.source_spans[1], id=3)),
        physical_accounts=(*lineage.physical_accounts, physical(second, 2)))
    financial = replace(financial, records=(*financial.records, second))
    result = section(view(lineage, financial))
    assert [r["support"]["value"] for r in result["records"]] == [3, 3]
    assert result["aggregate_value"] is None and result["original_bridge_records"] == 2
    second = replace(second, native_work=native(1, bars=True))
    financial = replace(financial, records=(financial.records[0], second))
    with pytest.raises(ValueError, match="overlapping"):
        view(lineage, financial)


def test_exact_base_and_capture_types_required():
    lineage, financial = packet()
    base, observed = build_financial_work_ledger(lineage, financial), capture(financial)
    class DerivedBase(FinancialWorkLedgerV1): pass
    class DerivedCapture(FinancialControllerCaptureV1): pass
    for wrong in (None, object(), DerivedBase(lineage, financial)):
        with pytest.raises(ValueError, match="typed original"):
            FinancialControllerWorkLedgerV3(wrong, observed)
    derived = DerivedCapture(observed.run_id, observed.producer_revision, observed.binding,
                             observed.records, observed.capture_closed)
    for wrong in (None, object(), derived):
        with pytest.raises((TypeError, ValueError)):
            FinancialControllerWorkLedgerV3(base, wrong)


def test_frozen_detached_pickle_and_default_compatibility():
    lineage, financial = packet()
    result = view(lineage, financial, metrics=True)
    before, changed = result.metadata(), result.metadata()
    changed["native_controller_work"]["capture"]["binding"].clear()
    changed["native_controller_work"]["records"][0]["raw_work"]["completed_range_phases"] = 999
    assert result.metadata() == before
    assert deepcopy(result).metadata() == pickle.loads(pickle.dumps(result)).metadata() == before
    with pytest.raises(FrozenInstanceError): result.controller = None
    with pytest.raises(FrozenInstanceError): result.controller.records[0].getter_observed = False
    default = build_financial_work_ledger(lineage, financial)
    assert type(default) is FinancialWorkLedgerV1 and "native_controller_work" not in default.metadata()
    assert default.metadata()["schema"].endswith(".v1")
    with pytest.raises((ValueError, TypeError), match=r"field _joined_json .*init=False"):
        replace(result, _joined_json="{}")


@pytest.mark.parametrize("target", ["source", "physical_request", "physical_source", "physical_task"])
def test_known_source_and_physical_scalar_conflicts_reject(target):
    lineage, financial = packet()
    if target == "source":
        source = replace(lineage.source_spans[1], request_contract="f" * 64)
        lineage = replace(lineage, source_spans=(lineage.source_spans[0], source))
    else:
        changes = {"physical_request":{"request_contract":"f" * 64},
                   "physical_source":{"source_span_id":1}, "physical_task":{"task_id":99}}[target]
        lineage = replace(lineage, physical_accounts=(replace(lineage.physical_accounts[0], **changes),))
    with pytest.raises(ValueError):
        view(lineage, financial)


@pytest.mark.parametrize("field,value", [
    ("request_contract", "f" * 64), ("execution_key", "foreign"),
    ("reused_from_execution_attempt_id", "foreign"), ("bridge_invocations", (1,)),
])
def test_alias_cannot_borrow_foreign_identity_or_claim_fresh_execution(field, value):
    lineage, financial = packet()
    origin = replace(lineage.logical_tasks[0], execution_key="same", execution_attempt_id="original")
    alias = replace(origin, id=2, disposition="ALIAS", outcome="REUSED", source_task_id=1,
        financial_span_id=None, window_outcome=None, bridge_invocations=(), account_entered=False,
        account_outcome=None, execution_attempt_id="reader", reused_from_execution_attempt_id="original")
    alias = replace(alias, **{field:value})
    with pytest.raises(ValueError):
        view(replace(lineage, logical_tasks=(origin, alias)), financial)


def test_partial_original_bridge_retains_known_raw_prefix_without_measured_support():
    lineage, financial = packet(outcome="PARTIAL")
    result = section(view(lineage, financial))
    assert result["records"][0]["outcome"] == "PARTIAL"
    assert result["records"][0]["raw_work"]["completed_range_phases"] == 3
    assert result["records"][0]["support"]["value"] is None
    assert not result["instrumented_capture_complete"]


@pytest.mark.parametrize("metrics", [False, True])
def test_optional_builder_wraps_after_metrics_without_changing_default(metrics):
    lineage, financial = packet()
    options = dict(metric=metric() if metrics else None)
    base = build_financial_work_ledger(lineage, financial, **options)
    result = build_financial_work_ledger(lineage, financial, controller=capture(financial), **options)
    assert type(result) is FinancialControllerWorkLedgerV3
    assert type(result.base) is type(base)
    assert result.base.metadata() == base.metadata()
    assert "native_controller_work" not in base.metadata()


def test_empty_capture_without_original_financial_binding_cannot_certify_zero_work():
    lineage, _ = packet()
    lineage = replace(lineage, logical_tasks=(), source_spans=(), physical_accounts=())
    base = build_financial_work_ledger(lineage, None)
    observed = FinancialControllerCaptureV1("cold", REVISION, BINDING, (), True)
    result = section(FinancialControllerWorkLedgerV3(base, observed))
    assert result["records"] == [] and result["aggregate_value"] is None
    assert not result["source_binding_complete"] and not result["instrumented_capture_complete"]
    assert "financial_binding_missing" in result["capture_reasons"]


def test_present_undeclared_preconfiguration_prefix_is_not_event_only_not_applicable():
    lineage, financial = packet(bars=False, outcome="FAILED")
    work = controller_work(count=0, request_declares_controller=False, configured=False,
        controller_state_present=False, policy_id=None, policy_account=None, symbol=None,
        instrument=None, open_dispatch_attempts=2, range_dispatch_attempts=1, failed_event=17)
    result = section(view(lineage, financial, capture(financial, (
        observation(financial.records[0], work),))))
    row = result["records"][0]
    assert row["support"]["status"] == "UNAVAILABLE" and row["support"]["value"] is None
    assert "UNDECLARED_CONTROLLER_OBSERVATION" in row["support"]["reasons"]
    assert row["raw_work"]["open_dispatch_attempts"] == 2
    assert row["raw_work"]["range_dispatch_attempts"] == 1 and row["raw_work"]["failed_event"] == 17


def test_counter_support_units_distinguish_dispatch_attempts_installed_phases_and_completion():
    lineage, financial = packet()
    counters = section(view(lineage, financial))["records"][0]["support"]["counter_support"]
    assert counters["open_dispatch_attempts"]["unit"] == "native_bar_controller_open_dispatch_attempts_v1"
    assert counters["opened_bar_phases"]["unit"] == "native_bar_controller_installed_open_bar_phases_v1"
    assert counters["completed_range_phases"]["unit"] == UNIT
    assert all(c["status"] == "MEASURED" and c["unit"] for c in counters.values())
    assert len({c["unit"] for c in counters.values()}) == len(counters)


@pytest.mark.parametrize('missing',['fills','commands','capture_error','cleanup_error'])
def test_exact_legacy_gap_classification_cannot_hide_other_missing_native_evidence(missing):
    lineage,financial=packet()
    row=financial.records[0]
    if missing=='fills':row=replace(row,native_work=replace(row.native_work,original_nonzero_fills=None))
    elif missing=='commands':row=replace(row,native_work=replace(row.native_work,
        static_external_submissions=None,submitted_commands=None,command_status='UNAVAILABLE'))
    else:row=replace(row,**{missing+'_type':'builtins.LookupError'})
    lineage=replace(lineage,physical_accounts=(physical(row),),reasons=('bridge_capture_incomplete:1',))
    financial=replace(financial,records=(row,))
    result=section(view(lineage,financial))
    assert result['legacy_counter_support_reasons']==[]
    assert 'bridge_capture_incomplete:1' in result['source_binding_reasons']
    assert not result['source_binding_complete']
    assert result['records'][0]['support']['status']=='UNAVAILABLE'
    assert result['records'][0]['raw_work']['completed_range_phases']==3


def test_unrelated_incomplete_marker_cannot_be_removed_by_prefix_matching():
    lineage,financial=packet()
    reason='work_capture_incomplete:foreign/generation'
    lineage=replace(lineage,reasons=(reason,'bridge_capture_incomplete:1'))
    result=section(view(lineage,financial))
    assert reason in result['source_binding_reasons'] and not result['source_binding_complete']
    assert 'bridge_capture_incomplete:1' in result['legacy_counter_support_reasons']
    assert reason in result['base_reasons']
