"""Source-only synthetic reporting controls; NOT_RUN until the parent seal.

These doubles exercise before/after binding and real shared reporting code,
not native execution, installed-runtime qualification or financial accounts.
"""

import builtins
from collections.abc import Mapping
from copy import copy, deepcopy
from dataclasses import FrozenInstanceError, fields, replace
from fractions import Fraction
from functools import partial
import inspect
import json
import pickle
from types import MappingProxyType, SimpleNamespace
from unittest.mock import Mock

import pytest

from quantbt.backends import _financial_outcome_reporting as bridge
from quantbt.backends import financial_replay_adapter as replay
from quantbt.core import (
    executed_outcomes,
    financial_execution_binding,
    financial_replay,
)
from quantbt.core.financial_audit import FinancialAuditedReplayRequestV2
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

from .financial_outcome_report_fixture import (
    ACCOUNT_SECTIONS,
    FACTS,
    SyntheticNativeDouble,
    make_case,
)


SOURCE_KEY = "executed_outcome_source_v1"
GROUP_FIELDS = {
    "version",
    "status",
    "population",
    "reason",
    "currency",
    "result_identity",
    "source_identity",
    "source",
    "contract_identity",
    "contract",
    "input_identity",
    "metrics",
    "provenance",
    "closed_action",
}


def forbidden(*args, **kwargs):
    pytest.fail("synthetic source controls must not execute financial/native/JIT work")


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


def metrics(group):
    return {
        row["metric_id"].removeprefix("reporting.closed_trade."): row
        for row in group["metrics"]
    }


def assert_group(group, status="available"):
    assert set(group) == GROUP_FIELDS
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
    actual = metrics(group)
    for name, value in expected.items():
        assert actual[name]["status"] == "valid", name
        assert actual[name]["value"] == pytest.approx(value), name


def with_metadata(result, **changes):
    return replace(result, metadata=MappingProxyType({**result.metadata, **changes}))


def produce(case):
    source = build_financial_outcome_source(case.result)
    return source, produce_financial_outcomes(case.result, source)


@pytest.mark.parametrize(
    "name,gross,fee,net,terminal,lots",
    [
        ("A02", 2000, 8, 1992, 101992, 0),
        ("A03", 1200, 5, 1195, 101195, 2),
        ("A04", 2500, 6, 2494, 102494, 0),
    ],
)
def test_fixture_has_strict_before_witness_and_independent_literal_native_counts(
    name,
    gross,
    fee,
    net,
    terminal,
    lots,
):
    case = make_case(name)
    assert type(case.request) is FinancialAuditedReplayRequestV2
    assert case.events == ["before", "mocked_delegate", "header"]
    case.delegate.assert_called_once_with(case.request)
    assert type(case.native) is SyntheticNativeDouble
    assert case.native.header_calls == 1 and case.native.page_calls == []
    binding = case.result.metadata["financial_execution_binding_v1"]
    binding.request.validate_request(case.request)
    assert case.result.metadata["financial_execution_binding_status"] == (
        "BOUND_ACTUAL_EXECUTION_NOT_OUTCOME_POPULATION"
    )
    assert case.native.header["financial_status"] == "COMPLETE"
    assert tuple(case.native.rows) == ACCOUNT_SECTIONS
    assert len(ACCOUNT_SECTIONS) == 20
    assert case.native.header["sections"] == {
        section: len(rows) for section, rows in case.native.rows.items()
    }
    assert case.native.rows["account.plan_currencies"] == [
        dict(
            row=0,
            currency=0,
            quantum="0.01",
            rounding="HalfEven",
            principal_limit=0,
        )
    ]
    assert case.request.accounts == (7,) and case.request.reporting_currency == 0
    assert case.result.metadata["currency_units"] == ((0, "0.01", "half_even"),)
    assert case.result.metadata["instrument_units"] == (
        (0, 0, "1", "1", "linear", "positive"),
    )
    assert sum(fact.fee for fact in FACTS[name]) == fee
    assert (
        sum(fact.after_realized - fact.before_realized for fact in FACTS[name]) == gross
    )
    assert terminal - 100000 == net
    assert case.native.rows["account.terminal_balances"][0]["available"] == terminal
    position = case.native.rows["account.terminal_positions"][0]
    assert (position["lots"], position["realized_native_count"]) == (lots, gross)


