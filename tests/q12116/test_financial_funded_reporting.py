"""Status: NOT_RUN. Funded source/consumer controls over literal getter doubles.

Real binding, projection and shared reporting APIs are exercised only when a
parent executes these tests. No fixture is an executed account, installed
native witness, endpoint-constructor proof or optimizer qualification.
"""

import ast
from copy import copy, deepcopy
from dataclasses import FrozenInstanceError, fields, replace
import hashlib
import inspect
import json
from pathlib import Path
import pickle
from types import MappingProxyType, SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from quantbt.backends import _financial_outcome_reporting as bridge
from quantbt.backends import financial_replay_adapter as replay
from quantbt.core import executed_outcomes, financial_execution_binding
from quantbt.core.financial_funded_outcome_source import FinancialFundedOutcomeSourceV1
from quantbt.core.financial_funding_attribution import FinancialCarryChronologyV1
from quantbt.core.financial_outcome_source import (
    FinancialOutcomeSourceV1,
    build_financial_outcome_source,
    validate_financial_result,
)
from quantbt.core.financial_outcomes import produce_financial_outcomes
from quantbt.core.financial_replay import FinancialReplayRequest
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from quantbt.metrics.report_contracts import ReportingContractV1
from quantbt.metrics.reporting import completed_outcomes
from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics
from quantbt.metrics.reporting.ledger_inputs import LedgerObservations, RecordedOutcome

from .financial_funded_report_fixture import (
    FUNDED_ORDER,
    FUNDED_STATIC,
    LONG,
    FundedNativeDouble,
    _refresh,
    _trace,
    forbidden,
    make_funded_case,
    no_financial_runtime,
    readonly_trace,
)
from .financial_outcome_report_fixture import make_case


SOURCE_KEY = "executed_outcome_source_v1"
REPO = Path(__file__).resolve().parents[2]


def with_metadata(result, **changes):
    return replace(result, metadata=MappingProxyType({**result.metadata, **changes}))


def source_view(case, source):
    return with_metadata(case.result, **{SOURCE_KEY: source})


def metric_rows(group):
    return {
        row["metric_id"].removeprefix("reporting.closed_trade."): row
        for row in group["metrics"]
    }


def assert_values(group, **expected):
    rows = metric_rows(group)
    for name, value in expected.items():
        assert rows[name]["status"] == "valid", name
        assert rows[name]["value"] == pytest.approx(value), name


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
        assert group["metrics"] == []


def test_fake_delegate_has_real_prepare_complete_binding_but_no_native_execution():
    case = make_funded_case()
    assert type(case.native) is FundedNativeDouble
    assert type(case.result) is replay.NativeFinancialReplayResult
    assert case.events == ["before", "fake_delegate", "header"]
    case.delegate.assert_called_once_with(case.request)
    binding = case.result.metadata["financial_execution_binding_v1"]
    assert type(binding) is financial_execution_binding.FinancialExecutedBindingV1
    binding.request.validate_request(case.request)
    assert binding.request.closing_ns == 100
    assert case.native.page_calls == [] and case.native.trace_calls == 0
    assert case.result.metadata["carry_schema"] == 1
    assert (
        case.result.metadata["funding_entitlement_policy"]
        == "declared_timely_snapshot_phase_v1"
    )


@pytest.mark.parametrize(
    "name,profile", [("LONG_DEBIT", FUNDED_STATIC), ("ORDER_DEBIT", FUNDED_ORDER)]
)
def test_new_source_composes_unchanged_v1_and_forwards_native_scope(name, profile):
    case = make_funded_case(name)
    source = build_financial_outcome_source(case.result)
    assert type(source) is FinancialFundedOutcomeSourceV1
    assert type(source.base) is FinancialOutcomeSourceV1
    assert type(source.chronology) is FinancialCarryChronologyV1
    assert source.binding is source.base.binding
    assert source.pages is source.base.pages
    assert source.limits is source.base.limits
    assert source.currency_id == source.base.currency_id == 0
    assert source.currency == source.base.currency == "currency:0"
    assert source.quantum == source.base.quantum == "0.01"
    assert source.profile == profile
    assert source.producer == "native_currency_funded_position_episodes_v1"
    assert source.schema == "quantbt.native_currency.funded_outcomes.v1"
    assert source.result_identity != source.base.result_identity
    assert {field.name for field in fields(FinancialOutcomeSourceV1)} == {
        "binding",
        "pages",
        "currency_id",
        "limits",
        "producer",
        "schema",
        "result_identity",
    }
    assert {field.name for field in fields(source)} == {
        "base",
        "chronology",
        "producer",
        "schema",
        "result_identity",
    }
    assert all(
        parameter.kind is inspect.Parameter.KEYWORD_ONLY
        for parameter in inspect.signature(
            FinancialFundedOutcomeSourceV1
        ).parameters.values()
    )
    with pytest.raises(TypeError):
        FinancialFundedOutcomeSourceV1(source.base, source.chronology)
    assert (
        FinancialFundedOutcomeSourceV1(base=source.base, chronology=source.chronology)
        == source
    )
    source.validate()


