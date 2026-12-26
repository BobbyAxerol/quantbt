"""BAR1M cash spot, distinct maker/taker fees across a partial GTC and its exits."""
from dataclasses import replace

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances
from tests.q12116.test_p0_bar1m_split_activation import _case, _Reader, endpoint, fill_prices


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ("OHLC", "OLHC"))
@pytest.mark.parametrize("rate,charge", [("0.00001", 3), ("-0.00001", -3), ("0", 3)])
def test_minimum_uses_taker_rate_sign_even_when_raw_rounds_to_zero(feedback, path, rate, charge):
    request, market = _case(path, 0)
    orders = request.financial.order_bundle
    instrument, = orders.instruments
    taker = OrderExecutionFee(currency=0, basis="quote_notional", rate=rate, minimum_count=3)
    maker = replace(taker, rate="0", minimum_count=17)
    instrument = replace(instrument, maker_fees=(maker,), taker_fees=(taker,))
    request = replace(request, financial=replace(
        request.financial, order_bundle=replace(orders, instruments=(instrument,))))
    reader = _Reader()
    result = endpoint().simulate(financial_request=request, market_inputs=market,
                                 strategy=reader, feedback_policy=feedback)
    exits = [(-1, 106, 4), (-1, 91, 3)] if path == "OHLC" else [(-1, 91, 7)]
    expected = [(1, 95, 4), (1, 95, 6), *exits]
    assert fill_prices(result) == expected
    fees = result.financial_audit_page("account.fees", 0)["rows"]
    assert [row["count"] for row in fees] == [charge] * len(expected)
    # Even the remaining six lots filled on the next minute pay the taker fee.
    cash = 20_000 - sum(side * price * lots + charge for side, price, lots in expected)
    assert balances(result)[(0, 0)][:3] == (cash, 0, 0)
    assert reader.views[0][-1] == 20_000 - 4 * 95 - charge
    assert reader.views[-1][-1] == cash
