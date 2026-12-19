"""An activated TP can commit more lots when the parent fills again."""

from dataclasses import replace

import pytest

from quantbt.contracts.contingent import QuantitySpecV1

from tests.q12116 import test_minute_protection_gap_competition as m
from tests.q12116.test_oma_bar1m_suffix_protection import protection_request


def _market(path, high, low, depth):
    data = m.cor12_market(path)
    bars = [r.to_dict() for r in data.execution_minutes.rows]
    bars[0]["payload"].update(open="92", high="93", low="91", close="92", volume="2")
    bars[1]["payload"].update(
        open="100", high=str(high), low=str(low), close="96", volume=str(depth)
    )
    return replace(
        data, execution_minutes=m.bundle("two-slice-reversal", (bars,), assets=m.ASSETS)
    )


def _expected(activation, path, high, low, divisor):
    # Orders use the actual price at activation. A later slice grows the quota
    # without moving the anchor. A trigger consumes its own tick.
    first = activation == "first_fill"
    anchor = 92 if first else (2 * 92 + 4 * 95) // 6
    tp, stop = anchor + 10, anchor - 3
    early = first and path == "OHLC" and high >= tp
    profit = 2 // divisor if early and high > tp else 0
    rows = [(m.C3, 92, 2)]
    if profit:
        rows.append((m.C4, tp + 1, -profit))
    rows.append((m.C4, 95, 4))
    # A previously triggered TP now owns its cumulative share less exits.
    held = 6 // divisor - profit if early else 0
    free = 6 - profit - held
    if low <= stop and free:
        # If the low equals the trigger, the next visit is on the rebound.
        price = stop - 1 if low < stop else stop + 1
        rows.append((m.C4, price, -free))
        if held:
            # The stop fill releases the TP. Reissue only on a later tick.
            rows.append((m.C4, price + 1, -held))
        held = 0
    elif low > stop and path == "OLHC" and high >= tp:
        if high > tp:
            rows.append((m.C4, tp + 1, -(6 // divisor)))
        else:
            held = 6 // divisor
    return rows, held


def _check(out, expected, held):
    reports = m.fills(out)
    assert all((r["order_id"] == 100) == (r["side"] == 1) for r in reports)
    assert [
        (r["economic_at"], r["fill_price_ticks"], r["side"] * r["fill_delta_lots"])
        for r in reports
    ] == expected
    assert all(
        r["economic_at"] == r["available_at"] == r["received_at"] - 20 for r in reports
    )
    assert len({r["report_id"] for r in reports}) == len(expected)
    quote = 20_000 - sum(px * n for _, px, n in expected)
    base = sum(n for _, _, n in expected)
    wallets = m.balances(out)
    assert wallets[0, 0][:3] == (quote, 0, 0)
    assert wallets[0, 1][:3] == (base - held, held, 0)
    assert out.nav == quote + 100 * base


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("activation", ["first_fill", "full_fill"])
@pytest.mark.parametrize("divisor", [1, 2])
@pytest.mark.parametrize("high", [101, 102, 103])
@pytest.mark.parametrize("low", [88, 89, 90])
def test_vwap_anchor_and_cumulative_quota(
    feedback, path, activation, divisor, high, low
):
    req = protection_request(
        activation=activation,
        lots=6,
        stop_limit_distance=4,
        profit_share=QuantitySpecV1("share", 1, divisor),
    )
    data = _market(path, high, low, 10)
    out = m.endpoint().simulate(
        financial_request=req,
        market_inputs=data,
        strategy=m.TimedActor(),
        feedback_policy=feedback,
    )
    _check(out, *_expected(activation, path, high, low, divisor))


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("high", [102, 103])
@pytest.mark.parametrize("depth", [9, 10])
@pytest.mark.parametrize("cut", [m.C3 + 19, m.C3 + 20, m.C4 + 19])
def test_one_lot_short_on_reissued_stop(feedback, high, depth, cut):
    req = protection_request(
        activation="first_fill", lots=6, profit_share=QuantitySpecV1("share", 1, 2)
    )
    data = _market("OHLC", high, 88, depth)
    plan = m.prepare_bar1m_close(req, data, feedback_policy=feedback)
    with m.Bar1MCloseStreamV1(plan, horizon=cut) as warm:
        warm.drain(m.TimedActor())
        packet = warm.checkpoint(caller_schema=m.CALLER, caller_state=b"activation")
        warm.append(m.END, expected_generation=0)
        warm.drain(m.TimedActor())
        continued = warm.result(finalize=True)
    copy = m.Bar1MCloseCheckpointV1.from_manifest(packet.manifest(), packet.packet)
    restored, state = m.Bar1MCloseStreamV1.restore(
        plan, copy, expected_sha256=packet.fingerprint, caller_schema=m.CALLER
    )
    with restored:
        assert state == b"activation"
        restored.append(m.END, expected_generation=0)
        restored.drain(m.TimedActor())
        cold = restored.result(finalize=True)
    assert m.facts(continued) == m.facts(cold)
    assert (
        continued.native.modeled_bar_path_fills_v1()
        == cold.native.modeled_bar_path_fills_v1()
    )
    expected, _ = _expected("first_fill", "OHLC", high, 88, 2)
    missing = 10 - depth
    t, px, qty = expected[-1]
    expected[-1] = (t, px, qty + missing)
    _check(cold, expected, missing)
