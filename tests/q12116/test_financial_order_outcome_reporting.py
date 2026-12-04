"""Order-profile report integration from literal getters; tests NOT_RUN preseal.

No native execution, account emulation or public callback qualification. Detailed
money/position/resource joins belong to the focused order projector suite.
"""

import builtins
from copy import copy, deepcopy
from dataclasses import FrozenInstanceError, fields, replace
import inspect
import json
import pickle
from types import MappingProxyType
from unittest.mock import Mock

import pytest

from quantbt.backends import _financial_outcome_reporting as bridge
from quantbt.backends import financial_replay_adapter as replay
from quantbt.core import executed_outcomes, financial_outcomes, financial_replay
from quantbt.core.financial_outcome_source import (
    FinancialOutcomeSourceV1,
    build_financial_outcome_source,
)
from quantbt.core.financial_outcomes import produce_financial_outcomes
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from quantbt.metrics.report_contracts import ReportingContractV1
from quantbt.metrics.reporting import completed_outcomes, ledger as ledger_module
from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics
from quantbt.metrics.reporting.ledger import reduce_ledger
from quantbt.metrics.reporting.ledger_inputs import LedgerObservations, RecordedOutcome

from .financial_order_outcome_report_fixture import (
    CARRY_SECTIONS,
    ORDER_PROFILE,
    STATIC_PROFILE,
    make_order_case,
    pending_reservation,
)
from .financial_outcome_report_fixture import ACCOUNT_SECTIONS, make_case


SOURCE_KEY = "executed_outcome_source_v1"


def forbidden(*args, **kwargs):
    pytest.fail("source-only order reports must not execute native/account/JIT work")


@pytest.fixture(autouse=True)
def no_financial_runtime(monkeypatch):
    original_import = builtins.__import__

    def guarded_import(name, *args, **kwargs):
        assert name.split(".")[0] not in {
            "_quantbt_native",
            "quantbt_native",
            "numba",
            "optuna",
        }, "source-only test attempted native/JIT/optimizer import: " + name
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", guarded_import)
    monkeypatch.setattr(financial_replay, "native_financial_module", forbidden)
    monkeypatch.setattr(financial_replay, "run_financial_replay", forbidden)
    monkeypatch.setattr(replay, "run_financial_replay", forbidden)
    monkeypatch.setattr(ledger_module, "_compiled_streaks", forbidden)


def with_metadata(result, **changes):
    return replace(result, metadata=MappingProxyType({**result.metadata, **changes}))


def assert_group(group, status="available"):
    assert group["version"] == "quantbt.closed-outcomes-report.v1"
    assert group["population"] == "closed_position_episode"
    assert group["status"] == status
    if status == "available":
        assert group["reason"] is None
    else:
        assert group["reason"]
    assert group["closed_action"]["status"] == "unavailable"
    assert group["closed_action"]["reason"]
    assert group["closed_action"]["metrics"] == []
    assert json.loads(json.dumps(group, allow_nan=False)) == group
    if status != "available":
        assert all(row["value"] is None for row in group["metrics"])


def assert_values(group, **expected):
    metrics = {
        row["metric_id"].removeprefix("reporting.closed_trade."): row
        for row in group["metrics"]
    }
    for name, value in expected.items():
        assert metrics[name]["status"] == "valid", name
        assert metrics[name]["value"] == pytest.approx(value), name


def test_literal_order_getters_keep_batch_and_root_link_authority_separate():
    case = make_order_case()
    assert type(case.result) is replay.NativeFinancialReplayResult
    assert case.request.order_bundle.schema_version == 1
    assert case.request.operations == ()
    assert case.events == ["before", "mocked_delegate", "header"]
    assert case.native.page_calls == []
    case.delegate.assert_called_once_with(case.request)
    case.result.metadata["financial_execution_binding_v1"].request.validate_request(
        case.request
    )
    rows, header = case.native.rows, case.native.header
    assert tuple(rows) == ACCOUNT_SECTIONS + CARRY_SECTIONS
    assert header["sections"] == {key: len(value) for key, value in rows.items()}
    assert header["account_generation"] == 2
    assert header["carry_account_generation"] == 2
    assert len(rows["account.operations"]) == 6
    assert header["original_nonzero_fill_count"] == 2
    assert [row["available_at"] for row in rows["account.operations"]] == [
        10,
        10,
        10,
        20,
        20,
        20,
    ]
    assert rows["account.opening_positions"][0]["lots"] == 0
    assert rows["account.terminal_positions"][0]["realized_native_count"] == 2000
    assert rows["account.terminal_balances"][0]["available"] == 101992
    assert [row["count"] for row in rows["account.fees"]] == [3, 5]
    assert rows["account.terminal_reservations"] == []
    assert rows["account.terminal_reservation_resources"] == []
    assert rows["carry.execution_links"] == [
        dict(order_id=7001, report_id=300, operation_id=None, source_id=None),
        dict(order_id=7001, report_id=301, operation_id=101, source_id=101),
        dict(order_id=7002, report_id=302, operation_id=102, source_id=102),
    ]
    assert rows["account.operations"][2]["source_event_id"] == 901
    assert rows["account.operations"][5]["source_event_id"] == 902


