from dataclasses import replace

import numpy as np
import pytest

from quantbt.core.financial_replay import FinancialInstrument, FinancialOperation, FinancialReplayRequest, FinancialCurrency, FinancialPrice, FinancialOpeningReservation, run_financial_replay


def frame():
    return FinancialPrice(1.0, 0, 0, maximum_age_ns=1000)


def request(operations=(), **options):
    result = FinancialReplayRequest((0,), (FinancialCurrency("0.01"), FinancialCurrency("0.001")), tuple(operations), 100, 0,
        (frame(), replace(frame(), value=100.0)), opening_balances=((0, 0, (100000, 0, 0, 0, 0, 0, 0)),), retention="audit")
    return replace(result, **options)


@pytest.mark.parametrize("lots,mark,expected", [(1, 10.0, 999.0), (-1, 10.0, 999.0), (1, 0.0, 989.0), (-1, 0.0, 1009.0)])
def test_premium_notional_is_value_not_income_and_zero_mark_is_valid(lots, mark, expected):
    fill = FinancialOperation(1, 1, "position_fill", (0, 0, lots), 1, 1, price="10", fees=((0, 100, 1),))
    result = run_financial_replay(request([fill], instruments=(FinancialInstrument(0, "1", product="premium", price_domain="nonnegative"),),
        marks=(replace(frame(), value=mark),)))
    assert result.nav == pytest.approx(expected, abs=1e-9)
    assert result.position_lots.tolist() == [lots]
    assert result.position_posting_lots.tolist() == [0, lots]


def test_subquantum_binary_pricing_pnl_rounds_at_declared_currency_boundary():
    operations = (FinancialOperation(1, 1, "position_fill", (0, 0, 1), 1, 1, price="0.000000000000000001"),
                  FinancialOperation(2, 2, "position_fill", (0, 0, -1), 2, 2, price="0.000000000000000002"))
    result = run_financial_replay(request(operations, instruments=(FinancialInstrument(0, "1"),), marks=(frame(),)))
    assert result.nav == 1000.0
    assert result.position_lots.tolist() == [0]


def test_source_alias_revisions_do_not_reapply_an_observed_fill():
    first = FinancialOperation(1, 11, "spot_fill", (0, 1, 0, 1000), 1, 1, price="100")
    alias = replace(first, operation_id=2, revision=1, available_at=2)
    with pytest.raises(ValueError, match="DuplicateConflict") as failure:
        run_financial_replay(request([first, alias]))
    assert failure.value.quantbt_financial_partial.last_committed_operation == 1
    assert failure.value.quantbt_financial_partial.balance_counts.reshape(-1, 7)[0, 0] == 90000


def test_linked_same_source_revision_changes_price_once_and_keeps_original_trace():
    first = FinancialOperation(1, 11, "spot_fill", (0, 1, 0, 1000), 1, 1, price="100")
    replacement = replace(first, revision=1, available_at=2, price="120")
    correction = FinancialOperation(2, 11, "correction", (1,), 2, 2, revision=1, replacement=replacement)
    result = run_financial_replay(request([first, correction]))
    assert result.balance_counts.reshape(-1, 7)[0, 0] == 88000
    rows = result.posting_metadata.reshape(-1, 7)
    assert set(rows[:, 0]) == {1, 2}
    np.testing.assert_array_equal(result.posting_counts[:2], [100000, 90000])


@pytest.mark.parametrize("field,values", [("lots", (2**53,)), ("basis", (-1.0, float("nan")))])
def test_invalid_opening_position_is_rejected_before_financial_work(field, values):
    for value in values:
        opening = (0, 0, value if field == "lots" else 1, value if field == "basis" else 100.0, 0)
        with pytest.raises(ValueError, match="opening position"):
            run_financial_replay(request(instruments=(FinancialInstrument(0, "1"),), opening_positions=(opening,), marks=(frame(),)))


def test_unconsumed_operation_price_is_not_silently_accepted():
    row = FinancialOperation(1, 1, "fee", (0,), 1, 1, price="100")
    with pytest.raises(ValueError, match="price is not consumed"):
        run_financial_replay(request([row]))


def test_financial_opening_reservation_restores_real_resources_not_extra_nav():
    fill = FinancialOperation(1, 1, "spot_fill", (0, 1, 0, 1000), 1, 1, price="100", reservation_id=7, resources=((0, 10000),))
    result = run_financial_replay(request([fill], admission="model_proposal",
        opening_balances=((0, 0, (80000, 20000, 0, 0, 0, 0, 0)),),
        opening_reservations=(FinancialOpeningReservation(7, 0, 3, 4, ((0, 20000),)),)))
    assert result.nav == 1000.0
    assert result.balance_counts.reshape(-1, 7)[0].tolist() == [80000, 10000, 0, 0, 0, 0, 0]
    assert result.reservation_metadata.tolist() == [7, 0, 3, 4]
    assert result.reservation_resources.tolist() == [7, 0, 10000]
    with pytest.raises(ValueError):
        result.reservation_resources.setflags(write=True)


@pytest.mark.parametrize("rounding,expected_cash", [("floor", 99999), ("ceiling", 100001)])
@pytest.mark.parametrize("product", ["spot", "premium"])
def test_rounding_applies_to_signed_native_cash_posting_not_negated_gross_cost(rounding, expected_cash, product):
    if product == "spot":
        operations = [FinancialOperation(1, 1, "spot_fill", (0, 1, 0, 1000), 1, 1, price="0.015"),
                      FinancialOperation(2, 2, "spot_fill", (0, 1, 0, -1000), 2, 2, price="0.015")]
        options = {}
    else:
        operations = [FinancialOperation(1, 1, "position_fill", (0, 0, 1), 1, 1, price="0.015"),
                      FinancialOperation(2, 2, "position_fill", (0, 0, -1), 2, 2, price="0.015")]
        options = {"instruments": (FinancialInstrument(0, "1", product="premium", price_domain="nonnegative"),), "marks": (frame(),)}
    result = run_financial_replay(request(operations, currencies=(FinancialCurrency("0.01", rounding), FinancialCurrency("0.001")), **options))
    assert result.balance_counts.reshape(-1, 7)[0, 0] == expected_cash


def test_currency_liquidity_queries_do_not_clamp_cash_or_invent_withdrawal_capacity():
    fee = FinancialOperation(1, 1, "fee", (0,), 1, 1, fees=((0, 200000, 99),))
    result = run_financial_replay(request([fee]))
    assert result.nav == -1000.0
    assert result.balance_counts.reshape(-1, 7)[0, 0] == -100000
    assert result.liquidity_counts.reshape(-1, 5)[0].tolist() == [-100000, 0, 0, 0, 0]
    assert "UNAVAILABLE" in result.withdrawable_status
    assert "UNAVAILABLE" in result.available_margin_status
    assert result.risk_discrepancies
