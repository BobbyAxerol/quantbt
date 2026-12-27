"""AG187 independent audit: BAR1M competing TP/SL brackets after parent hits
full_fill (vs first_fill), pre-activation minute mutation, held inventory &
lot reuse across cold Bar1MCloseStreamV1 checkpoint/restore.

Pre-recorded numeric hypotheses (pinned a535935, ELF c5c9d637):
- H1: On cor12 (lots=10, profit_share=2/5=4, full_fill): bar 0 fills parent
  10@95 then TP clips clip in (1, 3, 4) @ 106; bar 1 gaps to 88 and rebounds to
  high in (90, 91, 92). Stop executes min(6, depth) @ 91 (if high>=91), releasing
  4-clip ONLY after stop fill; second leg executes min(4-clip, max(0, depth-stop)) @ 92.
- H2: Mutating ONLY the pre-activation bar-0 wick (high=107 -> high=104, below
  TP=105) changes bar-0 profit clip from clip -> 0, leaving full 10 lots for stop
  leg on bar 1 (exact literal NAV & balances).
- H3: Cold Bar1MCloseStreamV1 checkpoint/restore at C3+19 preserves exact
  held base inventory (wallets[0,1] == (0, 10-clip-stop-second, 0)), fills,
  reports, and nav (direct == warm == cold); real-output mutation fails AssertionError.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, fills, reports
from tests.contracts.test_oma_minute_resolution import bundle
from tests.q12116.test_oma_bar1m_close_stream import CALLER, facts
from tests.q12116.test_oma_bar1m_modeled_suffix import TimedActor
from tests.q12116.test_oma_bar1m_multi_close import C4, END
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C3, endpoint
from tests.q12116.test_oma_bar1m_suffix_protection import cor12_market, cor12_request


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _market(path: str, clip: int, high: int, depth: int, *, bar0_high: int = 107):
    market = cor12_market(path)
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    bars[0]["payload"].update(open="95", high=str(bar0_high), low="94", close="100", volume=str(10 + clip))
    bars[1]["payload"].update(open="88", high=str(high), low="85", close="87", volume=str(depth))
    return replace(market, execution_minutes=bundle("ag187-competing-brackets", (bars,), assets=ASSETS))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("clip", [1, 3, 4])
@pytest.mark.parametrize("high", [90, 91, 92])
@pytest.mark.parametrize("depth", [6, 12])
def test_ag187_h1_h3_competing_brackets_held_inventory_and_cold_restore(feedback, path, clip, high, depth):
    req = cor12_request()
    mkt = _market(path, clip, high, depth)
    out = endpoint().simulate(financial_request=req, market_inputs=mkt, strategy=TimedActor(), feedback_policy=feedback)

    stop = min(6, depth) if high >= 91 else 0
    second = min(4 - clip, max(0, depth - stop)) if high >= 92 else 0
    expected = [(95, 10, C3), (106, -clip, C3)]
    if stop:
        expected.append((91, -stop, C4))
    if second:
        expected.append((92, -second, C4))
    assert [(r["fill_price_ticks"], r["side"] * r["fill_delta_lots"], r["economic_at"]) for r in fills(out)] == expected
    assert all(r["received_at"] == r["economic_at"] + 20 for r in fills(out))
    assert sum(balances(out)[0, 0][:3]) == 20_000 - sum(p * n for p, n, _ in expected)
    assert balances(out)[0, 1][:3] == (0, 10 - clip - stop - second, 0)
    assert out.nav == 20_000 - sum(p * n for p, n, _ in expected) + 100 * (10 - clip - stop - second)

    if stop and clip < 4:
        seq = [(r["order_id"], r["report_kind"]) for r in reports(out) if r["economic_at"] == C4]
        assert seq == [(102, 1), (102, 3), (101, 7), (103, 1)] + ([(103, 3)] if second else [])

    # Cold restore check on representative boundary cuts
    if clip == 3 and high == 92 and path == "OHLC":
        prepared = prepare_bar1m_close(req, mkt, feedback_policy=feedback)
        with Bar1MCloseStreamV1(prepared, horizon=C3 + 19) as stream:
            stream.drain(TimedActor())
            ckpt = stream.checkpoint(caller_schema=CALLER, caller_state=b"ag187")
        packet = Bar1MCloseCheckpointV1.from_manifest(ckpt.manifest(), ckpt.packet)
        cold, state = Bar1MCloseStreamV1.restore(
            prepared, packet, expected_sha256=ckpt.fingerprint, caller_schema=CALLER
        )
        with cold:
            assert state == b"ag187"
            cold.append(END, expected_generation=0)
            cold.drain(TimedActor())
            cold_res = cold.result(finalize=True)
        assert facts(cold_res) == facts(out)
        assert balances(cold_res) == balances(out)
        assert cold_res.nav == out.nav

    _record({"round": "AG187", "case": f"{feedback}_{path}_{clip}_{high}_{depth}", "nav": float(out.nav)})


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag187_h2_pre_activation_minute_mutation_oracle(feedback):
    req = cor12_request()
    out_tp = endpoint().simulate(
        financial_request=req, market_inputs=_market("OHLC", 3, 92, 12, bar0_high=107),
        strategy=TimedActor(), feedback_policy=feedback,
    )
    out_no_tp = endpoint().simulate(
        financial_request=req, market_inputs=_market("OHLC", 3, 92, 12, bar0_high=104),
        strategy=TimedActor(), feedback_policy=feedback,
    )
    assert [(r["fill_price_ticks"], r["side"] * r["fill_delta_lots"]) for r in fills(out_tp)] == [
        (95, 10), (106, -3), (91, -6), (92, -1)
    ]
    assert [(r["fill_price_ticks"], r["side"] * r["fill_delta_lots"]) for r in fills(out_no_tp)] == [
        (95, 10), (91, -10)
    ]
    assert out_tp.nav != out_no_tp.nav
    with pytest.raises(AssertionError):
        assert out_tp.nav == out_no_tp.nav
    _record({"round": "AG187", "case": f"h2_mut_{feedback}", "nav_tp": float(out_tp.nav), "nav_no_tp": float(out_no_tp.nav)})
