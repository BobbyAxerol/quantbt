"""Literal W01/W02 hand oracles through the public native event route.

Author-only synthetic specifications. No facade, observed-market, calibration,
profitability, independent-reference or installed-artifact certificate is implied.
"""
from dataclasses import replace

import pytest

from .funding_calendar import (
    BASKET_PILOTS, CALENDAR_PILOTS, CARRY_PILOTS, PILOT_SCOPE, STAT_PILOTS, PrefixRatioPolicy,
    calendar_expiry, carry_round_trip, partial_basket, stat_pair,
)
from .support import balances, rows, run


@pytest.mark.parametrize("retention", ("score", "compact", "audit"))
@pytest.mark.parametrize("identifier,financed,rate,cash", CARRY_PILOTS,
    ids=[row[0] for row in CARRY_PILOTS])
def test_w01_actual_spot_perp_cash_fees_funding_and_repayment(identifier, financed, rate, cash, retention):
    result = run(carry_round_trip(financed=financed, rate=rate, retention=retention))
    assert balances(result)[(0, 0)] == (cash, 0, 0, 0, 0, 0, 0)
    assert balances(result).get((0, 1), (0,) * 7) == (0,) * 7
    assert result.native.position_lots.tolist() == [0]
    assert result.native.order_execution.original_fill_count == 4
    assert result.nav == pytest.approx(cash / 100, abs=1e-10)
    if retention == "audit":
        output = result.native.order_execution
        assert output.report_fee_counts.tolist() == [200, 200, 210, 210]
        funding = [row for row in result.native.carry_trace.reshape(-1, 9).tolist()
                   if row[0] == 20_012]
        assert len(funding) == 1
        assert funding[0][5:8] == [-2, {"0.001": 20, "-0.001": -20, "0": 0}[rate], 10]
        if financed:
            repayment = [row for row in result.native.carry_trace.reshape(-1, 9).tolist()
                         if row[0] == 20_004]
            assert len(repayment) == 1 and repayment[0][6:8] == [10_400, 10_400]


def test_w01_predicted_rate_is_not_cash_and_delayed_receipt_uses_actual_two():
    before = run(carry_round_trip(financed=True, as_of=17))
    paid = run(carry_round_trip(financed=True, as_of=21))
    accrued = run(carry_round_trip(financed=True, as_of=24))
    assert balances(before)[(0, 0)] == (89_600, 0, 0, 10_000, 0, 0, 0)
    assert balances(paid)[(0, 0)] == (89_620, 0, 0, 10_000, 0, 0, 0)
    assert balances(accrued)[(0, 0)] == (89_620, 0, 0, 10_000, 200, 0, 0)
    assert balances(accrued)[(0, 1)] == (200, 0, 0, 0, 0, 0, 0)
    assert accrued.native.position_lots.tolist() == [-2]
    assert (before.nav, paid.nav, accrued.nav) == pytest.approx((996.0, 996.2, 994.2))
    assert accrued.native.order_execution.original_fill_count == 2


def test_w01_late_historical_entitlement_matches_actual_two_contracts():
    result = run(carry_round_trip(late_entitlement=True), family="spot_perp_cash_carry")
    assert balances(result)[(0, 0)] == (99_200, 0, 0, 0, 0, 0, 0)
    assert result.native.order_execution.original_fill_count == 4
    payment = next(row for row in result.native.carry_trace.reshape(-1, 9).tolist() if row[0] == 20_012)
    assert payment[5:8] == [-2, 20, 10]


def test_w01_flat_market_inventory_does_not_erase_debt_before_repayment():
    result = run(carry_round_trip(financed=True, as_of=33))
    assert result.native.position_lots.tolist() == [0]
    assert balances(result).get((0, 1), (0,) * 7) == (0,) * 7
    assert balances(result)[(0, 0)] == (109_200, 0, 0, 10_000, 200, 0, 0)
    assert result.nav == pytest.approx(990.0, abs=1e-10)


@pytest.mark.parametrize("identifier,as_of,nav,cash,claim", CALENDAR_PILOTS,
    ids=[row[0] for row in CALENDAR_PILOTS])
def test_w02_dated_expiry_claim_payment_preserves_far_leg(identifier, as_of, nav, cash, claim):
    result = run(calendar_expiry(as_of=as_of))
    assert balances(result)[(0, 0)] == (cash, 0, 0, 0, 0, claim, 0)
    assert result.native.position_lots.tolist() == ([1, -1] if as_of < 23 else [0, -1])
    assert result.native.order_execution.original_fill_count == 2
    if nav is None:
        assert result.nav is None
    else:
        assert result.nav == pytest.approx(nav, abs=1e-10)


def test_w02_future_fixing_cannot_be_used_before_publication():
    first = run(calendar_expiry(as_of=22, fixing="110"))
    changed = run(calendar_expiry(as_of=22, fixing="180"))
    assert first.nav is None and changed.nav is None
    assert balances(first) == balances(changed)
    assert first.native.position_lots.tolist() == changed.native.position_lots.tolist() == [1, -1]
    assert rows(first.native.order_execution, "report_ids") == rows(changed.native.order_execution, "report_ids")


