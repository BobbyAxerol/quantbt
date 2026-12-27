"""AG616 independent audit: Protection cash partition across two TP levels,
trailing rebound execution remainder, and BAR1M priority vs independent order!

Source fixture: `test_protection_cash_partition.py`.
Prior rounds: none in r300..r545.

Hypotheses:
  - H1a [new, ENGINE] (16 cases): `activation in ("first_fill", "parent_terminal_with_fill")`
    x `first in (1, 3, 9, 10)` x `charge in (1, 3)` verifying TP1/TP2/SL lot
    partition, per-fill fee counts, spot balances, and NAV.
  - H1b [new, ENGINE] (12 cases): `clip in (1, 2, 4)` x `trigger in (104, 105, 106)`
    x `rebound in (107, 130)` verifying trailing rebound never sells more than
    residual unexecuted lots and never triggers unarmed exits.
  - H2 [regression, ENGINE] (4 cases): `bar1m_priority_partitions_tp_and_independent_order`
    for `feedback in FEEDBACK_POLICIES` x `volume in (11, 15)` (`late=True`)
    verifying warm/cold checkpoint parity.
  - H3 [new, GUARD] (2 cases): `bar1m_priority` at `volume in (11, 21)` (`late=False`)
    verifying exact TP1 release & replacement lock counts.

Seed: 20261616.
Route: native order algorithms + Bar1MCloseStreamV1.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import (
    AlgorithmTrailing,
    TrailingDistance,
    balances,
    observation,
    opportunity,
    request as make_request,
    run,
    task,
    template,
)
from tests.liquidity_q12109.test_public_depth import fills
import tests.q12116.test_oma_bar1m_lifecycle_protection as minute
from tests.q12116.test_oma_actual_fill_bracket import bracket_request
from tests.q12116.test_order_depth_cash_path import charged
from tests.q12116.test_protection_cash_partition import cold, spot

SEED = 20261616


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return f"{path}(type:{type(a).__name__}!={type(b).__name__})"
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rows = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rows.append({
            "round": "AG616",
            "test_id": rec["test_id"],
            "kind": "regression" if hyp == "H2" else "new",
            "layer": "GUARD" if hyp == "H3" else "ENGINE",
            "params": rec["params"],
            "clock": rec["clock"],
            "currency": "native_ticks",
            "got": rec["got"],
            "exp": rec["exp"],
            "fills": rec.get("fills", []),
            "exits": rec.get("exits", []),
            "raw_row_count": rec.get("raw_row_count", 0),
            "raw_total_lots": rec.get("raw_total_lots", 0),
            "branch_evidence": rec["branch_evidence"],
        })
        wpath.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


@pytest.mark.parametrize("activation", ["first_fill", "parent_terminal_with_fill"])
@pytest.mark.parametrize("first", [1, 3, 9, 10])
@pytest.mark.parametrize("charge", [1, 3])
def test_ag616_h1a_two_tp_vs_oco_stop(request, activation: str, first: int, charge: int):
    root = bracket_request(activation)
    book = root.order_bundle
    obs = tuple(
        observation(i, t, p)
        for i, (t, p) in enumerate([(8, 110), (11, 120), (14, 90), (17, 140)], 1)
    )
    quotes = tuple(
        opportunity(i, t, n, side=-1, price=p)
        for i, (t, p, n) in enumerate(
            [(9, 110, first), (12, 120, 10), (15, 90, 40), (18, 140, 40)], 2
        )
    )
    book = replace(
        book,
        opportunities=(book.opportunities[0], *quotes),
        algorithm_bundle=replace(book.algorithm_bundle, observations=obs),
    )
    out = run(charged(replace(root, order_bundle=book), charge))
    expected_pairs = [
        (p, n)
        for p, n in [
            (100, 40),
            (110, first),
            (120, 10 - first),
            (120, first),
            (90, 20),
            (90, 10 - first),
        ]
        if n
    ]
    spot(out, expected_pairs, charge)
    actual_fills = [list(r) for r in fills(out)]
    cash_exp = 20000 - 4000 + sum(p * n for p, n in expected_pairs[1:]) - charge * len(expected_pairs)
    got = {
        "pairs": [[px, lots] for _, px, lots in actual_fills],
        "cash": int(balances(out)[0, 0][0]),
        "fees": [int(x) for x in out.native.order_execution.report_fee_counts],
    }
    exp = {
        "pairs": [list(x) for x in expected_pairs],
        "cash": cash_exp,
        "fees": [charge] * len(expected_pairs),
    }
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["cash"] += 1
    assert _first_diff(mut, exp) == "root.cash"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1a",
        "params": {"activation": activation, "first": first, "charge": charge},
        "clock": {"activation": activation},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.cash"},
    })


@pytest.mark.parametrize("clip", [1, 2, 4])
@pytest.mark.parametrize("trigger", [104, 105, 106])
@pytest.mark.parametrize("rebound", [107, 130])
def test_ag616_h1b_trailing_rebound_remainder(
    request, clip: int, trigger: int, rebound: int
):
    policy = AlgorithmTrailing(
        source="last", distance=TrailingDistance(kind="ticks", value=5)
    )
    spec = task(policy, place=template(style="market", price_ticks=None))
    ticks = tuple(observation(i, 2 * i + 2, p) for i, p in enumerate([100, 110, trigger, rebound], 1))
    quotes = (
        opportunity(1, 3, 5),
        opportunity(2, 7, 5, side=-1, price=111),
        opportunity(3, 9, clip, side=-1, price=101),
        opportunity(4, 11, 6, side=-1, price=rebound - 1),
    )
    out = run(charged(make_request(spec, observations=ticks, opportunities=quotes), 2))
    expected_pairs = [(100, 5)] + ([(101, clip), (rebound - 1, 5 - clip)] if trigger <= 105 else [])
    spot(out, expected_pairs, 2)
    actual_fills = [list(r) for r in fills(out)]
    got = {"pairs": [[px, lots] for _, px, lots in actual_fills], "nav": int(out.nav)}
    cash_exp = 20000 - 500 + sum(p * n for p, n in expected_pairs[1:]) - 2 * len(expected_pairs)
    held_exp = 5 - sum(n for _, n in expected_pairs[1:])
    exp = {"pairs": [list(x) for x in expected_pairs], "nav": cash_exp + held_exp * 100}
    assert _first_diff(got, exp) is None
    mut = deepcopy(got)
    mut["nav"] += 1
    assert _first_diff(mut, exp) == "root.nav"
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H1b",
        "params": {"clip": clip, "trigger": trigger, "rebound": rebound},
        "clock": {"armed": trigger <= 105},
        "got": got,
        "exp": exp,
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[2] for r in actual_fills),
        "branch_evidence": {"mut_check": "root.nav"},
    })


@pytest.mark.parametrize("feedback", minute.FEEDBACK_POLICIES)
@pytest.mark.parametrize("volume", [11, 15])
def test_ag616_h2_regression_bar1m_priority(request, feedback: str, volume: int):
    z = minute
    timed, req, market = z.combined_case(z.amend(total=2, price=106), z.C2 + 14 * z.SECOND, entry_price=115)
    market = replace(z.cor12_market(volume=str(volume)), modeled_lifecycle_policy=market.modeled_lifecycle_policy)
    out, actor = z.execute(req, market, timed, feedback)
    replay = cold(req, market, timed, feedback)
    assert z.facts(replay) == z.facts(out)
    assert replay.native.modeled_bar_path_fills_v1() == out.native.modeled_bar_path_fills_v1()
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in z.fills(out)]
    budget = volume - 10
    exp_fills = [[z.ENTRY, 10, 95]]
    for key, qty in ((z.ENTRY + 1, 4), (z.ORDER, 2)):
        done = min(qty, budget)
        if done:
            exp_fills.append([key, done, 106])
        budget -= done
    stop_q = min(budget, 6)
    if stop_q:
        exp_fills.append([z.ENTRY + 2, stop_q, 91])
    if stop_q < 6:
        exp_fills.append([z.ENTRY + 2, 1, 100])
    assert _first_diff(actual_fills, exp_fills) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H2",
        "params": {"feedback": feedback, "volume": volume},
        "clock": {"regression": "bar1m_priority"},
        "got": {"fills": actual_fills, "nav": int(out.nav)},
        "exp": {"fills": exp_fills, "nav": 20000 - 950 + sum(q * p for _, q, p in exp_fills[1:]) + (12 - sum(q for _, q, _ in exp_fills[1:])) * 100},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"regression": True},
    })


@pytest.mark.parametrize("volume", [11, 21])
def test_ag616_h3_bar1m_release_lock_guard(request, volume: int):
    z = minute
    feedback = z.FEEDBACK_POLICIES[0]
    timed, req, market = z.combined_case(z.amend(total=2, price=106), z.EARLY, entry_price=115)
    market = replace(z.cor12_market(volume=str(volume)), modeled_lifecycle_policy=market.modeled_lifecycle_policy)
    out, _ = z.execute(req, market, timed, feedback)
    actual_fills = [[int(r["order_id"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])] for r in z.fills(out)]
    profit = sum(q for oid, q, _ in actual_fills if oid == z.ENTRY + 1)
    released = 4 - profit
    changes = [
        [int(r["order_id"]), int(r["report_kind"]), int(r["working_count"])]
        for r in z.reports(out)
        if (r["order_id"] == z.ENTRY + 1 and r["report_kind"] == 7) or r["order_id"] == z.ENTRY + 3
    ]
    exp_changes = [[z.ENTRY + 1, 7, 0], [z.ENTRY + 3, 1, released]] if released else []
    assert _first_diff(changes, exp_changes) is None
    _emit({
        "test_id": request.node.nodeid,
        "role": os.environ.get("AG_ROLE", "unknown"),
        "hypothesis": "H3",
        "params": {"volume": volume},
        "clock": {"guard": "release_and_lock"},
        "got": {"changes": changes, "released": released},
        "exp": {"changes": exp_changes, "released": 4 if volume == 11 else 0},
        "fills": actual_fills,
        "raw_row_count": len(actual_fills),
        "raw_total_lots": sum(r[1] for r in actual_fills),
        "branch_evidence": {"guard": f"volume:{volume}"},
    })