@pytest.mark.parametrize("slot", ["base", "chronology"])
def test_funded_constructor_requires_exact_typed_components_without_getters(slot):
    case = make_funded_case()
    source = build_financial_outcome_source(case.result)
    before = (
        case.native.header_calls,
        len(case.native.page_calls),
        case.native.trace_calls,
    )
    with pytest.raises(OutcomeInvalid):
        replace(source, **{slot: SimpleNamespace()})
    assert (
        case.native.header_calls,
        len(case.native.page_calls),
        case.native.trace_calls,
    ) == before


@pytest.mark.parametrize(
    "name,net,wins,losses,funding_cost",
    [
        ("LONG_DEBIT", 19.75, 1, 0, 0.17),
        ("LOSS_IMPROVED", -19.91, 0, 1, -0.17),
        ("LOSS_TO_WIN", 0.92, 1, 0, -21.0),
        ("WIN_TO_LOSS", -1.08, 0, 1, 21.0),
        ("SHORT_CREDIT", 5.09, 1, 0, -0.17),
        ("PAID_ZERO", 19.92, 1, 0, 0.0),
        ("REVISED_DEBIT", 19.87, 1, 0, 0.05),
        ("REVISED_ZERO", 19.92, 1, 0, 0.0),
        ("REVISED_CREDIT", 20.13, 1, 0, -0.21),
        ("ORDER_DEBIT", 19.75, 1, 0, 0.17),
    ],
)
def test_summary_literal_net_uses_signed_paid_funding_and_never_relabels_fees(
    name,
    net,
    wins,
    losses,
    funding_cost,
):
    case = make_funded_case(name)
    group = case.result.summary()["closed_outcomes_v1"]
    assert_group(group)
    assert_values(
        group,
        closed_count=1,
        win_count=wins,
        loss_count=losses,
        net_pnl=net,
        allocated_fee=0.08,
        allocated_funding_cost=funding_cost,
        win_rate=float(wins),
    )
    assert group["contract"]["baseline_equity"] == 1000.0 != case.native.nav
    assert group["contract"]["cost_basis"] == "authoritative_net"
    assert group["source"]["profile"] == (
        FUNDED_ORDER if name == "ORDER_DEBIT" else FUNDED_STATIC
    )
    assert SOURCE_KEY not in case.result.metadata
    case.delegate.assert_called_once_with(case.request)


def test_partial_funding_is_open_realized_net_not_closed_win_or_unrealized_pnl():
    case = make_funded_case("PARTIAL")
    group = case.result.summary()["closed_outcomes_v1"]
    assert_group(group)
    assert_values(
        group,
        closed_count=0,
        open_at_observation_end_count=1,
        win_count=0,
        loss_count=0,
        net_pnl=0,
        open_realized_net_pnl=11.72,
    )
    assert metric_rows(group)["win_rate"]["status"] == "undefined"
    assert metric_rows(group)["open_unrealized_pnl"]["status"] == "unavailable"
    source = build_financial_outcome_source(case.result)
    (record,) = produce_financial_outcomes(case.result, source).ledger.records
    assert (
        record.gross_pnl,
        record.allocated_fee,
        record.allocated_funding_cost,
        record.net_pnl,
    ) == (12.0, 0.05, 0.23, 11.72)
    assert record.closed_at_ns is None and record.open_unrealized_pnl is None


def test_paid_zero_flat_scope_does_not_invent_trade_or_economic_action_completion():
    case = make_funded_case("FLAT_ZERO")
    group = case.result.summary()["closed_outcomes_v1"]
    assert_group(group)
    assert_values(group, closed_count=0, open_at_observation_end_count=0, net_pnl=0)
    assert metric_rows(group)["win_rate"]["status"] == "undefined"
    assert (
        group["provenance"]["executed_account_reconciliation"][
            "native_funding_attribution"
        ]["funding_count"]
        == 0
    )


@pytest.mark.parametrize(
    "name,records",
    [
        (
            "REVERSAL",
            (("long", 20.0, 0.04, -0.17, 20.13), ("short", 5.0, 0.02, 0.09, 4.89)),
        ),
        (
            "LATE_PAY",
            (("long", 20.0, 0.08, -0.31, 20.23), ("short", 0.0, 0.0, 0.0, 0.0)),
        ),
        (
            "LATE_ENTITLEMENT",
            (("long", 20.0, 0.04, 0.31, 19.65), ("short", 5.0, 0.02, 0.0, 4.98)),
        ),
    ],
)
def test_reversal_and_delays_preserve_original_episode_net(name, records):
    case = make_funded_case(name)
    source = build_financial_outcome_source(case.result)
    produced = produce_financial_outcomes(case.result, source)
    assert (
        tuple(
            (
                row.side,
                row.gross_pnl,
                row.allocated_fee,
                row.allocated_funding_cost,
                row.net_pnl,
            )
            for row in produced.ledger.records
        )
        == records
    )
    if name == "LATE_ENTITLEMENT":
        assert (
            case.result.metadata["funding_entitlement_policy"]
            == "historical_actual_lots_v1"
        )
    if name == "LATE_PAY":
        assert produced.ledger.records[0].closed_at_ns == 20
        assert produced.ledger.records[1].closed_at_ns is None


