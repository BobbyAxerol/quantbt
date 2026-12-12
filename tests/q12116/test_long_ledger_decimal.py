"""Independent linear-account ledger under repeated charges and reversals."""

from decimal import Decimal as D

import pandas as pd
import pytest

from quantbt import (
    IntrabarIntentTape,
    OrderCommand,
    OrderSide,
    OrderType,
    QuantBTEndpoint as Q,
)
from .test_chronological_decimal_matching import RUNTIMES
from .test_intrabar_literal_dual_touch import SYMBOL

RATE = D(1) / 16384
BIG = 2**40
N = 2048


def market(n, price=1.0):
    index = pd.date_range("2026-01-01", periods=n, freq="h", tz="UTC").as_unit("ns")
    return pd.DataFrame(
        {
            **{k: price for k in ("open", "high", "low", "close")},
            "volume": float(4 * BIG),
        },
        index=index,
    )


def event(runtime, frame, sizes, split=False, **opts):
    backend, clock = runtime
    opens = tuple(map(int, frame.index.asi8 - 3_600_000_000_000))
    cap = opts.pop("capacity", None)
    endpoint = Q.event_driven_chronological(
        chronology=clock(opens, "OHLC", fill_capacity=cap),
        backend=backend,
        input_mode="orders",
        profile="audit",
        **opts,
    )
    orders = [
        OrderCommand(
            timestamp=t,
            order_id=f"o{i}",
            symbol=SYMBOL,
            side=OrderSide.BUY if q > 0 else OrderSide.SELL,
            order_type=OrderType.MARKET,
            qty=float(abs(q)),
        )
        for i, (t, q) in enumerate(zip(frame.index[1:], sizes, strict=True))
        if q
    ]
    if split:
        from dataclasses import replace

        orders = [
            replace(cmd, order_id=cmd.order_id + suffix, qty=cmd.qty / 2)
            for cmd in orders
            for suffix in ("a", "b")
        ]
    return endpoint.simulate(data=frame, order_commands=orders, symbols=[SYMBOL])


def bracket(runtime, frame, sizes, **opts):
    intent = IntrabarIntentTape.from_arrays(
        entry_side=[
            (1 if q > 0 else -1) if i % 2 == 0 else 0 for i, q in enumerate(sizes)
        ]
        + [0],
        entry_size=[abs(q) if i % 2 == 0 else 0 for i, q in enumerate(sizes)] + [0],
        technical_exit=[bool(i % 2) for i in range(len(sizes))] + [False],
    )
    endpoint = Q.intrabar_bracket_chronological(
        backend=runtime, path="OHLC", close_on_last_bar=False, **opts
    )
    return endpoint.simulate(data=frame, intent=intent, symbols=[SYMBOL])