@pytest.mark.parametrize(
    "name,closed,opened,closed_net,open_net,fill_count",
    [
        ("A02", 1, 0, 19.92, 0.0, 2),
        ("A03", 0, 1, 0.0, 11.95, 2),
        ("A04", 2, 0, 24.94, 0.0, 3),
    ],
)
def test_literal_a02_a03_a04_are_position_episodes_not_fills_or_actions(
    name,
    closed,
    opened,
    closed_net,
    open_net,
    fill_count,
):
    case = make_case(name)
    group = case.result.summary()["closed_outcomes_v1"]
    assert_group(group)
    assert_values(
        group,
        closed_count=closed,
        open_at_observation_end_count=opened,
        net_pnl=closed_net,
        open_realized_net_pnl=open_net,
    )
    reconciliation = group["provenance"]["executed_account_reconciliation"]
    projection = reconciliation["native_count_projection"]
    assert projection["fill_count"] == fill_count
    assert len(projection["episodes"]) == closed + opened
    assert group["currency"] == "currency:0"
    assert group["contract"]["baseline_equity"] == 1000.0
    assert group["contract"]["slippage_basis"] == "included_in_fill_price"
    assert group["source"]["account_nav_reconciled"] is False
    assert reconciliation["cash_reconciliation"] == (
        "EXACT_NATIVE_COUNTS_AVAILABLE_BUCKET_ONLY_NOT_FX_NAV"
    )
    if name == "A03":
        assert projection["episodes"][0]["remaining_lots"] == 2
        assert_values(group, win_count=0, loss_count=0)
        assert metrics(group)["win_rate"]["status"] == "undefined"
        assert metrics(group)["open_unrealized_pnl"]["status"] == "unavailable"
    if name == "A04":
        assert [row["net_count"] for row in projection["episodes"]] == [
            dict(numerator=1996, denominator=1),
            dict(numerator=498, denominator=1),
        ]


@pytest.mark.parametrize(
    "name,net,wins,losses,zero,fee",
    [
        ("A02", 19.92, 1, 0, 0, 0.08),
        ("LOSS", -20.08, 0, 1, 0, 0.08),
        ("ZERO", 0.0, 0, 0, 1, 0.05),
        ("REBATE", 0.05, 1, 0, 0, -0.05),
        ("NO_TRADES", 0.0, 0, 0, 0, 0.0),
    ],
)
def test_positive_negative_zero_rebate_and_no_trade_groups_share_finite_statuses(
    name,
    net,
    wins,
    losses,
    zero,
    fee,
):
    case = make_case(name)
    group = bridge.financial_completed_outcome_metrics(case.result)
    assert_group(group)
    assert_values(
        group,
        closed_count=wins + losses + zero,
        win_count=wins,
        loss_count=losses,
        breakeven_count=zero,
        net_pnl=net,
        allocated_fee=fee,
    )
    actual = metrics(group)
    if wins and not losses:
        assert actual["profit_factor"]["status"] == "no_loss"
        assert actual["profit_factor"]["value"] is None
    if name == "NO_TRADES":
        assert actual["win_rate"]["status"] == "undefined"
        assert actual["expected_payoff"]["value"] is None
        assert case.native.header["original_nonzero_fill_count"] == 0


def test_interleaved_instruments_keep_every_win_loss_zero_and_rebate():
    case = make_case("MIXED")
    source, produced = produce(case)
    assert [row.symbol for row in produced.ledger.records] == [
        "instrument:0",
        "instrument:1",
        "instrument:0",
        "instrument:1",
    ]
    assert [row.net_pnl for row in produced.ledger.records] == [0.95, -1.05, 0.0, 0.05]
    group = completed_outcome_metrics(
        with_metadata(case.result, **{SOURCE_KEY: source})
    )
    assert_group(group)
    assert_values(
        group,
        closed_count=4,
        win_count=2,
        loss_count=1,
        breakeven_count=1,
        win_rate=0.5,
        net_pnl=-0.05,
        expected_payoff=-0.0125,
        profit_factor=1 / 1.05,
        allocated_fee=0.10,
    )
    assert metrics(group)["largest_loss"]["value"] == -1.05


def test_native_negative_cash_is_an_observed_loss_with_discrepancy_not_pruned():
    case = make_case("ADVERSE")
    group = case.result.summary()["closed_outcomes_v1"]
    assert_group(group)
    assert_values(group, closed_count=1, loss_count=1, win_count=0, net_pnl=-1010.08)
    reconciliation = group["provenance"]["executed_account_reconciliation"]
    assert reconciliation["terminal_available_count"] == -1008
    assert reconciliation["financial_discrepancies"] == [
        dict(
            row=0,
            kind="CurrencyShortfall",
            account=7,
            currency=0,
        )
    ]