def test_zero_lot_opening_realized_baselines_are_not_current_report_profit():
    case = make_funded_case("ZERO_OPENING_BASELINE")
    source = build_financial_outcome_source(case.result)
    original = source.pages.rows("account.opening_positions")
    produced = produce_financial_outcomes(case.result, source)
    assert len(produced.ledger.records) == 1
    (row,) = produced.ledger.records
    assert (
        row.gross_pnl,
        row.allocated_fee,
        row.allocated_funding_cost,
        row.net_pnl,
    ) == (20.0, 0.08, 0.17, 19.75)
    assert tuple(
        (row["instrument"], row["lots"], row["realized_native_count"])
        for row in original
    ) == ((0, 0, 77), (1, 0, 13))
    assert source.pages.rows("account.opening_positions") == original
    group = completed_outcome_metrics(source_view(case, source))
    assert_group(group)
    assert_values(group, closed_count=1, net_pnl=19.75)


@pytest.mark.parametrize("field,value", [("account", 9), ("instrument", 99)])
def test_foreign_zero_opening_row_is_invalid_in_report_not_dropped(field, value):
    def change(header, rows, trace):
        rows["account.opening_positions"][1][field] = value

    case = make_funded_case("ZERO_OPENING_BASELINE", change_raw=change)
    assert_group(bridge.financial_completed_outcome_metrics(case.result), "invalid")


@pytest.mark.parametrize("name", ["LONG_DEBIT", "ORDER_DEBIT"])
def test_summary_calls_actual_common_producer_consumer_and_reducer_once(
    monkeypatch, name
):
    case = make_funded_case(name)
    original_metadata = case.result.metadata
    snapshot = dict(original_metadata)
    builder = Mock(wraps=bridge.build_financial_outcome_source)
    consumer = Mock(wraps=bridge.completed_outcome_metrics)
    producer = Mock(wraps=executed_outcomes.produce_completed_outcomes)
    reducer = Mock(wraps=completed_outcomes.reduce_ledger)
    monkeypatch.setattr(bridge, "build_financial_outcome_source", builder)
    monkeypatch.setattr(bridge, "completed_outcome_metrics", consumer)
    monkeypatch.setattr(executed_outcomes, "produce_completed_outcomes", producer)
    monkeypatch.setattr(completed_outcomes, "reduce_ledger", reducer)
    group = case.result.summary()["closed_outcomes_v1"]
    assert_group(group)
    assert_values(group, closed_count=1, net_pnl=19.75, allocated_funding_cost=0.17)
    builder.assert_called_once_with(case.result)
    consumer.assert_called_once()
    view = consumer.call_args.args[0]
    producer.assert_called_once_with(view)
    reducer.assert_called_once()
    ledger, contract = reducer.call_args.args
    assert type(ledger) is LedgerObservations and type(contract) is ReportingContractV1
    assert all(type(row) is RecordedOutcome for row in ledger.records)
    assert ledger.records[0].net_pnl == 19.75
    assert ledger.coverage.profile == (
        "funded-order-linear-native-counts-v1"
        if name == "ORDER_DEBIT"
        else "funded-static-linear-native-counts-v1"
    )
    assert ledger.coverage.result_identity == group["source_identity"]
    assert ledger.coverage.ledger == "complete" and ledger.coverage.dropped_rows == 0
    assert view is not case.result and view.native is case.native
    assert view.observation_history is case.result.observation_history
    assert type(view.metadata[SOURCE_KEY]) is FinancialFundedOutcomeSourceV1
    assert (
        case.result.metadata is original_metadata
        and dict(original_metadata) == snapshot
    )
    assert SOURCE_KEY not in original_metadata
    case.delegate.assert_called_once_with(case.request)


def test_funded_source_is_selected_by_exact_shared_registry_and_not_old_base():
    case = make_funded_case()
    source = build_financial_outcome_source(case.result)
    produced = executed_outcomes.produce_completed_outcomes(source_view(case, source))
    assert produced.source == source
    assert produced.ledger.records[0].net_pnl == 19.75
    with pytest.raises(OutcomeUnavailable):
        produce_financial_outcomes(case.result, source.base)
    with pytest.raises(OutcomeUnavailable):
        executed_outcomes.produce_completed_actions(source_view(case, source), produced)
    impostor = SimpleNamespace(**source.to_metadata())
    assert_group(completed_outcome_metrics(source_view(case, impostor)), "unavailable")


