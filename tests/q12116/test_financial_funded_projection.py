"""Status: NOT_RUN. Independent funded normalization over authored page facts.

No test here supplies native execution or account qualification. Trade counts
and paid funding remain separate authorities on the original complete pages.
"""

from copy import copy, deepcopy
from dataclasses import FrozenInstanceError, fields, replace
from fractions import Fraction
import pickle
from unittest.mock import Mock

import pytest

from quantbt.core import financial_funded_outcome_projection as funded_projection
from quantbt.core.financial_funded_outcome_projection import (
    FinancialFundedRecordedProjectionV1,
    project_funded_financial_pages,
)
from quantbt.core.financial_funding_attribution import FinancialFundingAttributionV1
from quantbt.core.financial_order_outcome_projection import (
    project_order_financial_pages,
)
from quantbt.core.financial_outcome_projection import project_recorded_financial_pages
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable

from .financial_funded_report_fixture import (
    LONG,
    SHORT,
    _base,
    _case,
    _entitlement,
    _funding_cash,
    _payment,
    _refresh,
    _trace,
    no_financial_runtime,
    pages_and_chronology,
    raw_funded_case,
)
from .financial_order_outcome_report_fixture import pending_reservation
from .test_financial_outcome_projection import CASES


def project(raw):
    pages, chronology = pages_and_chronology(raw)
    return project_funded_financial_pages(pages, chronology, reporting_currency=0)


@pytest.mark.parametrize(
    "name,gross,fees,funding,trade_net,cash_delta",
    [
        ("LONG_DEBIT", 2000, 8, -17, 1992, 1975),
        ("LOSS_IMPROVED", -2000, 8, 17, -2008, -1991),
        ("LOSS_TO_WIN", -2000, 8, 2100, -2008, 92),
        ("WIN_TO_LOSS", 2000, 8, -2100, 1992, -108),
        ("SHORT_CREDIT", 500, 8, 17, 492, 509),
        ("PARTIAL", 1200, 5, -23, 1195, 1172),
        ("REVERSAL", 2500, 6, 8, 2494, 2502),
        ("PAID_ZERO", 2000, 8, 0, 1992, 1992),
        ("REVISED_DEBIT", 2000, 8, -5, 1992, 1987),
        ("REVISED_ZERO", 2000, 8, 0, 1992, 1992),
        ("REVISED_CREDIT", 2000, 8, 21, 1992, 2013),
        ("ORDER_DEBIT", 2000, 8, -17, 1992, 1975),
    ],
)
def test_literal_trade_fee_and_funding_counts_reconcile_whole_cash(
    name,
    gross,
    fees,
    funding,
    trade_net,
    cash_delta,
):
    raw = raw_funded_case(name)
    result = project(raw)
    assert type(result) is FinancialFundedRecordedProjectionV1
    assert type(result.funding) is FinancialFundingAttributionV1
    assert result.account == (7 if name == "ORDER_DEBIT" else 0)
    assert (result.currency, result.quantum, result.rounding) == (0, "0.01", "HalfEven")
    assert result.instruments == ((0, 0, "1", "1", "Linear", "Positive"),)
    assert result.opening_available_count == 100000
    assert result.terminal_available_count == 100000 + cash_delta
    assert result.projection.gross_count == gross
    assert result.projection.fee_count == Fraction(fees)
    assert result.projection.net_count == Fraction(trade_net)
    assert result.funding.funding_count == funding
    assert result.projection.net_count + result.funding.funding_count == cash_delta
    pages, chronology = pages_and_chronology(raw)
    assert result.funding.pages_identity == pages.identity
    assert result.funding.chronology_identity == chronology.identity
    result.validate()


def test_partial_is_open_and_reversal_keeps_distinct_episode_funding():
    partial = project(raw_funded_case("PARTIAL"))
    assert partial.projection.episodes[0].remaining_lots == 2
    assert partial.projection.episodes[0].closed_at_ns is None
    assert partial.funding.episode_amounts == ((LONG, -23),)
    reversal = project(raw_funded_case("REVERSAL"))
    assert reversal.funding.episode_amounts == ((LONG, 17), (SHORT, -9))
    assert tuple(row.net_count for row in reversal.projection.episodes) == (1996, 498)


