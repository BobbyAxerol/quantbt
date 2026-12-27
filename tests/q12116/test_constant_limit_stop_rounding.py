"""Isolate stop rounding from the execution limit on the following minute."""

from dataclasses import replace
from fractions import Fraction
from math import ceil, floor

import pytest

from quantbt.contracts.contingent import LevelSpecV1
from quantbt.contracts.numeric import RoundingMode

from . import test_minute_protection_gap_competition as m
from .test_oma_bar1m_suffix_protection import ENTRY, protection_request


@pytest.mark.parametrize("feedback", m.FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("rounding", [RoundingMode.FLOOR, RoundingMode.CEILING])
@pytest.mark.parametrize("low", [84, 85, 86])
def test_fractional_stop_with_constant_limit(feedback, path, rounding, low):
    req = protection_request(activation="full_fill", lots=3)
    f = req.financial
    b = f.order_bundle
    alg = b.algorithm_bundle
    (task,) = alg.tasks
    policy = replace(
        task.policy,
        stop=LevelSpecV1("fraction", 35, 1000),
        stop_rounding=rounding,
        stop_limit=LevelSpecV1("absolute_ticks", 84),
    )
    alg = replace(alg, tasks=(replace(task, policy=policy),))
    req = replace(
        req, financial=replace(f, order_bundle=replace(b, algorithm_bundle=alg))
    )
    market = m.cor12_market(path)
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    bars[0]["payload"].update(
        open="88", high="92", low=str(low), close="86", volume="3"
    )
    bars[1]["payload"].update(open="86", high="86", low="86", close="86", volume="2")
    market = replace(
        market, execution_minutes=m.bundle("constant-limit", (bars,), assets=m.ASSETS)
    )
    prepared = m.prepare_bar1m_close(req, market, feedback_policy=feedback)
    with m.Bar1MCloseStreamV1(prepared, horizon=m.C3 + 19) as warm:
        warm.drain(m.TimedActor())
        snap = warm.checkpoint(caller_schema=m.CALLER, caller_state=b"fixed-limit")
        warm.append(m.END, expected_generation=0)
        warm.drain(m.TimedActor())
        direct = warm.result(finalize=True)
    pkt = m.Bar1MCloseCheckpointV1.from_manifest(snap.manifest(), snap.packet)
    restored, state = m.Bar1MCloseStreamV1.restore(
        prepared, pkt, expected_sha256=snap.fingerprint, caller_schema=m.CALLER
    )
    with restored:
        assert state == b"fixed-limit"
        restored.append(m.END, expected_generation=0)
        restored.drain(m.TimedActor())
        cold = restored.result(finalize=True)
    assert m.reports(cold) == m.reports(direct)
    round_price = floor if rounding == RoundingMode.FLOOR else ceil
    trigger = round_price(88 * Fraction(965, 1000))
    sold = 2 if low <= trigger else 0
    expected = [(ENTRY, 88, 3, m.C3)]
    if sold:
        expected.append((101, 86, -sold, m.C4))
    for result in (direct, cold):
        assert [
            (
                r["order_id"],
                r["fill_price_ticks"],
                r["side"] * r["fill_delta_lots"],
                r["economic_at"],
            )
            for r in m.fills(result)
        ] == expected
        bal = m.balances(result)
        cash = 20000 - 3 * 88 + sold * 86
        assert sum(bal[0, 0][:3]) == cash
        assert sum(bal[0, 1][:3]) == 3 - sold
        assert result.nav == cash + 100 * (3 - sold)