def test_report_provenance_separates_trade_projection_paid_funding_and_cash():
    case = make_funded_case()
    group = case.result.summary()["closed_outcomes_v1"]
    assert_group(group)
    audit = group["provenance"]["executed_account_reconciliation"]
    assert (
        audit["cash_reconciliation"]
        == "EXACT_NATIVE_COUNTS_WITH_PAID_FUNDING_NOT_FX_NAV"
    )
    assert audit["opening_available_count"] == 100000
    assert audit["terminal_available_count"] == 101975
    assert audit["native_count_projection"]["net_count"] == dict(
        numerator=1992, denominator=1
    )
    attribution = audit["native_funding_attribution"]
    assert attribution["funding_count"] == -17
    assert attribution["episode_amounts"] == [[LONG, -17]]
    assert (
        attribution["correction_membership"]
        == "FINAL_NATIVE_PAYMENT_VINTAGE_NOT_PER_CORRECTION_EVENT_TARGET"
    )
    assert (
        audit["funding_basis"]
        == "PAID_NATIVE_FINAL_VINTAGE_AS_OF_OBSERVATION_NOT_FUTURE_OR_ACTION_COMPLETION"
    )
    assert group["source"]["account_nav_reconciled"] is False
    assert group["source"]["chronology"]["rows"] == 2
    assert group["source"]["chronology"]["closing_ns"] == 100
    assert group["source"]["chronology"]["columns"] == 9
    assert group["source"]["validation_passes"] == 2
    assert group["source"]["chronology_buffer_reads"] == 2


def test_source_metadata_is_compact_detached_and_binds_every_retained_trace_row():
    case = make_funded_case()
    source = build_financial_outcome_source(case.result)
    metadata = source.to_metadata()

    def keys(value):
        if isinstance(value, dict):
            for key, child in value.items():
                yield key
                yield from keys(child)
        elif isinstance(value, (tuple, list)):
            for child in value:
                yield from keys(child)

    assert "flat" not in set(keys(metadata))
    assert metadata["chronology"]["identity"] == source.chronology.identity
    metadata["chronology"]["identity"] = "changed"
    assert source.to_metadata()["chronology"]["identity"] == source.chronology.identity
    observed = _trace(
        301, 50, 50, 0, requested=0, account=-1, currency=-1, disposition=1
    )
    extended = FinancialCarryChronologyV1(
        flat=(*source.chronology.flat, *observed), visited=3, closing_ns=100
    )
    changed = replace(source, chronology=extended)
    assert changed.result_identity != source.result_identity
    case.native._trace_buffer = readonly_trace(
        (source.chronology.flat[:9], source.chronology.flat[9:], observed)
    )
    case.native._visited = 3
    assert (
        produce_financial_outcomes(case.result, changed).ledger.records[0].net_pnl
        == 19.75
    )


def test_source_and_consumer_read_every_page_and_trace_on_two_bounded_passes():
    case = make_funded_case("ORDER_DEBIT", page_rows=1)
    headers = case.native.header_calls
    source = build_financial_outcome_source(case.result)
    first = tuple(case.native.page_calls)
    assert tuple(dict.fromkeys(call[0] for call in first)) == tuple(case.native.rows)
    assert len(first) == len(set(first)) > len(case.native.rows)
    assert all(call[2:] == (1, 4096) for call in first)
    assert case.native.trace_calls == case.native.visited_calls == 1
    assert case.native.header_calls >= headers + 2
    headers = case.native.header_calls
    produce_financial_outcomes(case.result, source)
    assert tuple(case.native.page_calls) == first + first
    assert case.native.trace_calls == case.native.visited_calls == 2
    assert case.native.header_calls >= headers + 2
    case.delegate.assert_called_once_with(case.request)


@pytest.mark.parametrize(
    "section,index,field,value",
    [
        ("account.operations", 0, "price", "999.25"),
        ("account.fees", 1, "count", 6),
        ("account.terminal_positions", 0, "realized_native_count", 2001),
        ("carry.entitlements", 0, "requested_lots", 778),
        ("carry.funding_payments", 0, "amount", 0),
        ("carry.funding_payments", 0, "revision", 1),
        ("carry.frontier", 0, "pending_events", 1),
    ],
)
def test_same_header_cannot_hide_page_mutation_before_shared_reduction(
    monkeypatch,
    section,
    index,
    field,
    value,
):
    case = make_funded_case()
    source = build_financial_outcome_source(case.result)
    header = deepcopy(case.native.header)
    case.native.rows[section][index][field] = value
    assert case.native.header == header
    reducer = Mock(
        side_effect=AssertionError("changed complete facts reached reduction")
    )
    monkeypatch.setattr(completed_outcomes, "reduce_ledger", reducer)
    assert_group(completed_outcome_metrics(source_view(case, source)), "invalid")
    reducer.assert_not_called()


@pytest.mark.parametrize(
    "column,value",
    [(0, 999), (1, 39), (2, 41), (3, 9), (5, 3), (6, 0), (7, 778), (8, 1)],
)
def test_same_header_cannot_hide_raw_chronology_mutation(monkeypatch, column, value):
    case = make_funded_case()
    source = build_financial_outcome_source(case.result)
    raw = list(source.chronology.flat)
    raw[9 + column] = value
    case.native._trace_buffer = readonly_trace((tuple(raw),))
    reducer = Mock(side_effect=AssertionError("changed trace reached reduction"))
    monkeypatch.setattr(completed_outcomes, "reduce_ledger", reducer)
    assert_group(completed_outcome_metrics(source_view(case, source)), "invalid")
    reducer.assert_not_called()