@pytest.mark.parametrize("retention", ("score", "compact", "audit"))
def test_w02_roll_closes_only_far_contract_and_opens_successor_with_new_actual_fill(retention):
    result = run(calendar_expiry(as_of=44, roll=True, retention=retention))
    assert balances(result)[(0, 0)] == (100_700, 0, 0, 0, 0, 0, 0)
    assert result.native.position_lots.tolist() == [0, 0, -1]
    assert result.native.order_execution.original_fill_count == 4
    assert result.nav == pytest.approx(1007.0, abs=1e-10)


@pytest.mark.parametrize("identifier,capacity,positions,nav", STAT_PILOTS,
    ids=[row[0] for row in STAT_PILOTS])
@pytest.mark.parametrize("retention", ("score", "compact", "audit"))
def test_w02_stat_pair_uses_activated_prefix_fit_ratio_and_actual_primary(identifier, capacity, positions, nav, retention):
    strategy = PrefixRatioPolicy()
    result = run(stat_pair(hedge_capacity=capacity, retention=retention), strategy=strategy)
    assert strategy.selected == (4, 7, 8, -2)
    assert [(at, value.symbol, value.demand_count) for at, value in strategy.commands] == [
        (8, 0, 3), (10, 1, 6)]
    assert result.native.position_lots.tolist() == list(positions)
    assert result.nav == pytest.approx(nav, abs=1e-10)
    assert result.native.order_execution.original_fill_count == 2


def test_w02_future_ratio_vintage_cannot_change_frozen_entry_decisions():
    first, changed = PrefixRatioPolicy(-9), PrefixRatioPolicy(-99)
    a = run(stat_pair(), strategy=first)
    b = run(stat_pair(), strategy=changed)
    assert first.commands == changed.commands
    assert first.decisions == changed.decisions
    assert a.native.position_lots.tolist() == b.native.position_lots.tolist() == [3, -6]
    assert a.nav == b.nav == 997.0


@pytest.mark.parametrize("identifier,cash,cancel,nav,available,reserved,quantities,fees", BASKET_PILOTS,
    ids=[row[0] for row in BASKET_PILOTS])
@pytest.mark.parametrize("retention", ("score", "compact", "audit"))
def test_w02_basket_partial_fills_share_physical_cash_and_full_leaves_reserves(
        identifier, cash, cancel, nav, available, reserved, quantities, fees, retention):
    result = run(partial_basket(cash=cash, cancel=cancel, retention=retention))
    actual = balances(result)
    assert actual[(0, 0)] == (available, reserved, 0, 0, 0, 0, 0)
    assert tuple(actual.get((0, currency), (0,) * 7)[0] for currency in (1, 2, 3)) == tuple(
        count * 100 for count in quantities)
    assert result.nav == pytest.approx(nav, abs=1e-10)
    assert result.native.order_execution.original_fill_count == (3 if quantities[2] else 2)
    output = result.native.order_execution
    assert [row["original_total"] for row in rows(output, "order_quantities")] == [6, 3, 1]
    if retention == "audit":
        assert sum(output.report_fee_counts.tolist()) == fees


def test_canceling_one_instrument_leaves_the_other_instruments_funded_remainder():
    request = partial_basket(cancel=True)
    orders = request.order_bundle
    cancel_a, cancel_b = orders.scheduled_commands[-2:]
    assert (cancel_a.command.order_id, cancel_b.command.order_id) == (100_000, 200_000)
    only_a = replace(request, order_bundle=replace(orders, scheduled_commands=orders.scheduled_commands[:-1]))
    result = run(only_a)
    # A's two leaves each reserve 10 plus 1% fee. B's one 20 lot stays funded.
    assert balances(result)[(0, 0)] == (4_900, 2_020, 0, 0, 0, 0, 0)
    assert balances(result)[(0, 1)][0] == 400
    assert balances(result)[(0, 2)][0] == 200
    assert result.native.order_execution.original_fill_count == 2
    assert sum(result.native.order_execution.report_fee_counts.tolist()) == 80
    assert result.nav == pytest.approx(149.2, abs=1e-10)


@pytest.mark.parametrize("missing,stale", ((True, False), (False, True)))
def test_w02_missing_or_stale_constituent_never_fabricates_third_fill(missing, stale):
    result = run(partial_basket(cash=30_000, missing=missing, stale=stale))
    assert balances(result)[(0, 0)] == (14_850, 7_070, 0, 0, 0, 0, 0)
    assert balances(result).get((0, 3), (0,) * 7)[0] == 0
    assert result.native.order_execution.original_fill_count == 2
    assert result.nav == pytest.approx(299.2, abs=1e-10)


def test_fixture_registry_claims_are_explicitly_synthetic_and_not_observed():
    assert PILOT_SCOPE == "SYNTHETIC_GENERIC_POLICY_PILOT_NOT_OBSERVED_OR_PRIVATE_ALPHA"