@pytest.mark.parametrize("input_mode", ["orders", "strategy"])
def test_full_result_summary_reports_position_episode_not_fills_or_actions(input_mode):
    case = make_order_case(input_mode=input_mode)
    metadata = case.result.metadata
    before = dict(metadata)
    summary = case.result.summary()
    group = summary["closed_outcomes_v1"]
    assert_group(group)
    assert_values(
        group,
        closed_count=1,
        open_at_observation_end_count=0,
        win_count=1,
        allocated_fee=0.08,
        net_pnl=19.92,
    )
    assert summary["orders"]["original_fill_count"] == 2
    assert group["source"]["profile"] == ORDER_PROFILE
    assert group["currency"] == "currency:0"
    assert group["contract"]["baseline_equity"] == 1000.0 != case.native.nav
    assert group["contract"]["slippage_basis"] == "included_in_fill_price"
    assert group["source"]["account_nav_reconciled"] is False
    projection = group["provenance"]["executed_account_reconciliation"][
        "native_count_projection"
    ]
    assert projection["fill_count"] == 2
    assert len(projection["episodes"]) == 1
    assert metadata["order_input_mode"] == input_mode
    assert metadata["callback_invocations"] == (2 if input_mode == "strategy" else 0)
    assert case.result.metadata is metadata and dict(metadata) == before
    assert SOURCE_KEY not in metadata
    case.delegate.assert_called_once_with(case.request)


def test_order_direct_dispatch_and_summary_use_existing_ledger_and_shared_reducer(
    monkeypatch,
):
    from quantbt.core import financial_order_outcome_projection as order_projection

    case = make_order_case()
    source = build_financial_outcome_source(case.result)
    projector = Mock(wraps=order_projection.project_order_financial_pages)
    monkeypatch.setattr(order_projection, "project_order_financial_pages", projector)
    monkeypatch.setattr(
        financial_outcomes, "project_recorded_financial_pages", forbidden
    )
    produced = produce_financial_outcomes(case.result, source)
    projector.assert_called_once_with(source.pages, reporting_currency=0)
    assert type(produced.ledger) is LedgerObservations
    assert type(produced.contract) is ReportingContractV1
    assert len(produced.ledger.records) == 1
    record = produced.ledger.records[0]
    assert type(record) is RecordedOutcome
    assert (record.gross_pnl, record.allocated_fee, record.net_pnl) == (
        20.0,
        0.08,
        19.92,
    )
    assert produced.ledger.coverage.profile == "order-linear-native-counts-v1"
    assert produced.ledger.coverage.result_identity == source.result_identity
    assert produced.ledger.coverage.ledger == "complete"
    assert produced.ledger.coverage.dropped_rows == 0
    view = with_metadata(case.result, **{SOURCE_KEY: source})
    assert executed_outcomes.produce_completed_outcomes(view) == produced
    expected = reduce_ledger(produced.ledger, produced.contract).to_metadata()
    reducer = Mock(wraps=completed_outcomes.reduce_ledger)
    monkeypatch.setattr(completed_outcomes, "reduce_ledger", reducer)
    for group in (
        completed_outcome_metrics(view),
        bridge.financial_completed_outcome_metrics(case.result),
        case.result.summary()["closed_outcomes_v1"],
    ):
        assert_group(group)
        for key in ("metrics", "input_identity", "contract_identity"):
            assert group[key] == expected[key]
    assert reducer.call_count == 3
    assert all(
        call.args == (produced.ledger, produced.contract)
        for call in reducer.call_args_list
    )
    with pytest.raises(OutcomeUnavailable):
        executed_outcomes.produce_completed_actions(view, produced)
    case.delegate.assert_called_once_with(case.request)


def test_existing_static_profile_and_projector_remain_unchanged(monkeypatch):
    from quantbt.core import financial_order_outcome_projection as order_projection

    monkeypatch.setattr(order_projection, "project_order_financial_pages", forbidden)
    case = make_case("A02")
    source = build_financial_outcome_source(case.result)
    assert source.profile == STATIC_PROFILE
    assert source.to_metadata()["profile"] == STATIC_PROFILE
    produced = produce_financial_outcomes(case.result, source)
    assert produced.ledger.coverage.profile == "static-linear-native-counts-v1"
    assert produced.ledger.records[0].net_pnl == 19.92
    group = case.result.summary()["closed_outcomes_v1"]
    assert_group(group)
    assert_values(group, closed_count=1, net_pnl=19.92)