def test_reversal_fees_remain_rational_until_single_currency_conversion():
    case = make_case("RATIONAL_REVERSAL")
    source, produced = produce(case)
    rows = produced.ledger.records
    assert [row.allocated_fee for row in rows] == [
        float(Fraction(8, 300)),
        float(Fraction(4, 300)),
    ]
    assert [row.net_pnl for row in rows] == [
        float(Fraction(5992, 300)),
        float(Fraction(1496, 300)),
    ]
    exact = dict(produced.reconciliation)["native_count_projection"]
    assert [row["fee_count"] for row in exact["episodes"]] == [
        dict(numerator=8, denominator=3),
        dict(numerator=4, denominator=3),
    ]
    group = completed_outcome_metrics(
        with_metadata(case.result, **{SOURCE_KEY: source})
    )
    assert_group(group)
    assert_values(group, closed_count=2, net_pnl=24.96, allocated_fee=0.04)
    assert json.loads(
        json.dumps(dict(produced.reconciliation), allow_nan=False)
    ) == dict(produced.reconciliation)


def test_dispatch_and_bridge_use_existing_recorded_ledger_contract_and_reducer(
    monkeypatch,
):
    case = make_case("A04")
    source, produced = produce(case)
    view = with_metadata(case.result, **{SOURCE_KEY: source})
    dispatched = executed_outcomes.produce_completed_outcomes(view)
    assert dispatched == produced
    assert type(produced.ledger) is LedgerObservations
    assert type(produced.contract) is ReportingContractV1
    assert all(type(row) is RecordedOutcome for row in produced.ledger.records)
    assert produced.ledger.coverage.result_identity == source.result_identity
    assert produced.ledger.coverage.ledger == "complete"
    assert produced.ledger.coverage.dropped_rows == 0
    assert produced.ledger.valuation_time_ns == 100
    assert produced.contract.baseline_equity == 1000.0 != case.native.nav
    assert produced.contract.cost_basis == "authoritative_net"
    expected = reduce_ledger(produced.ledger, produced.contract).to_metadata()
    reduction = Mock(wraps=completed_outcomes.reduce_ledger)
    monkeypatch.setattr(completed_outcomes, "reduce_ledger", reduction)
    group = bridge.financial_completed_outcome_metrics(case.result)
    assert_group(group)
    reduction.assert_called_once()
    assert reduction.call_args.args == (produced.ledger, produced.contract)
    for key in ("metrics", "input_identity", "contract_identity"):
        assert group[key] == expected[key]
    with pytest.raises(OutcomeUnavailable):
        executed_outcomes.produce_completed_actions(view, produced)


def test_no_guessed_unrealized_holding_bars_actions_slippage_or_period_metrics():
    case = make_case("A03")
    _, produced = produce(case)
    row = produced.ledger.records[0]
    assert row.closed_at_ns is None and row.close_reason is None
    for name in (
        "action_id",
        "holding_bars",
        "open_unrealized_pnl",
        "allocated_slippage_cost",
        "return_denominator",
        "initial_risk",
        "mfe_net_pnl",
        "mae_net_pnl",
    ):
        assert getattr(row, name) is None, name
    group = bridge.financial_completed_outcome_metrics(case.result)
    assert metrics(group)["open_unrealized_pnl"]["status"] == "unavailable"
    closed = make_case("A02")
    actual = metrics(bridge.financial_completed_outcome_metrics(closed.result))
    for name in (
        "allocated_slippage_cost",
        "mean_holding_bars",
        "mean_return",
        "mean_r_multiple",
        "mean_mfe_net_pnl",
        "mean_mae_net_pnl",
    ):
        assert actual[name]["status"] == "unavailable", name
        assert actual[name]["value"] is None, name
    assert all(
        row["metric_id"].startswith("reporting.closed_trade.")
        for row in group["metrics"]
    )
    summary = case.result.summary()
    assert (
        summary["performance_status"]
        == "UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL"
    )
    assert not {"pnl_periods_v1", "sharpe", "sortino", "cagr", "twr"} & summary.keys()