@pytest.mark.parametrize("phase", ["factory", "producer"])
@pytest.mark.parametrize("moment", ["page", "trace"])
@pytest.mark.parametrize(
    "field,value",
    [("account_owner", 123), ("account_generation", 99), ("requested_as_of", 101)],
)
def test_owner_header_cannot_change_during_either_fact_pass(
    phase, moment, field, value
):
    case = make_funded_case()
    source = (
        build_financial_outcome_source(case.result) if phase == "producer" else None
    )
    if moment == "page":
        case.native.change_page = lambda page: case.native.header.update({field: value})
    else:
        case.native.on_trace = lambda native: native.header.update({field: value})
    with pytest.raises(OutcomeInvalid):
        if source is None:
            build_financial_outcome_source(case.result)
        else:
            produce_financial_outcomes(case.result, source)


@pytest.mark.parametrize(
    "kind", ["list", "float", "unsigned", "two_dimensional", "mutable", "subclass"]
)
def test_raw_buffer_requires_exact_readonly_one_dimensional_int64_without_casting(kind):
    case = make_funded_case()
    raw = case.native._trace_buffer
    if kind == "list":
        bad = raw.tolist()
    elif kind == "float":
        bad = np.array(raw, dtype=np.float64)
        bad.setflags(write=False)
    elif kind == "unsigned":
        bad = np.array(raw, dtype=np.uint64)
        bad.setflags(write=False)
    elif kind == "two_dimensional":
        bad = raw.reshape(2, 9)
    elif kind == "mutable":
        bad = raw.copy()
    else:

        class Subclass(np.ndarray):
            pass

        bad = raw.view(Subclass)
    case.native._trace_buffer = bad
    assert_group(bridge.financial_completed_outcome_metrics(case.result), "invalid")


@pytest.mark.parametrize(
    "visited,status",
    [
        (None, "unavailable"),
        (True, "invalid"),
        (2.0, "invalid"),
        (-1, "invalid"),
        (200001, "unavailable"),
    ],
)
def test_exact_visited_count_and_hard_chronology_ceiling_precede_buffer_materialization(
    visited, status
):
    case = make_funded_case()
    case.native._visited = visited
    case.native.trace_error = AssertionError("invalid count must not read trace")
    assert_group(bridge.financial_completed_outcome_metrics(case.result), status)
    assert case.native.trace_calls == 0


@pytest.mark.parametrize("kind", ["missing", "short", "long"])
def test_missing_or_incomplete_buffer_is_unavailable_not_zero(kind):
    case = make_funded_case()
    raw = case.native._trace_buffer
    case.native._trace_buffer = (
        None
        if kind == "missing"
        else (raw[:9] if kind == "short" else readonly_trace((tuple(raw), (0,))))
    )
    assert_group(bridge.financial_completed_outcome_metrics(case.result), "unavailable")


def test_existing_200000_trace_row_ceiling_is_not_silently_lowered_or_raised():
    case = make_funded_case()
    case.native._visited = 200000
    with pytest.raises(OutcomeUnavailable, match="nine-column"):
        build_financial_outcome_source(
            case.result, maximum_rows=300000, maximum_bytes=64 * 1024**2
        )
    assert case.native.trace_calls == 1


def test_future_trace_mutation_cannot_be_censored_to_preserve_an_old_score(monkeypatch):
    case = make_funded_case()
    source = build_financial_outcome_source(case.result)
    future = _trace(301, 101, 101, 2, 99)
    case.native._trace_buffer = readonly_trace((source.chronology.flat, future))
    case.native._visited = 3
    reducer = Mock(side_effect=AssertionError("future trace reached reduction"))
    monkeypatch.setattr(completed_outcomes, "reduce_ledger", reducer)
    assert_group(completed_outcome_metrics(source_view(case, source)), "invalid")
    reducer.assert_not_called()


def test_signed_raw_id_bits_survive_source_capture_and_recorded_production():
    case = make_funded_case("HIGH_IDS")
    assert case.native._trace_buffer[0] == -(1 << 63)
    assert case.native._trace_buffer[9] == -1
    source = build_financial_outcome_source(case.result)
    assert tuple(row["event_id"] for row in source.chronology.rows()) == (
        1 << 63,
        (1 << 64) - 1,
    )
    assert source.chronology.flat == tuple(case.native._trace_buffer.tolist())
    assert (
        produce_financial_outcomes(case.result, source).ledger.records[0].net_pnl
        == 19.75
    )


