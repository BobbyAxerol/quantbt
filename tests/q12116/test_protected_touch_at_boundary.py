"""Exact touch, adverse gap and price paths after a protective exit."""

from dataclasses import replace

import numpy as np
import pytest

from quantbt import (
    IntrabarIntentTape,
    OrderAction,
    OrderSide,
    OrderType,
    QuantBTEndpoint,
    TimeInForce,
)
from quantbt.core.intrabar_reference import IntrabarLevelMode
from tests.q12116 import test_minute_protection_gap_competition as m
from tests.q12116.test_oma_bar1m_suffix_protection import protection_request
from tests.q12116.test_r3_b_chronology import _command, _commands, _market, _run
from tests.q12116.test_resolution_chronology import (
    COSTS,
    RUNTIMES,
    SYMBOL,
    reduced,
    tape,
)


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("sign", [-1, 1])
@pytest.mark.parametrize("budget", [3, 4])
def test_prior_ioc_keeps_stop_after_failed_fok_replacement(
    backend, version, sign, budget
):
    gap = 100 - sign * 10
    data = _market(*[(v,) * 4 for v in (100, 100, 100, gap, gap)])
    buy, sell = OrderSide.BUY, OrderSide.SELL
    opening, closing = (buy, sell) if sign == 1 else (sell, buy)
    protect = dict(side=closing, qty=3.0, reduce_only=True, oco_group_id="pair")
    cmds = [
        _command(data, 1, "in", side=opening, qty=3.0),
        _command(data, 1, "tp", kind=OrderType.LIMIT, price=100 + sign * 10, **protect),
        _command(
            data,
            1,
            "sl",
            kind=OrderType.STOP_MARKET,
            trigger_price=100 - sign * 5,
            **protect,
        ),
        _command(
            data,
            2,
            "trim",
            side=closing,
            qty=1.0,
            reduce_only=True,
            tif=TimeInForce.IOC,
        ),
        _command(
            data,
            2,
            "swap",
            action=OrderAction.REPLACE,
            target_order_id="tp",
            tif=TimeInForce.FOK,
            **protect,
        ),
    ]
    out = _run(data, cmds, version, backend, capacity=(0, 3, budget, 3, 3), fee=1 / 128)
    assert [(r.order_id, r.qty, r.price) for r in out.fills] == [
        ("in", 3, 100),
        ("trim", 1, 100),
        ("sl", 2, gap),
    ]
    assert not _commands(out)["working_qty"].any()
    fees = (400 + 2 * gap) / 128
    assert out.fees.sum() == fees
    assert out.positions.iloc[-1, 0] == 0
    assert out.equity.iloc[-1] == 980 - fees


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("sign", [-1, 1])
def test_reversal_stop_at_open_ignores_both_later_extremes(runtime, path, sign):
    mode = IntrabarLevelMode.PRICE_DISTANCE
    for last in ((106, 107, 105, 106), (106, 118, 93, 106)):
        frame = reduced(tape(((100, 110), (110, 109, 110), (110, 102), last), sign), 60)
        intent = IntrabarIntentTape.from_arrays(
            entry_side=[sign, 0, -sign, 0, 0],
            entry_size=[4, 0, 2, 0, 0],
            trailing_value=[np.nan, 5, np.nan, 4, np.nan],
            level_mode=mode,
        )
        out = QuantBTEndpoint.intrabar_bracket_chronological(
            path=path,
            backend=runtime,
            level_mode=mode,
            tick_size=1.0,
            qty_step=1.0,
            maintenance_ratio=0.0,
            slippage_bps=0.0,
            **dict(COSTS, fee_rate=1 / 256),
        ).simulate(data=frame, symbols=[SYMBOL], intent=intent)
        rev, stop = 100 + 10 * sign, 100 + 6 * sign
        assert [(f.side * f.qty, f.price) for f in out.fills] == [
            (4 * sign, 100),
            (-4 * sign, rev),
            (-2 * sign, rev),
            (2 * sign, stop),
        ]
        fees = (400 + 6 * rev + 2 * stop) / 256
        assert out.fees.sum() == fees
        assert out.equity.iloc[-1] == 1048 - fees


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("depth", [1, 2])
def test_armed_limit_recovers_to_exact_tick_then_recedes(feedback, path, depth):
    market = m.cor12_market(path)
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    bars[0]["payload"].update(open="88", high="92", low="84", close="84", volume="3")
    bars[1]["payload"].update(
        open="82", high="85", low="81", close="82", volume=str(depth)
    )
    market = replace(
        market, execution_minutes=m.bundle("touch-and-recede", (bars,), assets=m.ASSETS)
    )
    req = protection_request(activation="full_fill", lots=3, stop_limit_distance=3)
    prepared = m.prepare_bar1m_close(req, market, feedback_policy=feedback)
    with m.Bar1MCloseStreamV1(prepared, horizon=m.C3 + 19) as warm:
        warm.drain(m.TimedActor())
        snap = warm.checkpoint(caller_schema=m.CALLER, caller_state=b"touch")
        warm.append(m.END, expected_generation=0)
        warm.drain(m.TimedActor())
        direct = warm.result(finalize=True)
    packet = m.Bar1MCloseCheckpointV1.from_manifest(snap.manifest(), snap.packet)
    cold, tag = m.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=m.CALLER
    )
    with cold:
        assert tag == b"touch"
        cold.append(m.END, expected_generation=0)
        cold.drain(m.TimedActor())
        restored = cold.result(finalize=True)
    assert m.facts(direct) == m.facts(restored)
    for out in (direct, restored):
        assert [
            (
                f["order_id"],
                f["fill_price_ticks"],
                f["side"] * f["fill_delta_lots"],
                f["received_at"],
            )
            for f in m.fills(out)
        ] == [(100, 88, 3, m.C3 + 20), (101, 85, -depth, m.C4 + 20)]
        assert sum(m.balances(out)[0, 0][:3]) == 19736 + 85 * depth
        assert sum(m.balances(out)[0, 1][:3]) == 3 - depth
        assert out.nav == 20036 - 15 * depth
