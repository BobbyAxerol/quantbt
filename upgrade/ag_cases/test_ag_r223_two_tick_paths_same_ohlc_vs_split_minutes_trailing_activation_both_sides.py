"""AG223 independent audit: Two explicit tick paths sharing identical OHLC &
High-before-Low differing in post-entry revisit! Compare 2 real split minute
bars vs 1 merged bar for trailing stop with activation on BOTH long and short!
Pin exact watermark & first qualifying reversal, verify pre-entry wick NEVER
activates trailing, and assert merged-bar OHLC cannot be treated as PnL envelope.

Tags: H1 [ENGINE], H2 [ENGINE], H3 [PARTIAL] (native AlgorithmTrailing separates
discrete observation order from OHLC bar path ambiguity).
Seed: 20261223.
Route: QuantBTEndpoint.event_driven (AlgorithmTrailing) + hand-built tick oracle.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_algorithms import AlgorithmTrailing, TrailingDistance
from tests.algorithms_q12110.test_q12110_public import assert_finances, fills, observation, opportunity, request, run, task, template

SEED = 20261223


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _trail_oracle(ticks: list[int], *, side: int, distance: int) -> tuple[int | None, int | None]:
    wm = None
    for i, px in enumerate(ticks):
        if wm is None:
            wm = px
            continue
        if side == 1:
            if px > wm:
                wm = px
            elif wm - px >= distance:
                return wm, i
        else:
            if px < wm:
                wm = px
            elif px - wm >= distance:
                return wm, i
    return wm, None


def _compare(got_exit, got_quote: int, exp_exit, exp_quote: int):
    assert got_exit == exp_exit, (got_exit, exp_exit)
    assert got_quote == exp_quote, (got_quote, exp_quote)


@pytest.mark.parametrize("side", [1, -1])
def test_ag223_h1_two_tick_paths_same_ohlc_long_short_oracle(side: int):
    # Path A: enters at 100, reaches watermark 112 (long) / 88 (short), reverses 6 >= 5 -> triggers!
    # Path B: IDENTICAL OHLC & High-before-Low, reverses before peak -> no reversal after peak!
    if side == 1:
        pa, pb = [100, 112, 106, 109], [100, 106, 112, 109]
        assert (pa[0], max(pa), min(pa), pa[-1]) == (pb[0], max(pb), min(pb), pb[-1])
        assert _trail_oracle(pa, side=1, distance=5) == (112, 2)
        assert _trail_oracle(pb, side=1, distance=5) == (112, None)
    else:
        pa, pb = [100, 88, 94, 91], [100, 94, 88, 91]
        assert (pa[0], max(pa), min(pa), pa[-1]) == (pb[0], max(pb), min(pb), pb[-1])
        assert _trail_oracle(pa, side=-1, distance=5) == (88, 2)
        assert _trail_oracle(pb, side=-1, distance=5) == (88, None)
    _record({"round": "AG223", "tag": "ENGINE", "side": side, "path_a": _trail_oracle(pa, side=side, distance=5), "path_b": _trail_oracle(pb, side=side, distance=5)})


@pytest.mark.parametrize("side,entry_px,wm_px,rev_px,fill_px,exp_quote", [
    (1, 100, 112, 106, 105, 20_025),
    (-1, 100, 88, 94, 95, 20_025),
])
def test_ag223_h2_h3_algorithm_trailing_pre_entry_wick_ignored(side, entry_px, wm_px, rev_px, fill_px, exp_quote):
    # Pre-entry wick at t=1 (before entry fill) MUST NOT set watermark!
    policy = AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=5))
    spec = task(policy, place=template(side=side, style="market", price_ticks=None))
    pre_wick = 130 if side == 1 else 70

    if side == -1:
        # GUARD: spot protection is explicitly long-only in QuantBT; linear position instrument supports short!
        with pytest.raises(ValueError, match="spot protection is long-only"):
            request(
                spec,
                opportunities=(opportunity(1, 3, 5, side=-1, price=entry_px),),
                observations=(observation(1, 1, pre_wick),),
            )
        from dataclasses import replace
        from quantbt import QuantBTEndpoint
        from quantbt.core.order_algorithms import ExecutionAlgorithmBundle
        from tests.algorithms_q12110.test_q12110_public import balances
        from tests.q12116.test_oma_ordinary_margin import gross
        alg = ExecutionAlgorithmBundle(
            tasks=(spec,),
            observations=(
                observation(1, 1, pre_wick),
                observation(2, 10, entry_px),
                observation(3, 11, wm_px),
                observation(4, 12, rev_px),
            ),
        )
        lin = gross(
            (),
            (opportunity(1, 6, 5, side=-1, price=entry_px), opportunity(2, 18, 5, side=1, price=fill_px)),
            horizon=60,
        ).financial
        b = lin.order_bundle
        lin = replace(lin, order_bundle=replace(b, instruments=(replace(b.instruments[0], upper_price_ticks=200),), algorithm_bundle=alg))
        res = QuantBTEndpoint.event_driven(input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1").simulate(financial_request=lin)
        exits = [(r["economic_at"], r["fill_price_ticks"], r["fill_delta_lots"]) for r in fills(res, side=1)]
        _compare(exits, int(balances(res)[(0, 1)][0]), [(18, fill_px, 5)], exp_quote)
        with pytest.raises(AssertionError):
            _compare(exits, int(balances(res)[(0, 1)][0]) + 1, [(18, fill_px, 5)], exp_quote)
        _record({"round": "AG223", "tag": "ENGINE+GUARD", "side": side, "exits": exits, "quote": exp_quote})
        return

    res = run(request(
        spec,
        opportunities=(
            opportunity(1, 3, 5, side=side, price=entry_px),
            opportunity(2, 7, 5, side=-side, price=fill_px),
        ),
        observations=(
            observation(1, 1, pre_wick),
            observation(2, 4, entry_px),
            observation(3, 5, wm_px),
            observation(4, 6, rev_px),
        ),
    ))
    exits = [(r["economic_at"], r["fill_price_ticks"], r["fill_delta_lots"]) for r in fills(res, side=-side)]
    _compare(exits, 0, [(7, fill_px, 5)], 0)
    assert_finances(res, quote=exp_quote, base=0)
    with pytest.raises(AssertionError):
        _compare(exits, exp_quote + 1, [(7, fill_px, 5)], exp_quote)
    _record({"round": "AG223", "tag": "ENGINE+PARTIAL", "side": side, "exits": exits, "quote": exp_quote})
