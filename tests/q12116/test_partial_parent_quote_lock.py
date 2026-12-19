from dataclasses import replace

import pytest

from tests.q12116 import test_minute_protection_gap_competition as m
from tests.q12116.test_oma_bar1m_suffix_protection import ENTRY, protection_request
from tests.q12116.test_physical_action_partial_cancel import _order_state


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("total", [3, 6, 9])
@pytest.mark.parametrize("high", [106, 108])
def test_quote_lock_equals_still_working_lots(feedback, total, high):
    req = protection_request(lots=total)
    data = m.cor12_market("OHLC")
    rows = [r.to_dict() for r in data.execution_minutes.rows]
    rows[0]["payload"].update(open="92", high="93", low="91", close="92", volume="2")
    rows[1]["payload"].update(
        open="104", high=str(high), low="96", close="100", volume="10"
    )
    market = replace(
        data, execution_minutes=m.bundle("keep-working", (rows,), assets=m.ASSETS)
    )
    plan = m.prepare_bar1m_close(req, market, feedback_policy=feedback)
    with m.Bar1MCloseStreamV1(plan, horizon=m.C3 + 19) as stream:
        stream.drain(m.TimedActor())
        packet = stream.checkpoint(caller_schema=m.CALLER, caller_state=b"reserve")
    copy = m.Bar1MCloseCheckpointV1.from_manifest(packet.manifest(), packet.packet)
    cold, state = m.Bar1MCloseStreamV1.restore(
        plan, copy, expected_sha256=packet.fingerprint, caller_schema=m.CALLER
    )
    with cold:
        assert state == b"reserve"
        cold.append(m.END, expected_generation=0)
        cold.drain(m.TimedActor())
        out = cold.result(finalize=True)
    assert [
        (r["side"], r["fill_price_ticks"], r["fill_delta_lots"]) for r in m.fills(out)
    ] == [(1, 92, 2), (-1, 105, 2)]
    assert _order_state(out, ENTRY) == (2, total - 2, "PartiallyFilled", "None")
    locked = (total - 2) * 95
    assert m.balances(out)[0, 0][:3] == (20_026 - locked, locked, 0)
    assert m.balances(out)[0, 1][:3] == (0, 0, 0)
    assert out.nav == 20_026