def test_combined_page_trace_population_and_exact_json_budget_bound_both_passes():
    case = make_funded_case(page_rows=1)
    source = build_financial_outcome_source(case.result)
    page_reads = len(case.native.page_calls)
    page_rows = sum(len(rows) for _, rows in source.pages.section_rows)
    page_bytes = len(source.pages.metadata_json) + sum(
        len(row) for _, rows in source.pages.section_rows for row in rows
    )
    trace_payload = dict(
        schema="quantbt.financial.carry_chronology.v1",
        flat=source.chronology.flat,
        visited=2,
        closing_ns=100,
    )
    trace_bytes = len(
        json.dumps(
            trace_payload, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode("ascii")
    )
    total_rows, total_bytes = page_rows + 2, page_bytes + trace_bytes
    case.native.page_calls.clear()
    exact = build_financial_outcome_source(
        case.result,
        maximum_pages=2 * page_reads,
        maximum_rows=total_rows,
        maximum_bytes=total_bytes,
    )
    assert exact.limits == (2 * page_reads, total_rows, total_bytes)
    assert exact.result_identity != source.result_identity
    produce_financial_outcomes(case.result, exact)
    assert len(case.native.page_calls) == 2 * page_reads
    for limits in (
        dict(maximum_pages=2 * page_reads - 1),
        dict(maximum_rows=total_rows - 1),
        dict(maximum_bytes=total_bytes - 1),
    ):
        with pytest.raises(OutcomeUnavailable):
            build_financial_outcome_source(case.result, **limits)
    assert SOURCE_KEY not in case.result.metadata


@pytest.mark.parametrize("keyword", ["maximum_pages", "maximum_rows", "maximum_bytes"])
@pytest.mark.parametrize("value", [True, 0, -1, 1.0, "1", None])
def test_source_limit_types_rejected_before_any_audit_or_trace_getter(keyword, value):
    case = make_funded_case()
    headers = case.native.header_calls
    with pytest.raises(OutcomeInvalid):
        build_financial_outcome_source(case.result, **{keyword: value})
    assert case.native.header_calls == headers
    assert case.native.page_calls == [] and case.native.trace_calls == 0


@pytest.mark.parametrize("schema", [True, 1.0, "1", 2])
def test_funded_route_requires_exact_carry_schema_one_before_population_reads(schema):
    case = make_funded_case()
    assert_group(
        bridge.financial_completed_outcome_metrics(
            with_metadata(case.result, carry_schema=schema)
        ),
        "unavailable",
    )
    assert case.native.page_calls == [] and case.native.trace_calls == 0


def test_metadata_only_carry_injection_keeps_old_unavailable_before_page_reads():
    case = make_case()
    result = with_metadata(case.result, carry_schema=1)
    assert_group(bridge.financial_completed_outcome_metrics(result), "unavailable")
    assert case.native.page_calls == []


@pytest.mark.parametrize("population", ["entitlement_only", "payment_only"])
def test_either_positive_header_funding_count_selects_typed_route_not_old_fallback(
    population,
):
    def change(header, rows, trace):
        if population == "entitlement_only":
            rows["carry.entitlements"][0]["paid"] = False
            rows["carry.funding_payments"].clear()
            rows["account.operations"].pop()
            rows["account.cash_postings"].pop()
            rows["account.terminal_balances"][0]["available"] = 101992
            _refresh(header, rows)
            return trace[:1]
        rows["carry.entitlements"].clear()
        _refresh(header, rows)

    case = make_funded_case(change_raw=change)
    source = build_financial_outcome_source(case.result)
    assert type(source) is FinancialFundedOutcomeSourceV1
    error = OutcomeUnavailable if population == "entitlement_only" else OutcomeInvalid
    with pytest.raises(error):
        produce_financial_outcomes(case.result, source)


@pytest.mark.parametrize("status", ["INCOMPLETE", "UNPRICEABLE"])
def test_noncomplete_bound_status_remains_unavailable_before_page_or_trace_reads(
    status,
):
    def change(header, rows, trace):
        header["financial_status"] = status

    case = make_funded_case(change_raw=change)
    assert_group(bridge.financial_completed_outcome_metrics(case.result), "unavailable")
    assert case.native.page_calls == [] and case.native.trace_calls == 0


@pytest.mark.parametrize(
    "name,value",
    [
        ("product_schema", 1),
        ("risk_schema", 1),
        ("algorithm_schema", 1),
        ("engine_id", "unqualified_engine"),
    ],
)
def test_funded_flag_does_not_disable_other_engine_guards(name, value):
    case = make_funded_case(
        "ORDER_DEBIT" if name == "algorithm_schema" else "LONG_DEBIT"
    )
    result = with_metadata(case.result, **{name: value})
    binding = result.metadata["financial_execution_binding_v1"]
    with pytest.raises(OutcomeUnavailable):
        validate_financial_result(result, binding, funded=True)
    assert case.native.page_calls == [] and case.native.trace_calls == 0


def test_private_funded_option_does_not_relax_default_result_validation():
    case = make_funded_case()
    binding = case.result.metadata["financial_execution_binding_v1"]
    with pytest.raises(OutcomeUnavailable):
        validate_financial_result(case.result, binding)
    assert (
        validate_financial_result(case.result, binding, funded=True)
        is case.result.metadata
    )
    with pytest.raises(OutcomeUnavailable):
        validate_financial_result(
            with_metadata(case.result, carry_schema=None), binding, funded=True
        )
    assert case.native.page_calls == [] and case.native.trace_calls == 0


@pytest.mark.parametrize("policy", [None, "unknown_policy"])
def test_unknown_entitlement_policy_is_unavailable(policy):
    case = make_funded_case()
    result = with_metadata(case.result, funding_entitlement_policy=policy)
    assert_group(bridge.financial_completed_outcome_metrics(result), "unavailable")


def test_known_timely_policy_contradiction_for_late_entitlement_is_invalid():
    case = make_funded_case("LATE_ENTITLEMENT")
    result = with_metadata(
        case.result, funding_entitlement_policy="declared_timely_snapshot_phase_v1"
    )
    assert_group(bridge.financial_completed_outcome_metrics(result), "invalid")


@pytest.mark.parametrize("name", ["LONG_DEBIT", "ORDER_DEBIT"])
def test_known_metadata_route_disagreement_with_native_execution_profile_is_invalid(
    name,
):
    case = make_funded_case(name)
    changes = (
        dict(engine_id="native_currency_order_events_v1", order_schema=1)
        if name == "LONG_DEBIT"
        else dict(engine_id="native_currency_financial_events_v1", order_schema=None)
    )
    assert_group(
        bridge.financial_completed_outcome_metrics(
            with_metadata(case.result, **changes)
        ),
        "invalid",
    )


def test_free_adaptation_cannot_mint_the_before_binding_or_read_pages(monkeypatch):
    case = make_funded_case(bound=False)
    monkeypatch.setattr(case.native, "financial_audit_metadata_v1", forbidden)
    monkeypatch.setattr(case.native, "financial_audit_page_v1", forbidden)
    case.native.trace_error = AssertionError("free adaptation must not read trace")
    assert_group(bridge.financial_completed_outcome_metrics(case.result), "unavailable")
    assert case.native.page_calls == [] and case.native.trace_calls == 0
    with pytest.raises(OutcomeUnavailable):
        build_financial_outcome_source(case.result)


@pytest.mark.parametrize(
    "transport", [copy, deepcopy, lambda value: pickle.loads(pickle.dumps(value))]
)
def test_source_transport_is_strong_frozen_and_uses_value_binding_without_getters(
    monkeypatch, transport
):
    case = make_funded_case()
    source = build_financial_outcome_source(case.result)
    reads = (
        case.native.header_calls,
        len(case.native.page_calls),
        case.native.trace_calls,
    )
    with monkeypatch.context() as scoped:
        scoped.setattr(case.native, "financial_audit_metadata_v1", forbidden)
        scoped.setattr(case.native, "financial_audit_page_v1", forbidden)
        case.native.trace_error = AssertionError("transport must not read native trace")
        restored = transport(source)
        restored.validate()
        assert restored == source and restored.result_identity == source.result_identity
        assert restored.to_metadata() == source.to_metadata()
        with pytest.raises((FrozenInstanceError, AttributeError)):
            restored.chronology = None
    case.native.trace_error = None
    assert (
        case.native.header_calls,
        len(case.native.page_calls),
        case.native.trace_calls,
    ) == reads
    assert (
        produce_financial_outcomes(case.result, restored).ledger.records[0].net_pnl
        == 19.75
    )


@pytest.mark.parametrize(
    "field,value",
    [("result_identity", "0" * 64), ("producer", "untyped"), ("schema", "old_schema")],
)
def test_tampered_source_cannot_validate_metadata_copy_or_pickle(field, value):
    source = build_financial_outcome_source(make_funded_case().result)
    object.__setattr__(source, field, value)
    for operation in (
        source.validate,
        source.to_metadata,
        lambda: copy(source),
        lambda: deepcopy(source),
        lambda: pickle.dumps(source),
    ):
        with pytest.raises(OutcomeInvalid):
            operation()


def test_restore_does_not_reseal_forged_identity_and_horizon_is_bound():
    source = build_financial_outcome_source(make_funded_case().result)
    restore, arguments = source.__reduce__()
    with pytest.raises(OutcomeInvalid):
        restore(*arguments[:-1], "0" * 64)
    with pytest.raises(OutcomeInvalid):
        replace(source, chronology=replace(source.chronology, closing_ns=101))


@pytest.mark.parametrize(
    "stage", ["header", "page", "visited", "trace", "producer", "reducer"]
)
def test_unknown_errors_keep_same_exception_and_original_partial_native_owner(
    monkeypatch, stage
):
    case = make_funded_case()
    failure = RuntimeError("independent funded getter failure: " + stage)
    if stage == "header":
        monkeypatch.setattr(
            case.native, "financial_audit_metadata_v1", Mock(side_effect=failure)
        )
    elif stage == "page":
        case.native.page_error = failure
    elif stage == "visited":
        case.native.visited_error = failure
    elif stage == "trace":
        case.native.trace_error = failure
    elif stage == "producer":
        monkeypatch.setattr(
            executed_outcomes, "produce_completed_outcomes", Mock(side_effect=failure)
        )
    else:
        monkeypatch.setattr(
            completed_outcomes, "reduce_ledger", Mock(side_effect=failure)
        )
    with pytest.raises(RuntimeError) as caught:
        bridge.financial_completed_outcome_metrics(case.result)
    assert caught.value is failure
    assert caught.value.quantbt_financial_partial is case.native
    assert case.result.native is case.native and SOURCE_KEY not in case.result.metadata
    case.delegate.assert_called_once_with(case.request)


def test_old_unfunded_source_schema_fields_identity_and_report_stay_unchanged():
    case = make_case()
    source = build_financial_outcome_source(case.result)
    assert type(source) is FinancialOutcomeSourceV1
    assert source.schema == "quantbt.native_currency.executed_outcomes.v1"
    assert source.producer == "native_currency_position_episodes_v1"
    assert source.profile == "static_linear_position_episode_v1"
    old_payload = dict(
        schema="quantbt.native_currency.executed_outcomes.v1",
        producer="native_currency_position_episodes_v1",
        execution_binding=source.binding.result_identity,
        audit_identity=source.pages.identity,
        currency_id=0,
        validation_passes=2,
        limits=dict(
            maximum_total_page_reads=4096,
            maximum_population_rows=200000,
            maximum_snapshot_json_bytes=32 * 1024**2,
        ),
    )
    expected_identity = hashlib.sha256(
        json.dumps(
            old_payload,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("ascii")
    ).hexdigest()
    assert source.result_identity == expected_identity
    original = source.to_metadata()
    restored = pickle.loads(pickle.dumps(source))
    assert restored.result_identity == source.result_identity
    assert restored.to_metadata() == original
    produced = produce_financial_outcomes(case.result, restored)
    assert produced.ledger.records[0].net_pnl == 19.92
    assert produced.ledger.records[0].allocated_funding_cost == 0
    assert produced.ledger.coverage.profile == "static-linear-native-counts-v1"
    audit = dict(produced.reconciliation)
    assert (
        audit["cash_reconciliation"]
        == "EXACT_NATIVE_COUNTS_AVAILABLE_BUCKET_ONLY_NOT_FX_NAV"
    )
    assert "native_funding_attribution" not in audit and "funding_basis" not in audit
    group = completed_outcome_metrics(source_view(case, source))
    assert_group(group)
    assert_values(group, closed_count=1, net_pnl=19.92, allocated_fee=0.08)
    assert group["source"] == json.loads(json.dumps(original, allow_nan=False))


@pytest.mark.parametrize("retention", ["score", "audit"])
def test_legacy_v1_adapter_and_summary_do_not_hash_snapshot_or_read_new_facts(
    monkeypatch, retention
):
    case = make_funded_case()
    legacy = FinancialReplayRequest(
        **{
            field.name: getattr(case.request, field.name)
            for field in fields(FinancialReplayRequest)
            if field.init
        }
    )
    legacy = replace(legacy, retention=retention, carry_bundle=None)
    monkeypatch.setattr(financial_execution_binding, "_request_identity", forbidden)
    monkeypatch.setattr(case.native, "financial_audit_metadata_v1", forbidden)
    monkeypatch.setattr(case.native, "financial_audit_page_v1", forbidden)
    monkeypatch.setattr(bridge, "build_financial_outcome_source", forbidden)
    case.native.trace_error = AssertionError("legacy V1 must not read trace")
    before = financial_execution_binding.prepare_financial_binding(legacy)
    assert before is None
    result = replay.adapt_native_financial_result(
        legacy, case.native, execution_binding=before
    )
    assert result.observation_history is None
    assert "financial_execution_binding_status" not in result.metadata
    assert "closed_outcomes_v1" not in result.summary()
    assert case.native.page_calls == [] and case.native.trace_calls == 0


@pytest.mark.parametrize(
    "name,mode", [("LONG_DEBIT", "fill_replay"), ("ORDER_DEBIT", "event_driven")]
)
def test_endpoint_full_report_method_only_delegates_to_real_result_summary(
    monkeypatch, name, mode
):
    """AST-isolated facade method proof, NOT endpoint construction/execution."""
    tree = ast.parse((REPO / "src/quantbt/endpoint.py").read_text())
    (method,) = [
        node
        for owner in tree.body
        if isinstance(owner, ast.ClassDef)
        for node in owner.body
        if isinstance(node, ast.FunctionDef) and node.name == "full_report"
    ]
    method = deepcopy(method)
    method.decorator_list = []
    module = ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[]))
    namespace = {"Dict": dict, "__name__": "quantbt.endpoint", "__package__": "quantbt"}
    exec(compile(module, "<endpoint-full-report-method-only>", "exec"), namespace)
    case = make_funded_case(name)
    facade = SimpleNamespace(
        result=case.result,
        config=SimpleNamespace(
            metadata={"financial_contract": "native_currency_v1"}, mode=mode
        ),
        _require_result=Mock(return_value=case.result),
    )
    producer = Mock(wraps=executed_outcomes.produce_completed_outcomes)
    reducer = Mock(wraps=completed_outcomes.reduce_ledger)
    monkeypatch.setattr(executed_outcomes, "produce_completed_outcomes", producer)
    monkeypatch.setattr(completed_outcomes, "reduce_ledger", reducer)
    report = namespace["full_report"](facade)
    assert_group(report["closed_outcomes_v1"])
    assert_values(report["closed_outcomes_v1"], closed_count=1, net_pnl=19.75)
    facade._require_result.assert_called_once_with()
    producer.assert_called_once()
    reducer.assert_called_once()
    with pytest.raises(ValueError):
        namespace["full_report"](facade, scope="full")
    with pytest.raises(ValueError):
        namespace["full_report"](facade, reporting=object())
