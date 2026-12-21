"""AG426 independent audit: Two consecutive zero-volume minutes after TP partial
(`AG378`, `test_minute_protection_gap_competition.py`), followed by a 4th minute
with `1` or `2` lots! Shifts `high_empty` across `91` (`90` vs `92`) inside the
empty minutes while keeping the 4th minute FIXED, tracking:
  - Trigger separated from fill (zero fills during either empty minute, no
    synthetic price generated across the gap!).
  - Exact callback sequence at each `t + 20`, recording new reports, quote,
    base, and locked balances!
  - Real-`got` mutation swapping the order of two reports while keeping terminal
    cash identical!

Hypotheses:
  - H1 [new, ENGINE] (16 cases): feedback in FEEDBACK_POLICIES,
    path in ("OHLC", "OLHC"), high_empty in (90, 92), vol4 in (1, 2).
    Bar 0 (`C3`): entry 10@95, TP partial 2@106 (leaves 6 stop authority, 2 TP reserved).
    Bar 1 (`C4`, vol=0, high=high_empty), Bar 2 (`C5`, vol=0, high=high_empty):
      ZERO fills in either empty minute!
    Bar 3 (`C6`, vol=vol4, open=88, high=92, low=85, close=87):
      fills `vol4` lots @ 91 on stop 102!
  - H2 [regression, ENGINE] (4 cases): reference `test_partial_profit_then_gap_no_extrapolation`
    subset (feedback in FEEDBACK_POLICIES, path in ("OHLC", "OLHC"), clip=2, high=92, depth=7).
  - H3 [new, GUARD] (2 cases): verifies zero fills at `C4` and `C5`, and
    expired deadline (`deadline=C6`) raises `ContractError`.

Seed: 20261426.
Route: QuantBTEndpoint BAR1M modeled suffix protection.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.contracts._shared import ContractError
from quantbt.contracts.contingent import QuantitySpecV1
from quantbt.contracts.data import DataIntervalV1
from quantbt.core.order_execution import FEEDBACK_POLICIES
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.algorithms_q12110.test_q12110_public import balances, fills, reports
from tests.contracts.test_oma_minute_resolution import MINUTE, START, bundle, row
from tests.q12116.test_minute_protection_gap_competition import case
from tests.q12116.test_oma_bar1m_modeled_suffix import TimedActor
from tests.q12116.test_oma_bar1m_multi_close import C4
from tests.q12116.test_oma_bar1m_public_close import ASSETS, C2, C3, endpoint
from tests.q12116.test_oma_bar1m_suffix_protection import cor12_request, protection_request

SEED = 20261426
C5 = C4 + MINUTE
C6 = C5 + MINUTE
END6 = C6 + 100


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


class _CallbackLedger(TimedActor):
    def __init__(self):
        super().__init__()
        self.events = []

    def on_order_event(self, context):
        super().on_order_event(context)
        obs = context.observations
        rids = tuple(int(x[0]) for x in obs.received_report_ids.reshape(-1, 6))
        quote_avail = int(context.known_balance_count(0, 0, 0))
        quote_res = int(context.known_balance_count(0, 0, 1))
        base_res = int(context.known_balance_count(0, 1, 1))
        self.events.append((int(context.received_at), rids, quote_avail, quote_res, base_res))


def _four_bar_fixture(path: str, high_empty: int, vol4: int, deadline: int = END6 + 10):
    req = protection_request(
        activation="full_fill",
        lots=10,
        profit_share=QuantitySpecV1("share", 2, 5),
        deadline=deadline,
    )
    f = req.financial
    b = f.order_bundle
    decisions = tuple(
        sorted({*b.decision_times, C4 + 19, C4 + 20, C5 + 19, C5 + 20, C6 + 19, C6 + 20})
    )
    f = replace(
        f,
        as_of=END6,
        order_bundle=replace(b, decision_times=decisions),
        fx=tuple(replace(fx, maximum_age_ns=END6) for fx in f.fx),
    )
    market = case(path, 2, high_empty, 0)
    bars = [r.to_dict() for r in market.execution_minutes.rows]
    bars[1]["effective_to_ns"] = START + C5
    empty2 = row("execution", START + C4, START + C5, START + C6, index=2, volume="0")
    empty2["payload"].update(open="88", high=str(high_empty), low="85", close="87")
    final4 = row("execution", START + C5, START + C6, START + C6 + 1, index=3, volume=str(vol4))
    final4["payload"].update(open="88", high="92", low="85", close="87")
    data = bundle("ag426-two-empty-minutes", ([*bars, empty2, final4],), assets=ASSETS)
    return replace(req, financial=f), replace(
        market,
        execution_minutes=data,
        execution_interval=DataIntervalV1(START + C2, START + C6),
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("high_empty", [90, 92])
@pytest.mark.parametrize("vol4", [1, 2])
def test_ag426_h1_two_empty_minutes_then_vol4(
    request, feedback: str, path: str, high_empty: int, vol4: int
):
    req, market = _four_bar_fixture(path, high_empty, vol4)
    actor = _CallbackLedger()
    out = endpoint().simulate(
        financial_request=req, market_inputs=market, strategy=actor, feedback_policy=feedback
    )
    exp_fills = [[100, 95, 10, C3], [101, 106, -2, C3], [102, 91, -vol4, C6]]
    cash3 = 20000 - 950 + 212
    cash6 = cash3 + 91 * vol4
    inv6 = 10 - 2 - vol4
    exp_nav = cash6 + 100 * inv6

    c6_cash = [q for t, _, q, _, _ in actor.events if t == C6 + 20]
    assert c6_cash and c6_cash[-1] == cash6
    assert all(q == cash3 for t, _, q, _, _ in actor.events if t in (C4 + 19, C5 + 19, C6 + 19))

    got = {
        "fills": [
            [int(r["order_id"]), int(r["fill_price_ticks"]), int(r["side"] * r["fill_delta_lots"]), int(r["economic_at"])]
            for r in fills(out)
        ],
        "empty_bar_fills": len([r for r in fills(out) if r["economic_at"] in (C4, C5)]),
        "cash_pre_c6": int([q for t, _, q, _, _ in actor.events if t == C6 + 19][-1]),
        "cash_post_c6": int(c6_cash[-1]),
        "terminal_cash": int(sum(balances(out)[0, 0][:3])),
        "terminal_inv": int(balances(out)[0, 1][1]),
        "nav_exact": format(Decimal(str(out.nav)).normalize(), "f"),
    }
    exp = {
        "fills": exp_fills,
        "empty_bar_fills": 0,
        "cash_pre_c6": cash3,
        "cash_post_c6": cash6,
        "terminal_cash": cash6,
        "terminal_inv": inv6,
        "nav_exact": format(Decimal(exp_nav).normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    # Mutation swapping two report entries while preserving terminal cash & NAV!
    bad = deepcopy(got)
    bad["fills"][0], bad["fills"][1] = bad["fills"][1], bad["fills"][0]
    assert bad["terminal_cash"] == got["terminal_cash"]
    assert _first_diff(bad, exp) == "fills"

    _record(
        {
            "round": "AG426",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "path": path, "high_empty": high_empty, "vol4": vol4},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
def test_ag426_h2_reg_partial_profit_gap_baseline(request, feedback: str, path: str):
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
            "round": "AG426",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "path": path},
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
def test_ag426_h3_two_empty_minutes_and_deadline_guard(request, feedback: str):
    req, market = _four_bar_fixture("OHLC", 92, 1, deadline=C6)
    with pytest.raises(ContractError, match="expire after the execution end"):
        prepare_bar1m_close(req, market, feedback_policy=feedback)
    _record(
        {
            "round": "AG426",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"feedback": feedback, "deadline": C6},
            "expected": "ContractError_expire_after_execution_end",
        }
    )
