"""AG378 independent audit: BAR1M partial TP followed by a gap minute whose
volume drops to `0` (`gap_vol=0`) vs `1` (`gap_vol=1`), followed by a third
minute with `1` lot of depth (`next_vol=1`). Tracks remaining stop authority,
first executable price, report ordering, and cash before vs after receipt
across both `FEEDBACK_POLICIES` and `OHLC`/`OLHC`!

Hypotheses:
  - H1 [new, ENGINE] (16 cases): feedback in FEEDBACK_POLICIES,
    path in ("OHLC", "OLHC"), clip in (1, 3), gap_vol in (0, 1) (with
    bar 2 providing 1 lot at `open=88, high=92, low=85, close=87`).
    Asserts fills (price, signed_lots, economic_at), received_at == economic_at+20,
    stop 102 stays authorized across zero-volume gap minute, cash before/after
    receipt, terminal balances, and NAV.
  - H2 [regression, ENGINE] (4 cases): reference `test_partial_profit_then_gap_no_extrapolation`
    subset (feedback in FEEDBACK_POLICIES, path in ("OHLC", "OLHC"), clip=1, high=91, depth=6).
  - H3 [new, GUARD] (2 cases): at `gap_vol=0` (zero volume in bar 1, `1` lot in bar 2),
    zero fills occur at `C4` (no extrapolation across zero-volume gap minute!),
    and `actor.trace` shows pre-receipt cash unchanged at `C4 + 19`.

Seed: 20261378.
Route: QuantBTEndpoint BAR1M modeled suffix protection (`FEEDBACK_POLICIES`).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.contracts.data import DataIntervalV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from tests.algorithms_q12110.test_q12110_public import balances, fills, reports
from tests.contracts.test_oma_minute_resolution import MINUTE, bundle
from tests.q12116.test_oma_bar1m_modeled_suffix import TimedActor
from tests.q12116.test_oma_bar1m_multi_close import C4
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C3, endpoint
from tests.q12116.test_oma_bar1m_suffix_protection import cor12_market, cor12_request

SEED = 20261378
C5 = C4 + MINUTE


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in sorted(exp.keys()):
        if got[k] != exp[k]:
            return k
    return None


def _three_bar_case(path: str, clip: int, gap_vol: int, next_vol: int = 1, high: int = 92):
    req = cor12_request()
    fin = req.financial
    as_of = max(fin.as_of, C5 + 100)
    req = replace(
        req,
        financial=replace(
            fin,
            as_of=as_of,
            fx=tuple(replace(p, maximum_age_ns=max(p.maximum_age_ns, as_of)) for p in fin.fx),
            order_bundle=replace(
                fin.order_bundle,
                decision_times=tuple(sorted({*fin.order_bundle.decision_times, C4 + 19, C4 + 20, C5 + 19, C5 + 20})),
                algorithm_bundle=replace(
                    fin.order_bundle.algorithm_bundle,
                    tasks=tuple(
                        replace(t, deadline_at=max(t.deadline_at, as_of + 10))
                        for t in fin.order_bundle.algorithm_bundle.tasks
                    ),
                ),
            ),
        ),
    )
    market = cor12_market(path)
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    bars[0]["payload"].update(open="95", high="107", low="94", close="100", volume=str(10 + clip))
    bars[1]["payload"].update(open="88", high=str(high), low="85", close="87", volume=str(gap_vol))
    bar2 = {
        **bars[1],
        "record_id": f"{bars[1]['record_id']}-next",
        "event_ns": bars[1]["event_ns"] + MINUTE,
        "effective_from_ns": bars[1]["effective_from_ns"] + MINUTE,
        "effective_to_ns": bars[1]["effective_to_ns"] + MINUTE,
        "known_ns": bars[1]["known_ns"] + MINUTE,
        "available_ns": bars[1]["available_ns"] + MINUTE,
        "received_ns": None if bars[1]["received_ns"] is None else bars[1]["received_ns"] + MINUTE,
        "payload": {
            **bars[1]["payload"],
            "open_ns": bars[1]["payload"]["open_ns"] + MINUTE,
            "close_ns": bars[1]["payload"]["close_ns"] + MINUTE,
            "volume": str(next_vol),
        },
    }
    bars[1]["effective_to_ns"] = bar2["effective_from_ns"]
    market = replace(
        market,
        execution_minutes=bundle("ag378-three-bar-gap", ([*bars, bar2],), assets=ASSETS),
        execution_interval=DataIntervalV1(market.execution_interval.start_ns, market.execution_interval.end_ns + MINUTE),
    )
    return req, market


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("clip", [1, 3])
@pytest.mark.parametrize("gap_vol", [0, 1])
def test_ag378_h1_gap_volume_zero_vs_one_then_next_bar_lot(
    request, feedback: str, path: str, clip: int, gap_vol: int
):
    req, market = _three_bar_case(path, clip, gap_vol, next_vol=1, high=92)
    actor = TimedActor()
    out = endpoint().simulate(
        financial_request=req, market_inputs=market, strategy=actor, feedback_policy=feedback
    )
    # Bar 0 (C3): entry 10 @ 95, TP partial clip @ 106.
    # Bar 1 (C4): gap_vol lots available to stop 102 @ 91 (first executable price in bar 1).
    # Bar 2 (C5): 1 lot available to stop 102 @ 91.
    exp_fills = [[95, 10, C3], [106, -clip, C3]]
    if gap_vol:
        exp_fills.append([91, -gap_vol, C4])
    exp_fills.append([91, -1, C5])
    exp_cash = 20000 - sum(p * n for p, n, _ in exp_fills)
    exp_inv = 10 - clip - gap_vol - 1
    exp_nav = exp_cash + 100 * exp_inv

    cash_pre_c4_seq = [q for at, _, q in actor.trace if at == C4 + 19]
    cash_post_c4_seq = [q for at, _, q in actor.trace if at == C4 + 20]
    assert cash_pre_c4_seq and cash_post_c4_seq
    exp_pre_c4 = 20000 - 95 * 10 + 106 * clip
    exp_post_c4 = exp_pre_c4 + 91 * gap_vol
    # Under SEQUENTIAL_FEEDBACK, C4+20 delivers multiple sequential report callbacks
    # (e.g. accept before fill); all callbacks at C4+19 stay pre-fill, and the final
    # callback at C4+20 reflects the full settled C4 fill cash!
    assert all(q == exp_pre_c4 for q in cash_pre_c4_seq)
    assert all(q in (exp_pre_c4, exp_post_c4) for q in cash_post_c4_seq)
    cash_pre_c4 = cash_pre_c4_seq[-1]
    cash_post_c4 = cash_post_c4_seq[-1]

    got = {
        "fills": [
            [int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"]), int(r["economic_at"])]
            for r in fills(out)
        ],
        "received_offset_ok": all(r["received_at"] == r["economic_at"] + 20 for r in fills(out)),
        "cash_pre_c4": int(cash_pre_c4),
        "cash_post_c4": int(cash_post_c4),
        "terminal_cash": int(sum(balances(out)[0, 0][:3])),
        "terminal_inv": int(balances(out)[0, 1][1]),
        "nav_exact": format(Decimal(str(out.nav)).normalize(), "f"),
    }
    exp = {
        "fills": exp_fills,
        "received_offset_ok": True,
        "cash_pre_c4": exp_pre_c4,
        "cash_post_c4": exp_post_c4,
        "terminal_cash": exp_cash,
        "terminal_inv": exp_inv,
        "nav_exact": format(Decimal(exp_nav).normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["cash_post_c4"] += 1
    assert _first_diff(bad, exp) == "cash_post_c4"

    _record(
        {
            "round": "AG378",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "path": path, "clip": clip, "gap_vol": gap_vol},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
def test_ag378_h2_reg_partial_profit_gap_baseline(request, feedback: str, path: str):
    req = cor12_request()
    market = cor12_market(path)
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    bars[0]["payload"].update(open="95", high="107", low="94", close="100", volume="11")
    bars[1]["payload"].update(open="88", high="91", low="85", close="87", volume="6")
    market = replace(market, execution_minutes=bundle("ag378-reg", (bars,), assets=ASSETS))
    out = endpoint().simulate(
        financial_request=req, market_inputs=market, strategy=TimedActor(), feedback_policy=feedback
    )
    expected = [(95, 10, C3), (106, -1, C3), (91, -6, C4)]
    assert [(r["fill_price_ticks"], r["side"] * r["fill_delta_lots"], r["economic_at"]) for r in fills(out)] == expected
    assert out.nav == 20000 - sum(p * n for p, n, _ in expected) + 100 * 3
    _record(
        {
            "round": "AG378",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "path": path},
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag378_h3_zero_volume_gap_has_no_c4_fill_or_cash_change(request, feedback: str):
    req, market = _three_bar_case("OHLC", 1, 0, next_vol=1, high=92)
    actor = TimedActor()
    out = endpoint().simulate(
        financial_request=req, market_inputs=market, strategy=actor, feedback_policy=feedback
    )
    assert [r for r in fills(out) if r["economic_at"] == C4] == []
    cash_pre_c4 = next(q for at, _, q in actor.trace if at == C4 + 19)
    assert cash_pre_c4 == 20000 - 950 + 106
    _record(
        {
            "round": "AG378",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"feedback": feedback},
            "expected": "no_fill_during_zero_volume_gap_minute",
        }
    )