def test_order_source_has_two_complete_raw_passes_without_per_page_header_reads():
    case = make_order_case(page_rows=1)
    headers = case.native.header_calls
    assert case.native.page_calls == []
    source = build_financial_outcome_source(case.result)
    assert source.profile == ORDER_PROFILE
    assert case.native.header_calls == headers + 1
    first = tuple(case.native.page_calls)
    assert tuple(dict.fromkeys(call[0] for call in first)) == (
        ACCOUNT_SECTIONS + CARRY_SECTIONS
    )
    assert len(first) > len(ACCOUNT_SECTIONS + CARRY_SECTIONS)
    assert len(first) == len(set(first))
    assert all(len(call) == 4 and call[2:] == (1, 4096) for call in first)
    assert source.pages.rows("carry.execution_links") == tuple(
        case.native.rows["carry.execution_links"]
    )
    produce_financial_outcomes(case.result, source)
    assert tuple(case.native.page_calls) == first + first
    assert case.native.header_calls == headers + 2
    assert source.to_metadata()["validation_passes"] == 2
    assert SOURCE_KEY not in case.result.metadata
    case.delegate.assert_called_once_with(case.request)


@pytest.mark.parametrize(
    "transport",
    [copy, deepcopy, lambda value: pickle.loads(pickle.dumps(value))],
    ids=["copy", "deepcopy", "pickle"],
)
def test_order_profile_survives_existing_source_transport_without_new_fields(transport):
    case = make_order_case()
    source = build_financial_outcome_source(case.result)
    calls = case.native.header_calls, tuple(case.native.page_calls)
    transported = transport(source)
    transported.validate()
    assert type(transported) is FinancialOutcomeSourceV1
    assert transported == source
    assert transported.result_identity == source.result_identity
    assert transported.profile == ORDER_PROFILE
    assert {item.name: item.init for item in fields(transported)} == dict(
        binding=True,
        pages=True,
        currency_id=True,
        limits=True,
        producer=False,
        schema=False,
        result_identity=False,
    )
    assert all(
        parameter.kind is inspect.Parameter.KEYWORD_ONLY
        for parameter in inspect.signature(FinancialOutcomeSourceV1).parameters.values()
    )
    assert not hasattr(transported, "__dict__")
    with pytest.raises(FrozenInstanceError):
        transported.currency_id = 1
    metadata = transported.to_metadata()
    assert metadata["profile"] == ORDER_PROFILE
    assert json.loads(json.dumps(metadata, allow_nan=False)) == metadata
    metadata["profile"] = STATIC_PROFILE
    detached = transported.pages.rows("carry.execution")
    detached[0]["configured"] = False
    assert transported.profile == ORDER_PROFILE
    assert transported.to_metadata()["profile"] == ORDER_PROFILE
    assert (case.native.header_calls, tuple(case.native.page_calls)) == calls
    produced = produce_financial_outcomes(case.result, transported)
    assert produced.ledger.records[0].net_pnl == 19.92


@pytest.mark.parametrize(
    "changes",
    [
        dict(engine_id="unknown_order_engine_v1"),
        dict(engine_id="native_currency_financial_events_v1"),
        dict(order_schema=None),
        dict(order_schema=2),
        dict(order_schema=True),
        dict(order_schema=1.0),
        dict(order_schema="1"),
        dict(carry_schema=1),
        dict(product_schema=1),
        dict(risk_schema=1),
        dict(algorithm_schema=1),
    ],
    ids=[
        "unknown-engine",
        "static-engine-order-schema",
        "missing-order-schema",
        "future-order-schema",
        "bool-order-schema",
        "float-order-schema",
        "text-order-schema",
        "carry-root",
        "product-root",
        "risk-root",
        "algorithm",
    ],
)
def test_unadmitted_order_routes_and_schemas_are_unavailable_before_page_reads(changes):
    case = make_order_case()
    result = with_metadata(case.result, **changes)
    with pytest.raises(OutcomeUnavailable):
        build_financial_outcome_source(result)
    group = bridge.financial_completed_outcome_metrics(result)
    assert_group(group, "unavailable")
    assert group["metrics"] == []
    assert case.native.page_calls == []
    case.delegate.assert_called_once_with(case.request)


