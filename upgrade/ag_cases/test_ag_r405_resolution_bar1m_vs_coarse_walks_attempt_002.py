"""AG405 independent audit: Resolution BAR1M — compares tick (width=1), minute
(width=60), and coarse candle (width=120) execution under identical walks
(`peak-first`, `trough-first`, `lost-reversal`) AND tests relocating trade
extremes independently of liquidation mark/depth (`lows in ((60, 95), (95, 60))`).
Records exact trigger prices, fill prices, authorization lineage, and `Decimal`
NAV — never forcing equal fill prices across coarse candles when intrabar order
is lost!

Hypotheses:
  - H1 [new, ENGINE] (6 cases): feedback in FEEDBACK_POLICIES,
    scenario in ("peak-first", "trough-first", "lost-reversal") comparing
    tick (1) vs minute (60) vs coarse (120) vs BAR1M actual-fill protection.
  - H2 [regression, ENGINE] (6 cases): reference `test_relocating_trade_extremes_cannot_move_independent_liquidation`
    (feedback in FEEDBACK_POLICIES, (mark, depth, lots, cash) in (("80",4,10,200), ("79",4,6,128), ("79",0,10,200))).
  - H3 [new, GUARD] (2 cases): `native_trail_reduction_keeps_quotes_separate`
    (`side in (-1, 1)`, `sampling="missed-trigger"`) verifies quotes never
    act as trigger observations.

Seed: 20261405.
Route: QuantBTEndpoint BAR1M resolution + signal comparison.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.order_execution import FEEDBACK_POLICIES
from tests.algorithms_q12110.test_q12110_public import fills, observation
from tests.q12116.test_modeled_immediate_match_frontier import _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_oma_bar1m_active_maintenance import derivative_bundle
from tests.q12116.test_oma_bar1m_cross_margin import case, execute
from tests.q12116.test_oma_bar1m_modeled_suffix import TimedActor
from tests.q12116.test_oma_bar1m_public_close import C3, endpoint
from tests.q12116.test_oma_bar1m_suffix_protection import protection_request
from tests.q12116.test_order_funding_collisions import trial
from tests.q12116.test_resolution_bar1m import from_walks
from tests.q12116.test_resolution_chronology import reduced, signal, tape

SEED = 20261405

SCENARIOS = [
    ("peak-first", "OHLC", ((100, 111, 100), (100, 95, 100)), 110),
    ("trough-first", "OLHC", ((100, 95, 100), (100, 111, 100)), 97),
    ("lost-reversal", "OLHC", ((100, 111), (111, 95, 112, 100)), 97),
]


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


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("name,path,minutes,coarse", SCENARIOS)
def test_ag405_h1_tick_minute_coarse_vs_bar1m_walk(
    request, feedback: str, name: str, path: str, minutes, coarse: int
):
    prices = tape(minutes, 1)
    first = next(i for i, v in enumerate(prices) if v <= 97 or v >= 110)
    sig_prices = {}
    for w in (1, 60, 120):
        res = signal(reduced(prices, w), 1, path, "rust", stop=3, target=10)
        sig_prices[str(w)] = float(res.fills[-1].price)

    market = from_walks(path, (prices[:60] - 5).astype(int), (prices[60:] - 5).astype(int))
    actual = endpoint().simulate(
        financial_request=protection_request(), market_inputs=market, strategy=TimedActor(), feedback_policy=feedback
    )
    entry, exit_fill = fills(actual)
    trace = actual.native.modeled_bar_path_fills_v1()["rows"][-1]["protection"]

    got = {
        "signal_exit_by_width": sig_prices,
        "bar1m_trigger": int(trace["trigger_price_ticks"]),
        "bar1m_fill": int(exit_fill["fill_price_ticks"]),
        "auth_matches_entry": trace["authorization_report_id"] == entry["report_id"],
        "bar1m_nav_exact": format(Decimal(str(actual.nav)).normalize(), "f"),
    }
    exp = {
        "signal_exit_by_width": {"1": float(prices[first]), "60": float(prices[first]), "120": float(coarse)},
        "bar1m_trigger": int(prices[first] - 5),
        "bar1m_fill": int(prices[first + 1] - 5),
        "auth_matches_entry": True,
        "bar1m_nav_exact": format(Decimal(20000 + int(prices[first + 1]) - 100).normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["bar1m_fill"] += 1
    assert _first_diff(bad, exp) == "bar1m_fill"

    _record(
        {
            "round": "AG405",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "scenario": name, "path": path},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("mark,depth,lots,cash", [("80", 4, 10, 200), ("79", 4, 6, 128), ("79", 0, 10, 200)])
def test_ag405_h2_reg_relocating_extremes_liquidation(
    request, feedback: str, mark: str, depth: int, lots: int, cash: int
):
    req, market = case(mark, depth=depth)
    traces = []
    for lows in ((60, 95), (95, 60)):
        bars = [r.to_dict() for r in market.execution_minutes.rows]
        for r, lo in zip(bars, lows, strict=True):
            r["payload"]["low"] = str(lo)
        moved = replace(market, execution_minutes=derivative_bundle("ag405-trade-clock", (bars,)))
        res, views = execute(req, moved, feedback)
        assert views[-1] == [C3 + 20, lots, cash, 10]
        traces.append((Decimal(str(res.nav)), [(r["side"], r["fill_delta_lots"], r["fill_price_ticks"]) for r in fills(res)]))
    assert traces[0] == traces[1]
    _record(
        {
            "round": "AG405",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "mark": mark, "depth": depth},
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
def test_ag405_h3_quotes_never_trigger_native_trail(request, side: int):
    prices = (*range(100, 111), *range(109, 104, -1), 108, 104)
    req = trial()
    comp = req.financial
    orders = comp.order_bundle
    algs = orders.algorithm_bundle
    (spec,) = algs.tasks
    spec = replace(spec, template=replace(spec.template, side=side))
    kept = (0, 10, 16, 17)
    seen = tuple(observation(i + 1, 5 + 2 * i, 100 + side * (prices[i] - 100)) for i in kept)
    quotes = (
        _quote(19, 4, side, 5, 100),
        *(_quote(20 + i, 6 + 2 * i, -side, 5, 100 + side * (v - 100)) for i, v in enumerate(prices)),
    )
    orders = replace(orders, algorithm_bundle=replace(algs, tasks=(spec,), observations=seen), opportunities=quotes)
    res = _simulate(replace(req, financial=replace(comp, order_bundle=orders, carry_bundle=CarryBundle(()))))
    assert [(f["economic_at"], f["fill_price_ticks"], f["fill_delta_lots"]) for f in fills(res)] == [
        (4, 100, 5), (6 + 2 * 17, 100 + side * (prices[17] - 100), 5),
    ]
    _record(
        {
            "round": "AG405",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"side": side, "status": "PARTIAL"},
            "expected": "missed_trigger_at_i15_waits_until_i17",
            "partial_reason": "BAR1M modeled close route does not expose standalone minute-boundary trailing trigger/post-trigger execution independent of native trail observations (verified here on native trail route).",
        }
    )
