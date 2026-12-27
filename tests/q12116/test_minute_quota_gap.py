"""C05–C07. Improved entry, non-half quota and the first tradable rebound."""

from dataclasses import replace

import pytest

from quantbt.contracts.contingent import QuantitySpecV1
from tests.q12116 import test_minute_protection_gap_competition as m
from tests.q12116.test_oma_bar1m_suffix_protection import protection_request


def _case(path, numerator, clip, high, depth):
    req = protection_request(
        activation="full_fill",
        lots=12,
        profit_share=QuantitySpecV1("share", numerator, 3),
    )
    market = m.cor12_market(path)
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    # A price improvement changes all three exit levels. The minute
    # ends after a partial TP. Only the *following* minute has a gap.
    bars[0]["payload"].update(
        open="93", high="105", low="92", close="98", volume=str(12 + clip)
    )
    bars[1]["payload"].update(
        open="85", high=str(high), low="83", close="86", volume=str(depth)
    )
    return req, replace(
        market, execution_minutes=m.bundle("thirds", (bars,), assets=m.ASSETS)
    )


def _expected(numerator, clip, high, depth):
    exits = [(m.C3, 93, 12), (m.C3, 104, -clip)]
    # Stop trigger 90, floor 89. A fill frees the unexecuted TP quota
    # but those lots cannot trade at the cursor that freed them.
    first = min(depth, 12 - 4 * numerator) if high >= 89 else 0
    if first:
        exits.append((m.C4, 89, -first))
    extra = min(depth - first, 4 * numerator - clip) if high >= 90 else 0
    if extra:
        exits.append((m.C4, 90, -extra))
    return exits


def _audit(out, expected):
    reports = m.fills(out)
    observed = [
        (r["economic_at"], r["fill_price_ticks"], r["side"] * r["fill_delta_lots"])
        for r in reports
    ]
    assert observed == expected
    assert len(set(r["report_id"] for r in reports)) == len(reports)
    assert all(
        r["economic_at"] == r["available_at"] == r["received_at"] - 20 for r in reports
    )
    remaining = sum(q for _, _, q in expected)
    wallet = m.balances(out)
    quote = 20_000 - sum(q * p for _, p, q in expected)
    assert wallet[0, 0][:3] == (quote, 0, 0)
    assert wallet[0, 1][:3] == (0, remaining, 0)
    assert out.nav == quote + 100 * remaining
    return observed


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("numerator", [1, 2])
@pytest.mark.parametrize("clip", [1, 3])
@pytest.mark.parametrize(
    "high,depth", [(88, 12), (89, 12), (90, 12), (90, 4), (90, 5), (90, 8), (90, 9)]
)
def test_c05_c06_quota_and_second_visit(feedback, path, numerator, clip, high, depth):
    req, market = _case(path, numerator, clip, high, depth)
    out = m.endpoint().simulate(
        financial_request=req,
        market_inputs=market,
        strategy=m.TimedActor(),
        feedback_policy=feedback,
    )
    observed = _audit(out, _expected(numerator, clip, high, depth))
    with pytest.raises(AssertionError):
        _audit(out, [(m.C3, 95, 12), *observed[1:]])


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("cut", [m.C3 + 19, m.C3 + 20, m.C4 + 19, m.C4 + 20])
def test_c07_depth_suffix_across_restore(feedback, cut):
    prefixes = []
    for depth in (4, 5):
        req, market = _case("OLHC", 2, 3, 90, depth)
        plan = m.prepare_bar1m_close(req, market, feedback_policy=feedback)
        with m.Bar1MCloseStreamV1(plan, horizon=cut) as live:
            live.drain(m.TimedActor())
            packet = live.checkpoint(caller_schema=m.CALLER, caller_state=b"quota")
            live.append(m.END, expected_generation=0)
            live.drain(m.TimedActor())
            warm = live.result(finalize=True)
        packet_copy = m.Bar1MCloseCheckpointV1.from_manifest(
            packet.manifest(), packet.packet
        )
        restored, state = m.Bar1MCloseStreamV1.restore(
            plan,
            packet_copy,
            expected_sha256=packet.fingerprint,
            caller_schema=m.CALLER,
        )
        with restored:
            assert state == b"quota"
            restored.append(m.END, expected_generation=0)
            restored.drain(m.TimedActor())
            cold = restored.result(finalize=True)
        assert m.facts(warm) == m.facts(cold)
        expected = _expected(2, 3, 90, depth)
        assert _audit(warm, expected) == _audit(cold, expected)
        prefixes.append([r for r in m.fills(cold) if r["economic_at"] == m.C3])
        with pytest.raises(AssertionError):
            _audit(cold, _expected(2, 3, 90, 9 - depth))
    assert prefixes[0] == prefixes[1]
