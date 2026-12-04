from dataclasses import replace

import numpy as np
import pytest

from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOpeningTransferClaim,
    FinancialOperation, FinancialPrice, FinancialReplayRequest, run_financial_replay,
)


def price(value):
    return FinancialPrice(float(value), 0, 0, maximum_age_ns=1000)


def transfer_request(operations=(), **changes):
    request = FinancialReplayRequest((0, 1), (FinancialCurrency("0.01"),), tuple(operations), 100, 0, (price(1),),
        opening_balances=((0, 0, (10000, 0, 0, 0, 0, 0, 0)),), retention="audit")
    return replace(request, **changes)


def pending():
    return FinancialOperation(1, 1, "transfer_pending", (7, 0, 1, 0, 3000), 1, 1)


def test_source_claim_and_destination_cash_are_never_counted_twice():
    start = run_financial_replay(transfer_request([pending()], admission="model_proposal"))
    assert start.nav == 100
    assert start.account_nav.tolist() == [100.0, 0.0]
    assert start.transfer_claims.tolist() == [7, 0, 1, 0, 3000]
    assert start.balance_counts.tolist() == [7000, 0, 0, 0, 0, 3000, 0]
    credit = FinancialOperation(2, 2, "settle_transfer", (7, 1000), 2, 2)
    partial = run_financial_replay(transfer_request([pending(), credit]))
    assert partial.nav == 100
    assert partial.account_nav.tolist() == [90.0, 10.0]
    assert partial.transfer_claims.tolist() == [7, 0, 1, 0, 2000]
    returned = FinancialOperation(3, 3, "return_transfer", (7, 2000), 3, 3)
    complete = run_financial_replay(transfer_request([pending(), credit, returned]))
    assert complete.nav == 100 and complete.transfer_claims.size == 0
    assert complete.account_nav.tolist() == [90.0, 10.0]
    assert complete.capital_flows.tolist() == [2, 2, 0, 1, 0, 1000]
    assert complete.balance_counts.reshape(-1, 7)[:, 0].tolist() == [9000, 1000]


@pytest.mark.parametrize("kind,payload", [("fee", (1,)), ("settle_receivable", (0, 0, 1000))])
def test_unsettled_claim_cannot_be_spent_by_destination_or_collected_as_generic_income(kind, payload):
    attempted = FinancialOperation(2, 2, kind, payload, 2, 2, fees=((0, 1000, 2),) if kind == "fee" else ())
    with pytest.raises(ValueError) as failure:
        run_financial_replay(transfer_request([pending(), attempted], admission="model_proposal"))
    partial = failure.value.quantbt_financial_partial
    assert partial.last_committed_operation == 1
    assert partial.transfer_claims.tolist() == [7, 0, 1, 0, 3000]
    assert partial.balance_counts.tolist() == [7000, 0, 0, 0, 0, 3000, 0]


def test_explicit_financial_claim_opening_can_be_settled_partially():
    credit = FinancialOperation(1, 1, "settle_transfer", (7, 1000), 1, 1)
    result = run_financial_replay(transfer_request([credit], opening_balances=((0, 0, (7000, 0, 0, 0, 0, 3000, 0)),),
        opening_transfer_claims=(FinancialOpeningTransferClaim(7, 0, 1, 0, 3000),)))
    assert result.nav == 100
    assert result.transfer_claims.tolist() == [7, 0, 1, 0, 2000]
    with pytest.raises(ValueError):
        result.transfer_claims.setflags(write=True)


def test_transfer_overpayment_or_unknown_destination_cannot_create_assets():
    for row in (FinancialOperation(2, 2, "settle_transfer", (7, 4000), 2, 2),
                FinancialOperation(2, 2, "transfer_pending", (8, 0, 9, 0, 1000), 2, 2)):
        with pytest.raises(ValueError) as failure:
            run_financial_replay(transfer_request([pending(), row]))
        assert failure.value.quantbt_financial_partial.transfer_claims.tolist() == [7, 0, 1, 0, 3000]


@pytest.mark.parametrize("hedge,expected_delta", [(-100, 0), (-500, -400)])
def test_whole_native_value_delta_includes_receipt_asset_base_debt_and_actual_linear_hedge(hedge, expected_delta):
    def request(spot):
        return FinancialReplayRequest((0,), (FinancialCurrency("1"), FinancialCurrency("1"), FinancialCurrency("1")), (), 100, 0,
            (price(1), price(spot), price(spot)), instruments=(FinancialInstrument(0, "1"),),
            opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)), (0, 1, (0, 0, 0, 400, 0, 0, 0)), (0, 2, (500, 0, 0, 0, 0, 0, 0))),
            opening_positions=((0, 0, hedge, 100.0, 0),), marks=(price(spot),), retention="audit")
    low, center, high = [run_financial_replay(request(spot)) for spot in (99, 100, 101)]
    assert center.nav == 11000
    assert (high.nav-low.nav)/2 == expected_delta
    assert high.nav-center.nav == expected_delta
    # A haircut changes the collateral view, never economic NAV/delta.
    haircut = run_financial_replay(replace(request(100), haircuts=(1.0, 0.5, 0.2)))
    assert haircut.nav == center.nav
    assert haircut.collateral_adjusted_value != center.collateral_adjusted_value


def test_three_currency_output_fees_follow_real_received_quantities():
    operations = (
        FinancialOperation(1, 1, "spot_fill", (0, 1, 0, 200_000_000), 1, 1, price="0.5", fees=((1, 2_000_000, 1),)),
        FinancialOperation(2, 2, "spot_fill", (0, 2, 1, 594_000_000), 2, 2, price="0.333333333333333333", fees=((2, 5_940_000, 2),)),
        FinancialOperation(3, 3, "spot_fill", (0, 2, 0, -588_060_000), 3, 3, price="0.166666666666666667", fees=((0, 980_100, 3),)),
    )
    # Six decimals keep the supplied1/6 and1/3 quotes inside explicit rounding;
    # the oracle's exact rational ratio is not silently substituted into a price.
    request = FinancialReplayRequest((0,), (FinancialCurrency("0.000001"),)*3, operations, 100, 0,
        (price(1), price(0.5), price(1/6)), opening_balances=((0, 0, (100_000_000, 0, 0, 0, 0, 0, 0)),), retention="audit")
    result = run_financial_replay(request)
    assert result.nav == pytest.approx(97.0299, abs=1e-9, rel=1e-12)
    assert result.balance_counts.reshape(-1, 7)[:, 0].tolist() == [97_029_900, 0, 0]
    assert result.accepted_operations == 3 and result.capital_flows.size == 0