def test_prices_marks_and_summary_nav_cannot_replace_actual_gross_counts():
    original = make_case("LOSS")
    changed = make_case("LOSS")
    for row in changed.native.rows["account.operations"]:
        row["price"] = "99999999.0001"
    for row in changed.native.rows["account.position_postings"]:
        row["before_average_entry"] = 900000.0
        row["after_average_entry"] = 800000.0
    for row in changed.native.rows["account.terminal_positions"]:
        row["average_entry"] = 700000.0
    changed.native.nav = changed.native.collateral_adjusted_value = 999999.0
    changed.native.marks = (999999.0,)
    changed.native.prices = (0.001,)
    _, first = produce(original)
    _, second = produce(changed)
    assert first.ledger.records == second.ledger.records
    assert second.ledger.records[0].gross_pnl == -20.0
    assert second.ledger.records[0].net_pnl == -20.08
    group = changed.result.summary()["closed_outcomes_v1"]
    assert_group(group)
    assert_values(group, loss_count=1, net_pnl=-20.08)


def test_source_is_lazy_with_two_raw_four_argument_passes_and_no_per_page_headers():
    case = make_case("A04", page_rows=1)
    assert case.native.page_calls == []
    headers = case.native.header_calls
    source = build_financial_outcome_source(case.result)
    assert case.native.header_calls == headers + 1
    calls = tuple(case.native.page_calls)
    assert len(calls) > len(ACCOUNT_SECTIONS)
    assert tuple(dict.fromkeys(call[0] for call in calls)) == ACCOUNT_SECTIONS
    assert len(calls) == len(set(calls))
    assert all(len(call) == 4 and call[2:] == (1, 4096) for call in calls)
    produce_financial_outcomes(case.result, source)
    assert tuple(case.native.page_calls) == calls + calls
    assert case.native.header_calls == headers + 2
    case.delegate.assert_called_once_with(case.request)
    assert SOURCE_KEY not in case.result.metadata


@pytest.mark.parametrize(
    "transport", [copy, deepcopy, lambda value: pickle.loads(pickle.dumps(value))]
)
def test_source_copy_pickle_is_frozen_keyword_slotted_and_detached(transport):
    case = make_case()
    source = build_financial_outcome_source(case.result)
    calls = (case.native.header_calls, tuple(case.native.page_calls))
    transported = transport(source)
    transported.validate()
    assert transported == source
    assert transported.result_identity == source.result_identity
    assert transported.currency == "currency:0" and Fraction(
        transported.quantum
    ) == Fraction(1, 100)
    assert not hasattr(transported, "__dict__")
    assert all(
        parameter.kind is inspect.Parameter.KEYWORD_ONLY
        for parameter in inspect.signature(FinancialOutcomeSourceV1).parameters.values()
    )
    assert {item.name: item.init for item in fields(source)} == dict(
        binding=True,
        pages=True,
        currency_id=True,
        limits=True,
        producer=False,
        schema=False,
        result_identity=False,
    )
    assert source.limits == (4096, 200000, 32 * 1024**2)
    assert source.to_metadata()["limits"] == dict(
        maximum_total_page_reads=4096,
        maximum_population_rows=200000,
        maximum_snapshot_json_bytes=32 * 1024**2,
    )
    assert source.to_metadata()["validation_passes"] == 2
    with pytest.raises(FrozenInstanceError):
        transported.currency_id = 1
    before = transported.pages.rows("account.fees")
    case.native.rows["account.fees"][0]["count"] = -999
    assert transported.pages.rows("account.fees") == before
    metadata = transported.to_metadata()
    metadata["raw_capture"]["identity"] = "not-retained"
    assert transported.to_metadata() != metadata
    assert (case.native.header_calls, tuple(case.native.page_calls)) == calls


@pytest.mark.parametrize(
    "field,value",
    [
        ("result_identity", "0" * 64),
        ("producer", "other"),
        ("schema", "other"),
        ("currency_id", True),
        ("limits", (True, 1, 1)),
    ],
)
def test_corrupted_source_validation_and_pickle_do_not_bypass_authority(field, value):
    source = copy(build_financial_outcome_source(make_case().result))
    object.__setattr__(source, field, value)
    with pytest.raises(OutcomeInvalid):
        source.validate()
    with pytest.raises(OutcomeInvalid):
        pickle.dumps(source)


def test_unit_spellings_are_semantic_fractions_and_native_enum_mapping_is_preserved():
    case = make_case()
    result = with_metadata(
        case.result,
        currency_units=((0, "0.0100", "half_even"),),
        instrument_units=((0, 0, "1.00", "1.000", "linear", "positive"),),
    )
    source = build_financial_outcome_source(result)
    assert produce_financial_outcomes(result, source).ledger.records[0].net_pnl == 19.92