@pytest.mark.parametrize("capture", ["static-pages", "unconfigured-order-pages"])
def test_admitted_order_route_cannot_substitute_unconfigured_raw_profile(capture):
    if capture == "static-pages":
        case = make_case()
        result = with_metadata(
            case.result,
            engine_id="native_currency_order_events_v1",
            order_schema=1,
            algorithm_schema=None,
        )
    else:

        def unconfigure(rows):
            rows["carry.execution"] = [
                dict(configured=False, owner=None, generation=None)
            ]
            rows["carry.execution_links"] = []

        case = make_order_case(change_rows=unconfigure)
        result = case.result
    source = build_financial_outcome_source(
        with_metadata(
            result,
            engine_id="native_currency_financial_events_v1",
            order_schema=None,
        )
    )
    assert source.profile == STATIC_PROFILE
    with pytest.raises(OutcomeInvalid, match="profile"):
        build_financial_outcome_source(result)
    with pytest.raises(OutcomeInvalid, match="profile"):
        produce_financial_outcomes(result, source)
    view = with_metadata(result, **{SOURCE_KEY: source})
    assert_group(completed_outcome_metrics(view), "invalid")
    group = bridge.financial_completed_outcome_metrics(result)
    assert_group(group, "invalid")
    assert "profile" in group["reason"]
    assert group["metrics"] == []


@pytest.mark.parametrize("corruption", ["cash", "resource", "root-link"])
def test_retained_order_corruption_is_invalid_through_direct_and_official_reports(
    corruption,
):
    def corrupt(rows):
        if corruption == "cash":
            rows["account.cash_postings"][0]["after_count"] = 99989
        elif corruption == "resource":
            rows["account.resources"][0]["count"] = 11
        else:
            # A source event ID is NOT an original root operation ID.
            rows["carry.execution_links"][1]["source_id"] = 901

    case = make_order_case(change_rows=corrupt)
    source = build_financial_outcome_source(case.result)
    with pytest.raises(OutcomeInvalid):
        produce_financial_outcomes(case.result, source)
    view = with_metadata(case.result, **{SOURCE_KEY: source})
    assert_group(completed_outcome_metrics(view), "invalid")
    assert_group(case.result.summary()["closed_outcomes_v1"], "invalid")
    case.delegate.assert_called_once_with(case.request)


def test_same_header_owner_and_generation_cannot_hide_changed_null_report_link():
    case = make_order_case()
    source = build_financial_outcome_source(case.result)
    header = deepcopy(case.native.header)
    case.native.rows["carry.execution_links"][0]["report_id"] = 299
    with pytest.raises(OutcomeInvalid, match="retained facts differ"):
        produce_financial_outcomes(case.result, source)
    view = with_metadata(case.result, **{SOURCE_KEY: source})
    group = completed_outcome_metrics(view)
    assert_group(group, "invalid")
    assert "retained facts differ" in group["reason"]
    assert case.native.header == header
    assert source.pages.rows("carry.execution_links")[0]["report_id"] == 300
    case.delegate.assert_called_once_with(case.request)


@pytest.mark.parametrize("obligation", ["carry-in", "pending-reserved"])
def test_unadmitted_lifetime_or_reserved_obligation_is_unavailable_not_zero(obligation):
    def change(rows):
        if obligation == "pending-reserved":
            pending_reservation(rows)
        else:
            rows["account.opening_positions"][0].update(lots=1, average_entry=100.0)
            rows["account.position_postings"][0].update(
                before_lots=1,
                after_lots=3,
                before_average_entry=100.0,
            )
            rows["account.position_postings"][1].update(
                before_lots=3,
                after_lots=1,
                after_average_entry=100.0,
            )
            rows["account.terminal_positions"][0].update(lots=1, average_entry=100.0)

    case = make_order_case(
        change_rows=change,
        generation=3 if obligation == "pending-reserved" else 2,
    )
    source = build_financial_outcome_source(case.result)
    with pytest.raises(OutcomeUnavailable):
        produce_financial_outcomes(case.result, source)
    group = case.result.summary()["closed_outcomes_v1"]
    assert_group(group, "unavailable")
    assert group["metrics"] == []
    assert case.native.header["financial_status"] == "COMPLETE"
    case.delegate.assert_called_once_with(case.request)


def test_missing_order_audit_reader_is_unavailable_without_native_replay(monkeypatch):
    case = make_order_case()
    monkeypatch.setattr(case.native, "financial_audit_page_v1", None)
    group = case.result.summary()["closed_outcomes_v1"]
    assert_group(group, "unavailable")
    assert "page authority" in group["reason"]
    assert case.native.page_calls == []
    case.delegate.assert_called_once_with(case.request)
