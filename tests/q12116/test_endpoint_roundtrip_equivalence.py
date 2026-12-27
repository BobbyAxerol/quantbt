"""One precommitted round trip. Only compare fills where clocks and liquidity agree."""

from dataclasses import replace

import pandas as pd
import pytest

from quantbt import (
    ChronologicalOHLCV1 as V4,
    CloseIngressOHLCV1 as V5,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint as Q,
)
from quantbt.core.order_execution import OrderExecutionFee, FEEDBACK_POLICIES
from tests.algorithms_q12110.test_q12110_public import reports
from tests.contracts.test_oma_minute_resolution import START, MINUTE, bundle, row, tapes
from tests.q12116.test_oma_bar1m_multi_close import (
    financial_request,
    inputs,
    place,
    endpoint,
    balances,
    fill_facts,
    C2,
    C3,
    C4,
    ASSETS,
)

IDX = pd.date_range(
    pd.Timestamp(START + MINUTE, tz="UTC"), periods=4, freq="min"
).as_unit("ns")
OPENS = tuple(map(int, IDX.asi8 - MINUTE))
CONFIG = dict(
    initial_capital=20000.0,
    leverage=1.0,
    fee_rate=0.01,
    slippage_bps=0.0,
    use_funding=False,
)


def spot(end, lots, policy, volume, sell_limit=70):
    base = financial_request()
    f = base.financial
    b = f.order_bundle
    fees = (
        OrderExecutionFee(
            currency=0, basis="quote_notional", rate="0.01", minimum_count=0
        ),
    )
    inst = replace(b.instruments[0], maker_fees=fees, taker_fees=fees)
    req = replace(
        base,
        financial=replace(
            f,
            order_bundle=replace(
                b,
                instruments=(inst,),
                decision_times=(C2 - 1, C3 + 19, C3 + 21, C4 + 19),
            ),
        ),
    )
    parent, _, _ = tapes(2)
    parent["payload"].update(
        open="100", high="100", low="100", close="100", volume="100"
    )
    rows = [
        row("ex", START + C2, START + C3, START + C4, price="100", volume=str(volume)),
        row(
            "ex",
            START + C3,
            START + C4,
            START + C4 + 1,
            price=str(end),
            volume="50",
            index=1,
        ),
    ]
    data = replace(
        inputs(),
        parent_source=bundle("parent", ([parent],)),
        execution_minutes=bundle("ex", (rows,), assets=ASSETS),
    )
    known = {}

    class Actor:
        def on_order_event(self, c):
            known[c.received_at] = (
                c.known_balance_count(0, 0),
                c.known_balance_count(0, 1),
            )
            if c.received_at == C2:
                assert c.parent_bar_close("ETH").selected.value == 100
                c.submit(place(30, 0, price=100, lots=lots).command)
            if c.received_at == C3 + 21 and known[c.received_at][1]:
                c.submit(
                    place(
                        31, 0, side=-1, price=sell_limit, lots=known[c.received_at][1]
                    ).command
                )

    out = endpoint().simulate(
        financial_request=req,
        market_inputs=data,
        strategy=Actor(),
        feedback_policy=policy,
    )
    return out, known