@pytest.mark.parametrize(
    "transport", [copy, deepcopy, lambda value: pickle.loads(pickle.dumps(value))]
)
def test_transported_source_uses_validated_binding_value_not_python_address(transport):
    case = make_case("A02")
    source = build_financial_outcome_source(case.result)
    transported = transport(source)
    produced = produce_financial_outcomes(case.result, transported)
    assert produced.source == source
    assert produced.ledger.records[0].net_pnl == 19.92
    case.delegate.assert_called_once_with(case.request)


@pytest.mark.parametrize(
    "field,value,status",
    [("result_identity", "0" * 64, "invalid"), ("limits", (1, 1, 1), "unavailable")],
)
def test_direct_shared_consumer_handles_source_serialization_status(
    field, value, status
):
    case = make_case()
    source = copy(build_financial_outcome_source(case.result))
    object.__setattr__(source, field, value)
    before = tuple(case.native.page_calls)
    group = completed_outcome_metrics(
        with_metadata(case.result, **{SOURCE_KEY: source})
    )
    assert_group(group, status)
    assert group["metrics"] == []
    assert case.native.page_calls == list(before)
    case.delegate.assert_called_once_with(case.request)


@pytest.mark.parametrize(
    "changes",
    [
        dict(valuation_asof_ns=99),
        dict(retention="score"),
        dict(reporting_numeraire="currency:1"),
        dict(currency_units=((0, "0.1", "half_even"),)),
        dict(currency_units=((0, "0.01", "HalfEven"),)),
        dict(currency_units=((1, "0.01", "half_even"),)),
        dict(instrument_units=((0, 0, "2", "1", "linear", "positive"),)),
        dict(instrument_units=((0, 0, "1", "2", "linear", "positive"),)),
        dict(instrument_units=((0, 0, "1", "1", "Linear", "positive"),)),
        dict(instrument_units=((0, 1, "1", "1", "linear", "positive"),)),
        dict(instrument_units=()),
        dict(backend="python"),
        dict(financial_execution_binding_status="unbound"),
    ],
)
def test_contradictory_horizon_currency_units_and_binding_are_invalid(changes):
    case = make_case()
    group = bridge.financial_completed_outcome_metrics(
        with_metadata(case.result, **changes)
    )
    assert_group(group, "invalid")
    case.delegate.assert_called_once_with(case.request)


@pytest.mark.parametrize(
    "field,value",
    [
        ("account_owner", 123),
        ("account_generation", 99),
        ("requested_as_of", 101),
    ],
)
def test_wrong_current_native_owner_or_horizon_is_invalid_before_page_reads(
    field, value
):
    case = make_case()
    case.native.header[field] = value
    group = bridge.financial_completed_outcome_metrics(case.result)
    assert_group(group, "invalid")
    assert case.native.page_calls == []
    assert case.result.native is case.native


@pytest.mark.parametrize(
    "field,value",
    [
        ("account_owner", 123),
        ("account_generation", 99),
        ("observed_at", 101),
    ],
)
def test_page_owner_generation_or_horizon_cannot_substitute_another_capture(
    field, value
):
    case = make_case()
    case.native.change_page = lambda page: page.update({field: value})
    assert_group(bridge.financial_completed_outcome_metrics(case.result), "invalid")
    assert len(case.native.page_calls) == 1


@pytest.mark.parametrize(
    "section,index,field,value",
    [
        ("account.operations", 1, "price", "999.99"),
        ("account.fees", 1, "count", 4),
        ("account.position_postings", 1, "after_realized_native_count", 2001),
        ("account.terminal_balances", 0, "available", 101993),
    ],
)
def test_same_owner_generation_and_header_do_not_admit_changed_fact_content(
    monkeypatch,
    section,
    index,
    field,
    value,
):
    case = make_case()
    source = build_financial_outcome_source(case.result)
    header = deepcopy(case.native.header)
    original_identity = source.pages.identity
    case.native.rows[section][index][field] = value
    assert case.native.header == header
    source.binding.validate_native(case.native)
    with pytest.raises(OutcomeInvalid, match="retained facts differ"):
        produce_financial_outcomes(case.result, source)
    reduction = Mock(side_effect=AssertionError("stale facts must not reach reduction"))
    monkeypatch.setattr(completed_outcomes, "reduce_ledger", reduction)
    group = completed_outcome_metrics(
        with_metadata(case.result, **{SOURCE_KEY: source})
    )
    assert_group(group, "invalid")
    assert "retained facts differ" in group["reason"]
    reduction.assert_not_called()
    assert source.pages.identity == original_identity
    case.delegate.assert_called_once_with(case.request)


