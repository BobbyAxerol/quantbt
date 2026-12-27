"""Carry an armed, unfunded-by-depth stop through a discontinuous minute."""

from dataclasses import replace

import pytest

from . import test_minute_protection_gap_competition as m
from .test_oma_bar1m_suffix_protection import ARRIVAL, protection_request


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("second", [84, 85, 101])
@pytest.mark.parametrize("depth", [1, 3])
@pytest.mark.parametrize("cut", [m.C3, m.C3 + 19, m.C3 + 20])
def test_better_entry_anchors_the_stop_before_a_second_gap(
    feedback, path, second, depth, cut
):
    market = m.cor12_market(path)
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    # Buy limit 95 improves to 88. SL and stop limit are both 85.
    # Exhaust the first minute, even on OLHC where the price recovers.
    bars[0]["payload"].update(open="88", high="92", low="84", close="84", volume="3")
    bars[1]["payload"].update(
        open=str(second),
        high=str(second),
        low=str(second),
        close=str(second),
        volume=str(depth),
    )
    market = replace(
        market,
        execution_minutes=m.bundle("improved-entry-stop", (bars,), assets=m.ASSETS),
    )
    request = protection_request(activation="full_fill", lots=3, stop_limit_distance=3)
    prepared = m.prepare_bar1m_close(request, market, feedback_policy=feedback)
    with m.Bar1MCloseStreamV1(prepared, horizon=cut) as warm:
        warm.drain(m.TimedActor())
        snapshot = warm.checkpoint(caller_schema=m.CALLER, caller_state=b"stop")
        warm.append(m.END, expected_generation=0)
        warm.drain(m.TimedActor())
        direct = warm.result(finalize=True)
    packet = m.Bar1MCloseCheckpointV1.from_manifest(
        snapshot.manifest(), snapshot.packet
    )
    cold, state = m.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=snapshot.fingerprint, caller_schema=m.CALLER
    )
    with cold:
        assert state == b"stop"
        cold.append(m.END, expected_generation=0)
        cold.drain(m.TimedActor())
        resumed = cold.result(finalize=True)
        assert m.facts(resumed) == m.facts(direct)
        assert (
            resumed.native.modeled_bar_path_fills_v1()
            == direct.native.modeled_bar_path_fills_v1()
        )
    sold = depth if second >= 85 else 0
    expected = [(100, 88, 3, m.C3)]
    if sold:
        expected.append((101, second, -sold, m.C4))
    assert [
        (
            r["order_id"],
            r["fill_price_ticks"],
            r["side"] * r["fill_delta_lots"],
            r["economic_at"],
        )
        for r in m.fills(direct)
    ] == expected
    assert all(r["received_at"] == r["economic_at"] + 20 for r in m.fills(direct))
    assert [
        (r["order_id"], r["economic_at"])
        for r in m.reports(direct)
        if r["report_kind"] == 1
    ] == [(100, ARRIVAL - 1), (101, m.C3)]
    cash = 20000 - 3 * 88 + sold * second
    assert sum(m.balances(direct)[0, 0][:3]) == cash
    assert sum(m.balances(direct)[0, 1][:3]) == 3 - sold
    assert direct.nav == cash + 100 * (3 - sold)