def test_zero_lot_opening_realized_baselines_and_unused_instrument_are_preserved():
    raw = raw_funded_case("ZERO_OPENING_BASELINE")
    pages, _ = pages_and_chronology(raw)
    opening = pages.rows("account.opening_positions")
    assert tuple(
        (row["instrument"], row["lots"], row["realized_native_count"])
        for row in opening
    ) == (
        (0, 0, 77),
        (1, 0, 13),
    )
    result = project(raw)
    assert result.projection.gross_count == 2000
    assert result.projection.net_count == 1992
    assert result.funding.episode_amounts == ((LONG, -17),)
    assert result.funding.pages_identity == pages.identity
    assert result.projection.terminal_positions == ((0, 0, 0, 2077), (0, 1, 0, 13))
    assert result.terminal_available_count == 101975
    assert pages.rows("account.opening_positions") == opening


@pytest.mark.parametrize("field,value", [("account", 9), ("instrument", 99)])
def test_zero_lot_opening_rows_still_require_known_owner_and_instrument(field, value):
    raw = raw_funded_case("ZERO_OPENING_BASELINE")
    raw[1]["account.opening_positions"][1][field] = value
    with pytest.raises(OutcomeInvalid):
        project(raw)


@pytest.mark.parametrize(
    "boundary,lots,amount,owner,amounts",
    [
        (10, 0, 0, None, ((LONG, 0), (SHORT, 0))),
        (20, 2, 17, LONG, ((LONG, 17), (SHORT, 0))),
        (25, -1, -13, SHORT, ((LONG, 0), (SHORT, -13))),
    ],
)
def test_equal_time_funding_precedes_entry_reversal_and_exit(
    boundary,
    lots,
    amount,
    owner,
    amounts,
):
    result = project(
        _case(amount, transitions=CASES["A04"], boundary=boundary, lots=lots)
    )
    assert result.funding.episode_amounts == amounts
    assert result.funding.payments == ((201, 101, owner, amount, 0),)


@pytest.mark.parametrize(
    "name,amounts",
    [
        ("LATE_PAY", ((LONG, 31), ("financial:0:0:3", 0))),
        ("LATE_ENTITLEMENT", ((LONG, -31), (SHORT, 0))),
    ],
)
def test_delayed_entitlement_and_payment_keep_original_episode(name, amounts):
    result = project(raw_funded_case(name))
    assert result.funding.episode_amounts == amounts
    assert result.funding.payments[0][2] == LONG


@pytest.mark.parametrize(
    "name,amount",
    [("REVISED_DEBIT", -5), ("REVISED_ZERO", 0), ("REVISED_CREDIT", 21)],
)
def test_asof_final_payment_vintage_not_sum_of_original_and_final(name, amount):
    result = project(raw_funded_case(name))
    assert result.funding.payments == ((201, 101, LONG, amount, 1),)
    assert result.funding.to_metadata()["correction_membership"] == (
        "FINAL_NATIVE_PAYMENT_VINTAGE_NOT_PER_CORRECTION_EVENT_TARGET"
    )


def test_multiple_revisions_do_not_invent_per_correction_target_lineage():
    metadata, rows = _base(CASES["A04"])
    _entitlement(rows, 101, lots=2)
    _entitlement(rows, 102, lots=-1)
    _payment(rows, 201, 101, 10, revision=1)
    _payment(rows, 202, 102, -2, revision=1)
    for event, amount, at in (
        (201, 17, 40),
        (202, -9, 41),
        (301, -1, 60),
        (302, 1, 61),
    ):
        _funding_cash(metadata, rows, event, amount, at)
    trace = (
        _trace(101, 15, 15, 2),
        _trace(102, 21, 21, -1),
        _trace(201, 40, 40, 2, 17),
        _trace(202, 41, 41, -1, -9),
        _trace(301, 60, 60, 2, -1),
        _trace(302, 61, 61, -1, 1),
    )
    result = project((metadata, rows, trace))
    assert result.funding.payments == (
        (201, 101, LONG, 10, 1),
        (202, 102, SHORT, -2, 1),
    )
    assert result.terminal_available_count == 102502
    assert result.funding.to_metadata()["correction_membership"].endswith(
        "NOT_PER_CORRECTION_EVENT_TARGET"
    )