@pytest.mark.parametrize(
    "section,index,changes",
    [
        ("account.position_postings", 1, dict(after_lots=1)),
        ("account.position_postings", 1, dict(before_realized_native_count=1)),
        ("account.position_postings", 1, dict(after_realized_native_count=2001)),
        ("account.position_postings", 1, dict(operation_id=999)),
        ("account.fees", 1, dict(count=4)),
        ("account.cash_postings", 1, dict(before_count=99996)),
        ("account.cash_postings", 1, dict(after_count=101993)),
        ("account.terminal_balances", 0, dict(available=101993)),
        ("account.terminal_positions", 0, dict(lots=1)),
        ("account.terminal_positions", 0, dict(realized_native_count=2001)),
        ("account.opening_balances", 0, dict(account=8)),
        ("account.cash_postings", 1, dict(currency=1)),
    ],
)
def test_malformed_actual_ledger_rows_are_invalid_not_empty_success(
    section, index, changes
):
    def change(rows):
        rows[section][index].update(changes)

    case = make_case(change_rows=change)
    assert_group(bridge.financial_completed_outcome_metrics(case.result), "invalid")
    assert case.result.native is case.native
    case.delegate.assert_called_once_with(case.request)


@pytest.mark.parametrize(
    "schema", ["carry_schema", "product_schema", "order_schema", "risk_schema"]
)
def test_broader_engine_profiles_have_explicit_unavailable_group(schema):
    case = make_case()
    group = bridge.financial_completed_outcome_metrics(
        with_metadata(case.result, **{schema: 1})
    )
    assert_group(group, "unavailable")
    assert case.native.page_calls == []


@pytest.mark.parametrize("status", ["INCOMPLETE", "UNPRICEABLE"])
def test_noncomplete_financial_status_is_unavailable_before_page_reads(status):
    case = make_case(financial_status=status)
    group = case.result.summary()["closed_outcomes_v1"]
    assert_group(group, "unavailable")
    assert case.native.page_calls == []
    case.delegate.assert_called_once_with(case.request)


@pytest.mark.parametrize(
    "profile",
    [
        "carry_in",
        "premium",
        "inverse",
        "correction",
        "funding",
        "multicurrency",
        "foreign_fee",
    ],
)
def test_unsupported_or_contradictory_authority_never_becomes_zero(profile):
    def change(rows):
        if profile == "carry_in":
            rows["account.opening_positions"][0].update(lots=1, average_entry=100.0)
        elif profile in {"premium", "inverse"}:
            rows["account.plan_instruments"][0]["product"] = profile.title()
        elif profile == "multicurrency":
            rows["account.plan_currencies"].append(
                dict(
                    row=1,
                    currency=1,
                    quantum="0.01",
                    rounding="HalfEven",
                    principal_limit=0,
                )
            )
        elif profile == "foreign_fee":
            rows["account.fees"][1]["currency"] = 1
        else:
            operation = rows["account.operations"][1]
            for name in ("account", "instrument", "lots", "price"):
                operation.pop(name)
            if profile == "correction":
                operation.update(kind="Correction", target=101, replacement_row=0)
            else:
                operation.update(
                    kind="SettledCashflow",
                    account=7,
                    currency=0,
                    channel="Funding",
                    count=2000,
                )

    case = make_case(change_rows=change)
    result = case.result
    if profile in {"premium", "inverse"}:
        result = with_metadata(
            result, instrument_units=((0, 0, "1", "1", profile, "positive"),)
        )
    group = bridge.financial_completed_outcome_metrics(result)
    assert_group(group, "invalid" if profile == "correction" else "unavailable")
    assert group["metrics"] == []
    case.delegate.assert_called_once_with(case.request)


@pytest.mark.parametrize("keyword", ["maximum_pages", "maximum_rows", "maximum_bytes"])
@pytest.mark.parametrize("value", [True, False, 0, -1, 1.0, "1", None])
def test_source_caps_require_positive_exact_integers_before_getters(keyword, value):
    case = make_case()
    count = case.native.header_calls
    with pytest.raises(OutcomeInvalid):
        build_financial_outcome_source(case.result, **{keyword: value})
    assert case.native.header_calls == count
    assert case.native.page_calls == []


