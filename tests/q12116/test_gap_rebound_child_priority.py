"""When both children rest, a flat Open cannot also fill their replacement."""

from dataclasses import replace

import pytest

from tests.q12116 import test_minute_protection_gap_competition as m


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("clip", [0, 1, 4])
@pytest.mark.parametrize("low", [92, 93])
@pytest.mark.parametrize("depth", [1, 4, 10])
@pytest.mark.parametrize("rise", [0, 1])
def test_profit_commitment_precedes_later_stop_at_same_rebound(
    feedback, clip, low, depth, rise
):
    market = m.cor12_market("OHLC")
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    # TP has a four-lot entitlement. The dip can arm the other six lots
    # after the last unit of minute volume has gone.
    bars[0]["payload"].update(
        open="95", high="107", low=str(low), close="96", volume=str(10 + clip)
    )
    bars[1]["payload"].update(
        open="112", high=str(112 + rise), low="112", close="112", volume=str(depth)
    )
    market = replace(
        market, execution_minutes=m.bundle("rebound", (bars,), assets=m.ASSETS)
    )
    plan = m.prepare_bar1m_close(m.cor12_request(), market, feedback_policy=feedback)
    with m.Bar1MCloseStreamV1(plan, horizon=m.C3 + 19) as stream:
        stream.drain(m.TimedActor())
        packet = stream.checkpoint(caller_schema=m.CALLER, caller_state=b"rebound")
        stream.append(m.END, expected_generation=0)
        stream.drain(m.TimedActor())
        warm = stream.result(finalize=True)
    cold, state = m.Bar1MCloseStreamV1.restore(
        plan,
        m.Bar1MCloseCheckpointV1.from_manifest(packet.manifest(), packet.packet),
        expected_sha256=packet.fingerprint,
        caller_schema=m.CALLER,
    )
    with cold:
        assert state == b"rebound"
        cold.append(m.END, expected_generation=0)
        cold.drain(m.TimedActor())
        out = cold.result(finalize=True)
    assert m.facts(out) == m.facts(warm)
    assert (
        out.native.modeled_bar_path_fills_v1()
        == warm.native.modeled_bar_path_fills_v1()
    )
    expected = [(100, 95, 10, m.C3)]
    if clip:
        expected.append((101, 106, -clip, m.C3))
    if clip < 4:
        taken = min(4 - clip, depth)
        expected.append((101, 112, -taken, m.C4))
        # With fill-OCO the earlier TP cancels 102. Reissued protection
        # must see a new tick before it can spend any remaining depth.
        if low == 92 and rise and depth > taken:
            expected.append((103, 113, -min(6, depth - taken), m.C4))
    elif low == 92:
        expected.append((102, 112, -min(6, depth), m.C4))
    assert [
        (
            r["order_id"],
            r["fill_price_ticks"],
            r["side"] * r["fill_delta_lots"],
            r["economic_at"],
        )
        for r in m.fills(out)
    ] == expected
    assert all(r["received_at"] == r["economic_at"] + 20 for r in m.fills(out))
    cash = 20000 - sum(p * q for _, p, q, _ in expected)
    base = sum(q for _, _, q, _ in expected)
    assert sum(m.balances(out)[0, 0][:3]) == cash
    assert sum(m.balances(out)[0, 1][:3]) == base
    assert out.nav == cash + 100 * base
