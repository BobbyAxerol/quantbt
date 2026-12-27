"""A carried sell limit can use the next open only if already marketable."""

from dataclasses import replace

import pytest

from . import test_minute_protection_gap_competition as m
from .test_oma_bar1m_suffix_protection import protection_request


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("opening", [84, 85, 86])
@pytest.mark.parametrize("high", [86, 103])
@pytest.mark.parametrize("cut", [m.C4 + 19, m.C4 + 20])
def test_retouch_cannot_improve_or_repeat_an_armed_exit(
    feedback, path, opening, high, cut
):
    market = m.cor12_market(path)
    rows = [r.to_dict() for r in market.execution_minutes.rows]
    # Minute one arms the stop but leaves no volume. Minute two can
    # execute two lots, even if the limit is crossed several times.
    rows[0]["payload"].update(open="88", high="92", low="84", close="84", volume="3")
    rows[1]["payload"].update(
        open=str(opening), high=str(high), low="80", close="86", volume="2"
    )
    market = replace(
        market,
        execution_minutes=m.bundle("stop-limit-retouch", (rows,), assets=m.ASSETS),
    )
    request = protection_request(activation="full_fill", lots=3, stop_limit_distance=3)
    prepared = m.prepare_bar1m_close(request, market, feedback_policy=feedback)
    with m.Bar1MCloseStreamV1(prepared, horizon=cut) as session:
        session.drain(m.TimedActor())
        snap = session.checkpoint(caller_schema=m.CALLER, caller_state=b"retouch")
        session.append(m.END, expected_generation=0)
        session.drain(m.TimedActor())
        direct = session.result(finalize=True)
    packet = m.Bar1MCloseCheckpointV1.from_manifest(snap.manifest(), snap.packet)
    cold, state = m.Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=snap.fingerprint, caller_schema=m.CALLER
    )
    with cold:
        assert state == b"retouch"
        cold.append(m.END, expected_generation=0)
        cold.drain(m.TimedActor())
        resumed = cold.result(finalize=True)
        assert m.facts(direct) == m.facts(resumed)
        assert (
            direct.native.modeled_bar_path_fills_v1()
            == resumed.native.modeled_bar_path_fills_v1()
        )
    price = max(opening, 85)
    cash = 20000 - 3 * 88 + 2 * price
    for out in (direct, resumed):
        assert [
            (
                r["order_id"],
                r["fill_price_ticks"],
                r["side"] * r["fill_delta_lots"],
                r["economic_at"],
                r["received_at"],
            )
            for r in m.fills(out)
        ] == [(100, 88, 3, m.C3, m.C3 + 20), (101, price, -2, m.C4, m.C4 + 20)]
        assert sum(m.balances(out)[0, 0][:3]) == cash
        assert sum(m.balances(out)[0, 1][:3]) == 1
        assert out.nav == cash + 100