@pytest.mark.parametrize("runtime", (*RUNTIMES, "reference", "numba", "rust"))
@pytest.mark.parametrize("surplus", [False, True])
def test_invisible_debits_decide_last_admission(runtime, surplus):
    # 2048 charges at a quarter ULP add up to 512 ULP of capital.
    # Each posting and the terminal order are binary-exact.
    cash = D(BIG) * (1 + RATE) + D(1 if not surplus else 2) / 16
    sizes = [1, -1, -1, 1] * (N // 4) + [BIG]
    run = bracket if isinstance(runtime, str) else event
    out = run(
        runtime,
        market(len(sizes) + 1),
        sizes,
        initial_capital=float(cash),
        qty_step=1.0,
        leverage=1.0,
        fee_rate=float(RATE),
        maintenance_ratio=0.0,
        use_funding=False,
        slippage_bps=0.0,
    )
    assert len(out.fills) == N + int(surplus)
    position = 0
    for i, q in enumerate(sizes, 1):
        qty = q if i <= N or surplus else 0
        fee = abs(qty) * RATE
        cash -= fee
        position += qty
        assert out.equity.iloc[i] == float(cash), i
        assert out.positions.iloc[i, 0] == position
        assert out.fees.iloc[i] == float(fee)


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("split", [True, False])
def test_reversal_book_against_cash_and_mark(runtime, split):
    # Self-financing replication: buy/sell the signed underlying in cash and
    # add inventory at the current mark. No use of engine PnL or basis fields.
    from random import Random

    from quantbt import ChronologicalOHLCV1

    at_open = runtime[1] is ChronologicalOHLCV1
    rng = Random(731)
    n = 1201
    prices = [D(64) + D(rng.randrange(-8, 9)) / 8 for _ in range(n)]
    frame = market(n, [float(p) for p in prices])
    rates = [
        D(rng.choice([-1, 1, 2])) / 32768 if i and i % 8 == 0 else D(0)
        for i in range(n)
    ]
    expected = []
    cash = D("100000.00")
    held = 0
    sizes = []
    trades = []
    for i in range(1, n):
        target = 0 if i == n - 1 else held if rates[i] else (-2 if held > 0 else 2)
        q = target - held
        sizes.append(q)
        price = prices[i]
        charge = abs(q) * price * D("0.0005")
        funding = (target if at_open else held) * price * rates[i]
        cash -= q * price + charge + funding
        held = target
        expected.append((cash + held * price, held, charge, funding))
        if q:
            count = 2 if split else 1
            trades.extend(
                [(frame.index[i], abs(q) // count, price, charge / count)] * count
            )
    out = event(
        runtime,
        frame,
        sizes,
        split=split,
        initial_capital=100000.0,
        qty_step=1.0,
        leverage=2.0,
        fee_rate=0.0005,
        maintenance_ratio=0.03,
        slippage_bps=0.0,
        use_funding=True,
        funding_rate=pd.Series(list(map(float, rates)), index=frame.index),
    )
    assert len(trades) > 1000
    for f, (t, qty, price, fee) in zip(out.fills, trades, strict=True):
        assert (f.timestamp, f.qty, f.price) == (t, qty, float(price))
        assert f.fee == pytest.approx(float(fee), abs=1e-16, rel=0)
    for i, (nav, qty, fee, funding) in enumerate(expected, 1):
        assert out.equity.iloc[i] == float(nav), i
        assert out.positions.iloc[i, 0] == qty
        assert out.fees.iloc[i] == pytest.approx(float(fee), abs=1e-16, rel=0)
        assert out.funding.iloc[i] == float(funding)
    assert out.equity.iloc[-1] == float(cash)
    assert sum(out.funding != 0) == 150 - int(at_open)


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", [1, -1])
def test_liquidation_slices_never_forgive_a_fee(runtime, side):
    from random import Random
    from quantbt import AccountConfig, LiquidationCloseoutV2
    from quantbt.core.candle_capacity import CandleFillCapacityV1

    rng = Random(14 + side)
    held = 128
    clips = []
    while held:
        clip = min(held, rng.randrange(1, 6))
        clips.append(clip)
        held -= clip
    mark = 100 - 5 * side
    frame = market(2 + len(clips), [100.0, 100.0] + [float(mark)] * len(clips))
    capacity = CandleFillCapacityV1(tuple((float(q),) for q in [0, 128, *clips]))
    account = AccountConfig(
        900.0,
        leverage=16.0,
        maintenance_ratio=1 / 32,
        liquidation_execution=LiquidationCloseoutV2(additional_fee_rate=0.001),
    )
    out = event(
        runtime,
        frame,
        [128 * side] + [0] * len(clips),
        capacity=capacity,
        account=account,
        fee_rate=0.0005,
        slippage_bps=0.0,
        use_funding=False,
        qty_step=1.0,
    )
    assert out.liquidated and out.liquidation_bar == len(frame) - 1
    cash = D(900) - 128 * 100 * D("0.0005")
    # Audit both the ideal tariff and the actual binary64 posting contract.
    # Each tariff component is rounded once, then the fill is charged once.
    from math import ulp

    def posting(q, px, rate):
        return float(D(q * px) * D.from_float(rate))

    posted = D(900) - D.from_float(posting(128, 100, 0.0005))
    assert out.equity.iloc[1] == float(cash)
    cash -= 128 * 5
    posted -= 128 * 5
    held = 128
    for i, (f, q) in enumerate(zip(out.fills[1:], clips, strict=True), 2):
        fee = q * mark * D("0.0015")
        cash -= fee
        held -= q
        assert (f.timestamp, f.qty, f.price) == (frame.index[i], q, mark)
        charged = posting(q, mark, 0.0005) + posting(q, mark, 0.001)
        assert f.fee == charged == out.fees.iloc[i]
        assert abs(charged - float(fee)) <= ulp(float(fee))
        posted -= D.from_float(charged)
        assert out.equity.iloc[i] == float(posted), i
        assert abs(out.equity.iloc[i] - float(cash)) <= ulp(float(cash)), i
        assert out.positions.iloc[i, 0] == held * side


@pytest.mark.parametrize("seed", [13, 41, 97])
@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("gap", [-1, 0, 1])
def test_repeated_random_cold_cuts_keep_reserved_cash(seed, side, gap):
    from contextlib import ExitStack
    from hashlib import sha256
    from random import Random
    from .test_shared_capital_pressure import PAGES, Stream, rows, scenario, wallets

    rng = Random(seed)
    cash = (210 if side == 1 else 211) + gap
    depth = rng.randint(1, 5)
    plan = scenario(side, cash, depth=depth)
    req = plan.financial_request
    warm = plan.simulate()
    cuts = 0
    with ExitStack() as stack:
        session = stack.enter_context(Stream(req))
        step = 0
        while (view := session.advance_orders()) is not None:
            step += 1
            session.submit_orders(())
            if rng.random() < 0.5:
                continue
            payload = f"{seed}/{step}/{view.received_at}".encode()
            packet = session.checkpoint(
                caller_schema="round15.decimal", caller_state=payload
            )
            stack.close()
            cold, restored = Stream.restore(
                req,
                packet,
                expected_sha256=sha256(packet).hexdigest(),
                caller_schema="round15.decimal",
            )
            session = stack.enter_context(cold)
            assert restored == payload
            cuts += 1
        result = session.result(finalize=True)
    assert cuts >= 2
    after = plan.reconcile(result, expected_plan_identity=plan.identity)
    assert after.receipts == warm.receipts and after.funding == warm.funding
    for page in PAGES:
        assert rows(after, page) == rows(warm, page)
    # Independent expected admission, cash by time and execution fees.
    qty = 10 if gap >= 0 else 8
    closed = depth if gap >= 0 or side < 0 else 0
    px = 100 - 20 * side
    fee = (D(closed * px) / 100).to_integral_value()
    changes = {6: -3, 12: 3 - qty, 16: -qty}
    if closed:
        changes[22] = -20 * closed - fee
    buckets = {"Available": D(cash), "Reserved": D(0)}
    actual = {}
    for row in rows(after, "account.cash_postings"):
        key = row["bucket"]
        assert row["before_count"] == buckets[key]
        at = row["economic_at"]
        actual[at] = actual.get(at, D(0)) + row["after_count"] - buckets[key]
        buckets[key] = D(row["after_count"])
        assert buckets[key] >= 0
    assert {k: v for k, v in actual.items() if v} == changes
    wallet = D(cash) + sum(changes.values())
    assert wallets(after) == {(0, 1): (wallet, 0)}
    assert after.physical.nav == wallet - 20 * (qty - closed)
    assert sum(after.received_lots(25).values()) == side * (qty - closed)
