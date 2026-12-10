"""Literal P04 admission, per-level fees and rollback through the public depth route."""

from dataclasses import replace

import numpy as np
import pytest

from quantbt.core.financial_replay import FinancialCurrency
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances, orders
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request, run
from tests.q12116.test_oma_bar1m_modeled_suffix import ZERO


def decimal_depth_request(scheduled):
    asks = book_event(1, 1, levels=((-1, 100, 2), (-1, 101, 3), (-1, 102, 4)))
    value = request((asks,), scheduled, balances=2_000_000, feedback_latency=3)
    instrument, = value.order_bundle.instruments
    fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="0.001", minimum_count=0)
    return replace(
        value, currencies=(FinancialCurrency("0.001"), FinancialCurrency("1")),
        order_bundle=replace(value.order_bundle, instruments=(replace(instrument, taker_fees=(fee,)),)),
    )


def assert_depth_account(result, *, quote, base, fee_counts, consumed):
    output = result.native.order_execution
    assert output.report_fee_counts.tolist() == fee_counts
    assert not np.any(output.reserve_counts)
    assert balances(result)[(0, 0)] == (quote, *ZERO[1:])
    assert balances(result).get((0, 1), ZERO) == (base, *ZERO[1:])
    counters = dict(zip(output.liquidity.counter_names, output.liquidity.counters, strict=True))
    assert counters["lots_consumed"] == consumed


@pytest.mark.parametrize("tif,lots,expected_fills,quote,base,fee_counts,remainder", (
    ("fok", 4, [(10, 100, 2), (10, 101, 2)], 1_597_598, 4, [200, 202], 0),
    ("ioc", 6, [(10, 100, 2), (10, 101, 3)], 1_496_497, 5, [200, 303], 1),
    ("fok", 6, [], 2_000_000, 0, [], 6),
), ids=("buy4-fee-0.402", "ioc6-cancels-1", "fok6-preserves-depth"))
def test_mac_p04_multilevel_exact_cash_fee_and_terminal_remainder(
    tif, lots, expected_fills, quote, base, fee_counts, remainder,
):
    command = place(10, 2, lots=lots, price=101, tif=tif)
    result = run(decimal_depth_request((command,)))
    assert fills(result) == expected_fills
    assert_depth_account(result, quote=quote, base=base, fee_counts=fee_counts, consumed=base)
    order, = orders(result)
    assert (order["filled"], order["working"], order["terminal_remainder"]) == (base, 0, remainder)
    if tif == "fok" and remainder:
        assert "FOK_INSUFFICIENT_ELIGIBLE_QUANTITY" in result.native.order_execution.report_reasons
        follow_up = place(11, 4, lots=5, price=101, tif="fok")
        continued = run(decimal_depth_request((command, follow_up)))
        assert fills(continued) == [(11, 100, 2), (11, 101, 3)]
        assert_depth_account(continued, quote=1_496_497, base=5, fee_counts=[200, 303], consumed=5)
