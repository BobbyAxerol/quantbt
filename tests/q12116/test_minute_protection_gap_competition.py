"""Split the parent's capacity from the rebound following a protective gap."""

from dataclasses import replace

import pytest

from quantbt.backends.bar1m_stream_adapter import (
    Bar1MCloseCheckpointV1,
    Bar1MCloseStreamV1,
)
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, fills, reports
from tests.contracts.test_oma_minute_resolution import bundle

from .test_oma_bar1m_close_stream import CALLER, facts
from .test_oma_bar1m_modeled_suffix import TimedActor
from .test_oma_bar1m_multi_close import C4, END
from .test_oma_bar1m_public_close import ASSETS, C3, endpoint
from .test_oma_bar1m_suffix_protection import cor12_market, cor12_request


def case(path, clip, high, depth):
    market = cor12_market(path)
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    bars[0]["payload"].update(
        open="95", high="107", low="94", close="100", volume=str(10 + clip)
    )
    bars[1]["payload"].update(
        open="88", high=str(high), low="85", close="87", volume=str(depth)
    )
    return replace(
        market,
        execution_minutes=bundle("after-partial-profit-gap", (bars,), assets=ASSETS),
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("clip", [1, 3, 4])
@pytest.mark.parametrize("high", [90, 91, 92])
@pytest.mark.parametrize("depth", [2, 6, 7, 12])
def test_partial_profit_then_gap_no_extrapolation(feedback, path, clip, high, depth):
    request = cor12_request()
    market = case(path, clip, high, depth)
    out = endpoint().simulate(
        financial_request=request,
        market_inputs=market,
        strategy=TimedActor(),
        feedback_policy=feedback,
    )
    # TP still commits 4-clip. Only the initial six stop lots may
    # execute at 91. The cancellation releases 4-clip AFTER that fill.
    stop = min(6, depth) if high >= 91 else 0
    second = min(4 - clip, max(0, depth - stop)) if high >= 92 else 0
    expected = [(95, 10, C3), (106, -clip, C3)]
    if stop:
        expected.append((91, -stop, C4))
    if second:
        expected.append((92, -second, C4))
    assert [
        (r["fill_price_ticks"], r["side"] * r["fill_delta_lots"], r["economic_at"])
        for r in fills(out)
    ] == expected
    assert all(r["received_at"] == r["economic_at"] + 20 for r in fills(out))
    assert sum(balances(out)[0, 0][:3]) == 20000 - sum(p * n for p, n, t in expected)
    assert balances(out)[0, 1][:3] == (0, 10 - clip - stop - second, 0)
    if stop and clip < 4:
        sequence = [
            (r["order_id"], r["report_kind"])
            for r in reports(out)
            if r["economic_at"] == C4
        ]
        # Acceptance and fill of stop 102 precede effective cancel of TP 101.
        assert sequence == [(102, 1), (102, 3), (101, 7), (103, 1)] + (
            [(103, 3)] if second else []
        )
    # The spot account values base at its independent FX of 100.
    assert out.nav == 20000 - sum(p * n for p, n, _ in expected) + 100 * (
        10 - clip - stop - second
    )
    if depth in (6, 12) and high >= 91:
        prepared = prepare_bar1m_close(request, market, feedback_policy=feedback)
        with Bar1MCloseStreamV1(
            prepared, horizon=(C3 if depth == 6 else C4) + 19
        ) as stream:
            stream.drain(TimedActor())
            checkpoint = stream.checkpoint(caller_schema=CALLER, caller_state=b"gap")
        packet = Bar1MCloseCheckpointV1.from_manifest(
            checkpoint.manifest(), checkpoint.packet
        )
        cold, state = Bar1MCloseStreamV1.restore(
            prepared,
            packet,
            expected_sha256=checkpoint.fingerprint,
            caller_schema=CALLER,
        )
        with cold:
            assert state == b"gap"
            cold.append(END, expected_generation=0)
            cold.drain(TimedActor())
            resumed = cold.result(finalize=True)
            assert facts(resumed) == facts(out)
            assert (
                resumed.native.modeled_bar_path_fills_v1()
                == out.native.modeled_bar_path_fills_v1()
            )