@pytest.mark.parametrize("name", ["LONG_DEBIT", "ORDER_DEBIT"])
def test_normalization_uses_original_pages_without_filtering_funding(monkeypatch, name):
    pages, chronology = pages_and_chronology(raw_funded_case(name))
    attribution = Mock(wraps=funded_projection.attribute_financial_funding)
    monkeypatch.setattr(funded_projection, "attribute_financial_funding", attribution)
    result = project_funded_financial_pages(pages, chronology, reporting_currency=0)
    assert attribution.call_count == 1
    assert attribution.call_args.args[0] is pages
    assert attribution.call_args.args[3] is chronology
    assert pages.rows("account.operations")[-1]["channel"] == "Funding"
    assert result.funding.pages_identity == pages.identity
    old = (
        project_order_financial_pages
        if name == "ORDER_DEBIT"
        else project_recorded_financial_pages
    )
    with pytest.raises(OutcomeUnavailable):
        old(pages, reporting_currency=0)


def test_paid_zero_flat_inventory_creates_no_trade_or_action():
    result = project(raw_funded_case("FLAT_ZERO"))
    assert result.projection.episodes == ()
    assert result.projection.fill_count == 0
    assert result.funding.episode_amounts == ()
    assert result.funding.payments == ((201, 101, None, 0, 0),)
    assert result.terminal_available_count == 100000


@pytest.mark.parametrize("missing", ["unpaid", "payment", "trace"])
def test_incomplete_funding_is_never_zero_funding(missing):
    if missing == "unpaid":
        metadata, rows = _base()
        _entitlement(rows, paid=False)
        _refresh(metadata, rows)
        raw = metadata, rows, (_trace(101, 15, 15, 2),)
        error = OutcomeUnavailable
    else:
        metadata, rows, trace = raw_funded_case("PAID_ZERO")
        if missing == "payment":
            rows["carry.funding_payments"].clear()
            _refresh(metadata, rows)
            error = OutcomeInvalid
        else:
            trace = trace[:1]
            error = OutcomeUnavailable
        raw = metadata, rows, trace
    with pytest.raises(error):
        project(raw)


@pytest.mark.parametrize(
    "section,index,field,value",
    [
        ("account.operations", 2, "count", -18),
        ("account.operations", 2, "correlation_id", None),
        ("account.operations", 2, "revision", 1),
        ("account.cash_postings", -1, "after_count", 101976),
        ("account.cash_postings", -1, "currency", 1),
        ("account.cash_postings", -1, "source_event_id", 999),
        ("account.position_postings", 1, "after_realized_native_count", 2001),
        ("account.terminal_positions", 0, "lots", 1),
        ("account.terminal_balances", 0, "available", 101976),
        ("account.fees", 0, "count", 4),
        ("carry.entitlements", 0, "lots", 3),
        ("carry.funding_payments", 0, "amount", 0),
        ("carry.frontier", 0, "native_frontier_at", 101),
        ("carry.frontier", 0, "clock_frontier_microstep", 1),
        ("carry.frontier", 0, "account_owner", 123),
    ],
)
def test_known_page_money_inventory_membership_and_clock_contradictions_invalid(
    section,
    index,
    field,
    value,
):
    raw = raw_funded_case()
    raw[1][section][index][field] = value
    with pytest.raises(OutcomeInvalid):
        project(raw)


@pytest.mark.parametrize(
    "column,value", [(3, 9), (4, 1), (5, 3), (6, 0), (7, 778), (8, 1)]
)
def test_payment_trace_contradictions_are_invalid_not_reduced(column, value):
    metadata, rows, trace = raw_funded_case()
    changed = list(trace[1])
    changed[column] = value
    with pytest.raises(OutcomeInvalid):
        project((metadata, rows, (trace[0], tuple(changed))))