@pytest.mark.parametrize("end", [80, 100, 120])
@pytest.mark.parametrize("lots", [5, 10])
@pytest.mark.parametrize("policy", FEEDBACK_POLICIES)
def test_closed_round_trip(end, lots, policy):
    prices = [100, 100, 100, end]
    frame = pd.DataFrame(
        {k: prices for k in ("open", "high", "low", "close")}, index=IDX
    ).assign(volume=50.0)
    target = pd.DataFrame({"ETH": [0.0, 0.0, float(lots), 0.0]}, index=IDX)
    buy_fee = lots
    sell_fee = end * lots // 100
    final = 20000 + lots * (end - 100) - buy_fee - sell_fee

    def verify(out):
        assert list(out.equity) == pytest.approx([20000, 20000, 20000 - buy_fee, final])
        assert list(out.positions.values.ravel()) == [0, 0, lots, 0]
        assert list(out.fees) == [0, 0, buy_fee, sell_fee]
        assert list(out.margin.initial_margin) == [0, 0, 100 * lots, 0]

    # The native portfolio reports target inventory, not individual fills.
    verify(
        Q.portfolio(hedge_type="target_units", **CONFIG).simulate(
            data={"ETH": frame}, positions=target
        )
    )
    for clock in (V4, V5):
        orders = [
            OrderCommand(
                IDX[i],
                symbol="ETH",
                order_id=str(i),
                order_type=OrderType.MARKET,
                side=side,
                qty=float(lots),
                reduce_only=i == 3,
            )
            for i, side in [(2, OrderSide.BUY), (3, OrderSide.SELL)]
        ]
        native = Q.native_event_lifecycle(
            execution_contract=clock(OPENS, "OLHC"),
            native_backend="rust",
            report_level="audit",
            **CONFIG,
        )
        out = native.simulate(data={"ETH": frame}, order_commands=orders)
        verify(out)
        assert [(f.timestamp, f.signed_qty, f.price, f.fee) for f in out.fills] == [
            (IDX[2], lots, 100, buy_fee),
            (IDX[3], -lots, end, sell_fee),
        ]
    # Spot GTC limits cross only at minute closes. Reserve reduces the
    # client's free balance before the actual trade becomes visible.
    out, known = spot(end, lots, policy, 50)
    assert fill_facts(out) == [
        (30, C3, C3, C3 + 20, 100, lots),
        (31, C4, C4, C4 + 20, end, lots),
    ]
    assert list(out.native.order_execution.report_fee_counts) == [buy_fee, sell_fee]
    after_reserve = 20000 - 100 * lots - buy_fee
    assert known[C3 + 19] == (after_reserve, 0)
    assert known[C3 + 20] == (after_reserve, lots)
    assert known[C4 + 19] == (after_reserve, 0)
    assert known[C4 + 20] == (final, 0)
    assert balances(out) == {(0, 0): (final, 0, 0, 0, 0, 0, 0), (0, 1): (0,) * 7}
    assert out.nav == final


@pytest.mark.parametrize("policy", FEEDBACK_POLICIES)
def test_partial_spot_can_sell_only_received_inventory(policy):
    # 120 leaves the residual buy limit at 100 resting.
    out, known = spot(120, 10, policy, 5, sell_limit=101)
    assert known[C3 + 19][1] == 0
    assert known[C3 + 20][1] == 5
    assert fill_facts(out) == [
        (30, C3, C3, C3 + 20, 100, 5),
        (31, C4, C4, C4 + 20, 120, 5),
    ]
    assert out.nav == 20089
    assert balances(out) == {(0, 0): (19584, 505, 0, 0, 0, 0, 0), (0, 1): (0,) * 7}
    assert list(out.native.order_execution.report_fee_counts) == [5, 6]


@pytest.mark.parametrize("policy", FEEDBACK_POLICIES)
@pytest.mark.parametrize("limit", [70, 100])
def test_partial_spot_crossing_own_bid_blocks_round_trip(policy, limit):
    out, known = spot(120, 10, policy, 5, sell_limit=limit)
    assert fill_facts(out) == [(30, C3, C3, C3 + 20, 100, 5)]
    terminal = reports(out)[-1]
    assert (
        terminal["order_id"],
        terminal["reason"],
        terminal["terminal_unfilled_count"],
    ) == (31, "STP_CANCEL_TAKER", 5)
    assert list(out.native.order_execution.report_fee_counts) == [5]
    assert known[C4 + 19] == (18990, 0)
    assert known[C4 + 20] == (18990, 5)
    assert balances(out) == {
        (0, 0): (18990, 505, 0, 0, 0, 0, 0),
        (0, 1): (5, 0, 0, 0, 0, 0, 0),
    }
    # The fixture's valuation FX is 100. The execution price is not an FX update.
    assert out.nav == 19995