@pytest.mark.parametrize(
    "keyword,value",
    [
        ("maximum_pages", 19),
        ("maximum_pages", 39),
        ("maximum_rows", 1),
        ("maximum_bytes", 1),
    ],
)
def test_report_budget_is_unavailable_without_truncation_or_replay(
    monkeypatch, keyword, value
):
    case = make_case()
    original = deepcopy(case.native.rows)
    monkeypatch.setattr(
        bridge,
        "build_financial_outcome_source",
        partial(
            build_financial_outcome_source,
            **{keyword: value},
        ),
    )
    group = case.result.summary()["closed_outcomes_v1"]
    assert_group(group, "unavailable")
    assert keyword in group["reason"]
    assert case.native.page_calls == []
    assert case.native.rows == original
    assert (
        case.result.financial_audit_page("account.operations", 0)["rows"]
        == original["account.operations"]
    )
    case.delegate.assert_called_once_with(case.request)


def test_one_total_page_read_is_valid_but_unavailable_not_invalid():
    case = make_case()
    headers = case.native.header_calls
    with pytest.raises(OutcomeUnavailable, match="two bounded"):
        build_financial_outcome_source(case.result, maximum_pages=1)
    assert case.native.page_calls == [] and case.native.header_calls == headers


@pytest.mark.parametrize("maximum_pages", [40, 41])
def test_exact_retained_byte_boundary_and_late_overflow_never_return_partial_source(
    maximum_pages,
):
    case = make_case("A04")
    source = build_financial_outcome_source(case.result)
    size = len(source.pages.metadata_json) + sum(
        len(blob) for _, rows in source.pages.section_rows for blob in rows
    )
    row_count = sum(len(rows) for _, rows in source.pages.section_rows)
    case.native.page_calls.clear()
    exact = build_financial_outcome_source(
        case.result,
        maximum_pages=maximum_pages,
        maximum_rows=row_count,
        maximum_bytes=size,
    )
    assert len(case.native.page_calls) == 20
    assert exact.pages == source.pages
    assert exact.limits == (maximum_pages, row_count, size)
    assert exact.result_identity != source.result_identity
    produce_financial_outcomes(case.result, exact)
    assert len(case.native.page_calls) == 40 <= maximum_pages
    with pytest.raises(OutcomeUnavailable):
        replace(exact, limits=(39, row_count, size))
    case.native.page_calls.clear()
    with pytest.raises(OutcomeUnavailable, match="maximum_bytes"):
        build_financial_outcome_source(case.result, maximum_bytes=size - 1)
    assert case.native.page_calls
    assert SOURCE_KEY not in case.result.metadata
    assert (
        case.native.rows["account.terminal_positions"][0]["realized_native_count"]
        == 2500
    )
    case.delegate.assert_called_once_with(case.request)


@pytest.mark.parametrize("quantum", ["1" + "0" * 400, "0." + "0" * 400 + "1"])
def test_nonfinite_or_nonzero_to_zero_amount_conversion_is_explicit_unavailable(
    quantum,
):
    case = make_case(quantum=quantum)
    assert_group(bridge.financial_completed_outcome_metrics(case.result), "unavailable")


@pytest.mark.parametrize("opening", [0, -100])
def test_nonpositive_actual_scope_opening_cash_is_not_replaced_by_nav(opening):
    def change(rows):
        rows["account.opening_balances"][0]["available"] = opening
        rows["account.terminal_balances"][0]["available"] = opening

    case = make_case("NO_TRADES", change_rows=change)
    assert case.native.nav > 0
    group = bridge.financial_completed_outcome_metrics(case.result)
    assert_group(group, "unavailable")
    assert "positive" in group["reason"]


def test_missing_before_binding_is_unavailable_without_any_audit_getters(monkeypatch):
    case = make_case(bound=False)
    assert case.native.header_calls == 0 and case.native.page_calls == []
    monkeypatch.setattr(case.native, "financial_audit_metadata_v1", forbidden)
    monkeypatch.setattr(case.native, "financial_audit_page_v1", forbidden)
    group = case.result.summary()["closed_outcomes_v1"]
    assert_group(group, "unavailable")
    assert "before-execution" in group["reason"]
    with pytest.raises(OutcomeUnavailable, match="before-execution"):
        build_financial_outcome_source(case.result)


def test_missing_retained_page_reader_is_unavailable_without_replay(monkeypatch):
    case = make_case()
    monkeypatch.setattr(case.native, "financial_audit_page_v1", None)
    group = case.result.summary()["closed_outcomes_v1"]
    assert_group(group, "unavailable")
    assert "page authority" in group["reason"]
    assert case.result.native is case.native
    assert case.native.page_calls == []
    case.delegate.assert_called_once_with(case.request)