@pytest.mark.parametrize(
    "profile",
    ["carry_in", "inverse", "other_cash", "foreign_fee", "incomplete", "borrow"],
)
def test_unqualified_authority_is_unavailable(profile):
    metadata, rows, trace = raw_funded_case()
    if profile == "carry_in":
        rows["account.opening_positions"] = [
            dict(
                row=0,
                account=0,
                instrument=0,
                lots=2,
                average_entry=100.0,
                realized_native_count=0,
            )
        ]
    elif profile == "inverse":
        rows["account.plan_instruments"][0]["product"] = "Inverse"
    elif profile == "other_cash":
        rows["account.operations"][-1]["channel"] = "Income"
    elif profile == "foreign_fee":
        rows["account.fees"][0]["currency"] = 1
    elif profile == "incomplete":
        metadata["financial_status"] = "INCOMPLETE"
    else:
        rows["carry.borrow"] = [
            dict(
                account=0,
                currency=0,
                rate="0",
                law="PerPeriod",
                period_ns=1,
                free_count=0,
                capacity=0,
                grace_until=0,
                available_at=0,
                maximum_age_ns=100,
                minimum_accrual_count=0,
                accrued_through=0,
                recalled=False,
            )
        ]
    with pytest.raises(OutcomeUnavailable):
        project((metadata, rows, trace))


@pytest.mark.parametrize(
    "field,value", [("operation_id", 999), ("source_id", 999), ("report_id", 300)]
)
def test_funded_orders_require_exact_original_fill_links(field, value):
    raw = raw_funded_case("ORDER_DEBIT")
    raw[1]["carry.execution_links"][1][field] = value
    with pytest.raises(OutcomeInvalid):
        project(raw)


def test_funded_orders_require_discharged_reservations():
    metadata, rows, trace = raw_funded_case("ORDER_DEBIT")
    # Reuse the outstanding-obligation helper before the later funding root.
    funding_root, funding_cash = (
        rows["account.operations"].pop(),
        rows["account.cash_postings"].pop(),
    )
    rows["account.terminal_balances"][0]["available"] = 101992
    pending_reservation(rows)
    funding_root.update(row=7, root_row=7)
    funding_cash.update(row=12, before_count=101983, after_count=101966)
    rows["account.operations"].append(funding_root)
    rows["account.cash_postings"].append(funding_cash)
    rows["account.terminal_balances"][0]["available"] = 101966
    _refresh(metadata, rows)
    with pytest.raises(OutcomeUnavailable):
        project((metadata, rows, trace))


@pytest.mark.parametrize(
    "transport", [copy, deepcopy, lambda value: pickle.loads(pickle.dumps(value))]
)
def test_funded_recorded_projection_is_frozen_and_transport_validated(transport):
    result = project(raw_funded_case("REVERSAL"))
    restored = transport(result)
    assert type(restored) is FinancialFundedRecordedProjectionV1
    assert restored == result
    restored.validate()
    with pytest.raises((FrozenInstanceError, AttributeError)):
        restored.terminal_available_count = 0
    assert {field.name for field in fields(result)} == {
        "account",
        "currency",
        "quantum",
        "rounding",
        "instruments",
        "opening_available_count",
        "terminal_available_count",
        "projection",
        "funding",
    }


@pytest.mark.parametrize(
    "field,value",
    [("account", 9), ("currency", True), ("terminal_available_count", 101976)],
)
def test_tampered_projection_cannot_validate_copy_or_pickle(field, value):
    result = project(raw_funded_case())
    object.__setattr__(result, field, value)
    for operation in (
        result.validate,
        lambda: copy(result),
        lambda: deepcopy(result),
        lambda: pickle.dumps(result),
    ):
        with pytest.raises(OutcomeInvalid):
            operation()


def test_forged_cross_projection_funding_is_not_resealed_by_constructor():
    result = project(raw_funded_case())
    foreign = project(raw_funded_case("PARTIAL"))
    with pytest.raises(OutcomeInvalid):
        replace(result, funding=foreign.funding)
    with pytest.raises(OutcomeInvalid):
        replace(result, projection=foreign.projection)


def test_reporting_currency_needs_conversion_authority_not_implicit_fx():
    pages, chronology = pages_and_chronology(raw_funded_case())
    with pytest.raises(OutcomeUnavailable):
        project_funded_financial_pages(pages, chronology, reporting_currency=1)
    with pytest.raises(OutcomeInvalid):
        project_funded_financial_pages(pages, chronology, reporting_currency=True)
