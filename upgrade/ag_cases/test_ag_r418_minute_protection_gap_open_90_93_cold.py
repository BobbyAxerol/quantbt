"""AG418 independent audit: BAR1M minute protection gap competition
(`test_minute_protection_gap_competition.py` & `AG378`). TP fills `2` of `4`
(`clip=2`), leaving stop `102` with `6` lots authority. Gap minute `C4` has
`volume=7`, `high in (91, 92)`, then minute `C5` shifts `open in (90, 93)`
with `volume=1`. Tracks order IDs `101, 102, 103`, authority release order
after OCO, actual gap price, reserved inventory & cash at seal (`C4+19`),
`+19` and `+20` full callback sequence, both `FEEDBACK_POLICIES`, and cold
restore at `C4+19`!

Hypotheses:
  - H1 [new, ENGINE] (16 cases): feedback in FEEDBACK_POLICIES,
    path in ("OHLC", "OLHC"), high4 in (91, 92), open5 in (90, 93).
    Verifies exact fills (ID, price, signed_lots, economic_at), C4 report order
    (`102:accept, 102:fill, 101:cancel, 103:accept [, 103:fill]`), cash &
    reserved inventory before/after receipt, exact normalized `Decimal` NAV,
    and cold restore parity at `C4+19`!
  - H2 [regression, ENGINE] (4 cases): reference `test_partial_profit_then_gap_no_extrapolation`
    subset (feedback in FEEDBACK_POLICIES, path in ("OHLC", "OLHC"), clip=2, high=92, depth=7).
  - H3 [new, GUARD] (2 cases): expired task deadline (`deadline=C5`) raises
    `ContractError` (`expire after the execution end`).

Seed: 20261418.
Route: QuantBTEndpoint BAR1M modeled suffix protection / Bar1MCloseStreamV1.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.backends.bar1m_stream_adapter import Bar1MCloseCheckpointV1, Bar1MCloseStreamV1
from quantbt.contracts._shared import ContractError
from quantbt.contracts.contingent import QuantitySpecV1
from quantbt.contracts.data import DataIntervalV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, fills, reports
from tests.contracts.test_oma_minute_resolution import MINUTE, START, bundle, row
from tests.q12116.test_minute_protection_gap_competition import case
from tests.q12116.test_oma_bar1m_close_stream import CALLER, actor_bytes, facts, resume_actor
from tests.q12116.test_oma_bar1m_modeled_suffix import TimedActor
from tests.q12116.test_oma_bar1m_multi_close import C4, END
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C2, C3, endpoint
from tests.q12116.test_oma_bar1m_suffix_protection import cor12_request, protection_request

SEED = 20261418
C5 = C4 + MINUTE
END5 = C5 + 100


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


def _three_bar_fixture(path: str, high4: int, open5: int, deadline: int = END5 + 10):
    req = protection_request(
        activation="full_fill",
        lots=10,
        profit_share=QuantitySpecV1("share", 2, 5),
        deadline=deadline,
    )
    f = req.financial
    b = f.order_bundle
    decisions = tuple(sorted({*b.decision_times, C4 + 19, C4 + 20, C5 + 19, C5 + 20}))
    f = replace(
        f,
        as_of=END5,
        order_bundle=replace(b, decision_times=decisions),
        fx=tuple(replace(fx, maximum_age_ns=END5) for fx in f.fx),
    )
    market = case(path, 2, high4, 7)
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    bars[1]["effective_to_ns"] = START + C5
    last = row("execution", START + C4, START + C5, START + C5 + 1, index=2, volume="1")
    last["payload"].update(open=str(open5), high="94", low="85", close="87")
    data = bundle("ag418-gap-competition", ([*bars, last],), assets=ASSETS)
    return replace(req, financial=f), replace(
        market,
        execution_minutes=data,
        execution_interval=DataIntervalV1(START + C2, START + C5),
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("high4", [91, 92])
@pytest.mark.parametrize("open5", [90, 93])
def test_ag418_h1_gap_vol7_high_vs_open5_authority_and_restore(
    request, feedback: str, path: str, high4: int, open5: int
):
    req, market = _three_bar_fixture(path, high4, open5)
    actor = TimedActor()
    out = endpoint().simulate(
        financial_request=req, market_inputs=market, strategy=actor, feedback_policy=feedback
    )
    # Bar 0 (C3): 100 buys 10@95, 101 TP sells 2@106 (leaves 2 TP reserved, 6 stop authority).
    # Bar 1 (C4, vol=7): 102 fills 6@91; then 101 cancels releasing 2 lots to 103.
    #   If high4 == 92: 103 fills remaining 1 lot @ 92 in C4 (flat stop? no, 10-2-6-1 = 1 left!).
    #   If high4 == 91: 103 does NOT fill in C4 (2 left!).
    # Bar 2 (C5, vol=1, open=open5): 103 fills 1 lot @ max(91, open5).
    c4_103 = 1 if high4 == 92 else 0
    px5 = max(91, open5)
    exp_fills = [[100, 95, 10, C3], [101, 106, -2, C3], [102, 91, -6, C4]]
    if c4_103:
        exp_fills.append([103, 92, -1, C4])
    exp_fills.append([103, px5, -1, C5])
    exp_c4_seq = [[102, 1], [102, 3], [101, 7], [103, 1]] + ([[103, 3]] if c4_103 else [])

    cash3 = 20000 - 950 + 212
    cash4 = cash3 + 6 * 91 + c4_103 * 92
    cash5 = cash4 + px5
    inv5 = 10 - 2 - 6 - c4_103 - 1
    exp_nav = cash5 + 100 * inv5

    # Cold restore at C4 + 19 (after C4 cancel/match economically, before receipt C4+20).
    prepared = prepare_bar1m_close(req, market, feedback_policy=feedback)
    prefix = TimedActor()
    with Bar1MCloseStreamV1(prepared, horizon=C4 + 19) as stream:
        stream.drain(prefix)
        packet = stream.checkpoint(caller_schema=CALLER, caller_state=actor_bytes(prefix))
    cold, state = Bar1MCloseStreamV1.restore(
        prepared, packet, expected_sha256=packet.fingerprint, caller_schema=CALLER
    )
    with cold:
        restored = TimedActor()
        saved = resume_actor(state)
        restored.trace, restored.submitted = saved.trace, saved.submitted
        cold.append(END5, expected_generation=0)
        cold.drain(restored)
        resumed = cold.result(finalize=True)
        restore_ok = facts(resumed) == facts(out) and restored.trace == actor.trace

    pre_c4_cash = [c for t, _, c in actor.trace if t == C4 + 19]
    post_c4_cash = [c for t, _, c in actor.trace if t == C4 + 20]
    pre_c5_cash = [c for t, _, c in actor.trace if t == C5 + 19]
    post_c5_cash = [c for t, _, c in actor.trace if t == C5 + 20]
    assert pre_c4_cash and post_c4_cash and pre_c5_cash and post_c5_cash

    got = {
        "fills": [
            [int(r["order_id"]), int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"]), int(r["economic_at"])]
            for r in fills(out)
        ],
        "c4_seq": [[int(r["order_id"]), int(r["report_kind"])] for r in reports(out) if r["economic_at"] == C4],
        "cash_pre_c4": int(pre_c4_cash[-1]),
        "cash_post_c4": int(post_c4_cash[-1]),
        "cash_pre_c5": int(pre_c5_cash[-1]),
        "cash_post_c5": int(post_c5_cash[-1]),
        "inv_reserved": int(balances(out)[0, 1][1]),
        "nav_exact": format(Decimal(str(out.nav)).normalize(), "f"),
        "restore_ok": restore_ok,
    }
    exp = {
        "fills": exp_fills,
        "c4_seq": exp_c4_seq,
        "cash_pre_c4": cash3,
        "cash_post_c4": cash4,
        "cash_pre_c5": cash4,
        "cash_post_c5": cash5,
        "inv_reserved": inv5,
        "nav_exact": format(Decimal(exp_nav).normalize(), "f"),
        "restore_ok": True,
    }
    assert _first_diff(got, exp) is None

    # Mutation swapping order ID 102 -> 103 while preserving NAV!
    bad = deepcopy(got)
    bad["c4_seq"][0][0] = 103
    assert _first_diff(bad, exp) == "c4_seq"

    _record(
        {
            "round": "AG418",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "path": path, "high4": high4, "open5": open5},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
def test_ag418_h2_reg_partial_profit_gap_vol7_baseline(request, feedback: str, path: str):
    out = endpoint().simulate(
        financial_request=cor12_request(),
        market_inputs=case(path, 2, 92, 7),
        strategy=TimedActor(),
        feedback_policy=feedback,
    )
    assert [(r["order_id"], r["fill_price_ticks"], r["side"] * r["fill_delta_lots"]) for r in fills(out)] == [
        (100, 95, 10), (101, 106, -2), (102, 91, -6), (103, 92, -1)
    ]
    _record(
        {
            "round": "AG418",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "path": path},
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag418_h3_deadline_at_c5_rejected(request, feedback: str):
    req, market = _three_bar_fixture("OHLC", 91, 90, deadline=C5)
    with pytest.raises(ContractError, match="expire after the execution end"):
        prepare_bar1m_close(req, market, feedback_policy=feedback)
    _record(
        {
            "round": "AG418",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"feedback": feedback, "deadline": C5},
            "expected": "ContractError_expire_after_execution_end",
        }
    )