@pytest.mark.parametrize("retention", ["score", "audit"])
def test_legacy_v1_has_no_report_group_audit_getter_or_request_hash(
    monkeypatch, retention
):
    case = make_case()
    legacy = financial_replay.FinancialReplayRequest(
        **{
            item.name: getattr(case.request, item.name)
            for item in fields(financial_replay.FinancialReplayRequest)
            if item.init
        }
    )
    legacy = replace(legacy, retention=retention)
    monkeypatch.setattr(case.native, "financial_audit_metadata_v1", forbidden)
    monkeypatch.setattr(case.native, "financial_audit_page_v1", forbidden)
    monkeypatch.setattr(financial_execution_binding, "_request_identity", forbidden)
    monkeypatch.setattr(bridge, "build_financial_outcome_source", forbidden)
    mocked_delegate = Mock(return_value=case.native)
    monkeypatch.setattr(replay, "run_financial_replay", mocked_delegate)
    result = replay.run_native_financial_replay(legacy, report_level=retention)
    summary = result.summary()
    assert "financial_execution_binding_status" not in result.metadata
    assert "closed_outcomes_v1" not in summary
    assert set(summary) == {
        "financial_contract",
        "nav",
        "collateral_adjusted_value",
        "financial_status",
        "lifecycle_status",
        "carry_events",
        "carry_shortfalls",
        "carry_rejected",
        "outstanding",
        "performance_status",
        "funding_entitlement_policy",
    }
    mocked_delegate.assert_called_once_with(legacy)


def test_summary_uses_ephemeral_same_owner_view_and_leaves_original_metadata_unchanged(
    monkeypatch,
):
    case = make_case()
    original = case.result.metadata
    snapshot = dict(original)
    consumer = Mock(wraps=bridge.completed_outcome_metrics)
    monkeypatch.setattr(bridge, "completed_outcome_metrics", consumer)
    first = case.result.summary()["closed_outcomes_v1"]
    assert_group(first)
    view = consumer.call_args.args[0]
    assert view is not case.result and view.native is case.native
    assert view.observation_history is case.result.observation_history
    assert type(view.metadata[SOURCE_KEY]) is FinancialOutcomeSourceV1
    assert case.result.metadata is original and dict(original) == snapshot
    assert SOURCE_KEY not in original
    first["metrics"][0]["value"] = -999
    first["source"]["currency"] = "changed"
    second = case.result.summary()["closed_outcomes_v1"]
    assert_group(second)
    assert_values(second, closed_count=1, net_pnl=19.92)
    assert case.result.metadata is original and dict(original) == snapshot
    case.delegate.assert_called_once_with(case.request)


class SingleLookupMetadata(Mapping):
    def __init__(self, source):
        self.source, self.lookups = source, 0

    def __getitem__(self, key):
        assert key == SOURCE_KEY
        self.lookups += 1
        return self.source

    def __iter__(self):
        raise AssertionError("unknown generic metadata must not be scanned")

    def __len__(self):
        raise AssertionError("unknown generic metadata size must not be queried")


@pytest.mark.parametrize(
    "unknown",
    [
        None,
        {},
        "untyped",
        SimpleNamespace(producer="native_currency_position_episodes_v1"),
    ],
)
def test_loaded_financial_registry_preserves_unknown_generic_single_lookup(
    monkeypatch, unknown
):
    metadata = SingleLookupMetadata(unknown)
    importer = Mock(
        side_effect=AssertionError("unknown source must not import a producer")
    )
    monkeypatch.setattr(completed_outcomes, "import_module", importer)
    group = completed_outcome_metrics(SimpleNamespace(metadata=metadata))
    assert_group(group, "unavailable")
    assert metadata.lookups == 1
    importer.assert_not_called()


@pytest.mark.parametrize("stage", ["header", "page", "producer", "reducer"])
def test_unknown_failures_propagate_same_exception_with_original_native_owner(
    monkeypatch, stage
):
    case = make_case()
    error = RuntimeError("synthetic unknown failure: " + stage)
    failure = Mock(side_effect=error)
    if stage == "header":
        monkeypatch.setattr(case.native, "financial_audit_metadata_v1", failure)
    elif stage == "page":
        case.native.page_error = error
    elif stage == "producer":
        monkeypatch.setattr(executed_outcomes, "produce_completed_outcomes", failure)
    else:
        monkeypatch.setattr(completed_outcomes, "reduce_ledger", failure)
    with pytest.raises(RuntimeError) as caught:
        case.result.summary()
    assert caught.value is error
    assert caught.value.quantbt_financial_partial is case.native
    assert case.result.native is case.native
    assert SOURCE_KEY not in case.result.metadata
    case.delegate.assert_called_once_with(case.request)
