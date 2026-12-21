"""AG352 independent audit: Protection cash partition — splits exit into three
parts (TP1 `first` @ 110, TP2 `second` @ 120, stop claiming remainder @ 90)
across `activation in ("first_fill", "parent_terminal_with_fill")`,
`first in (2, 4)`, independent `second in (7, 15, 16, 17, 18, 19)` (covers
`second=7` straddling `8` and `6`, and `20-first + (-1, 0, +1)` truly crossing
the TP2 cap of `20`), and `charge in (1, 3)`. Verifies exact fills, per-fill
fees, total fees, BOTH reserved buckets (`cash_reserved`, `base_reserved`),
realized cash, base held, `nav`, changed/frozen request fields, and real-`got`
mutation.

Hypotheses:
  - H1 [new, ENGINE] (48 cases): activation in ("first_fill", "parent_terminal_with_fill"),
    first in (2, 4), second in (7, 15, 16, 17, 18, 19), charge in (1, 3).
  - H2 [regression, ENGINE] (4 cases): `test_trailing_rebound_respects_the_executed_remainder`
    subset (clip in (1, 4), trigger in (104, 106), rebound=107). Note: overlaps reference subset.
  - H3 [new, GUARD] (2 cases): `test_bar1m_priority_partitions_tp_and_independent_order`
    cold restore parity (feedback in FEEDBACK_POLICIES, volume=15, late=True).

Seed: 20261352.
Route: native Q121 ActualFillBracket + BAR1M lifecycle (WT=True).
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
    request as algo_request,
    run,
    task,
    template,
)
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116 import test_oma_bar1m_lifecycle_protection as minute
from tests.q12116.test_oma_actual_fill_bracket import bracket_request
from tests.q12116.test_order_depth_cash_path import charged
from tests.q12116.test_protection_cash_partition import cold, spot

SEED = 20261352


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


@pytest.mark.parametrize("activation", ["first_fill", "parent_terminal_with_fill"])
@pytest.mark.parametrize("first", [2, 4])
@pytest.mark.parametrize("second", [7, 15, 16, 17, 18, 19])
@pytest.mark.parametrize("charge", [1, 3])
def test_ag352_h1_three_exits_last_tp_boundary(
    request, activation: str, first: int, second: int, charge: int
):
    root = bracket_request(activation)
    book = root.order_bundle
    obs = tuple(
        observation(i, t, p)
        for i, (t, p) in enumerate([(8, 110), (11, 120), (14, 90), (17, 140)], 1)
    )
    quotes = tuple(
        opportunity(i, t, n, side=-1, price=p)
        for i, (t, p, n) in enumerate(
            [(9, 110, first), (12, 120, second), (15, 90, 40), (18, 140, 40)], 2
        )
    )
    book = replace(
        book,
        opportunities=(book.opportunities[0], *quotes),
        algorithm_bundle=replace(book.algorithm_bundle, observations=obs),
    )
    req = charged(replace(root, order_bundle=book), charge)
    assert req.order_bundle.algorithm_bundle.tasks[0].policy.activation == activation
    assert req.order_bundle.opportunities[1].lots == first
    assert req.order_bundle.opportunities[2].lots == second
    out = run(req)

    # TP1 total cap is 10; TP2 total cap is 10 (combined TP1+TP2 cap = 20).
    # At t=9 (110): TP1 takes `first`.
    # At t=12 (120, qty=second): TP1 has priority for remaining `10 - first`;
    # any surplus fills TP2 up to cap 10 (`min(10, max(0, second - tp1_rem))`).
    # At t=15 (90): stop takes 20 free lots immediately; if TP2 still has unfilled
    # lots, stop takes the remaining share `20 - (first + tp1_at_12 + tp2_fill_at_12)`.
    tp1_rem = 10 - first
    tp1_at_12 = min(tp1_rem, second)
    tp2_fill_at_12 = min(10, max(0, second - tp1_rem))
    stop_after_cancel = 20 - (first + tp1_at_12 + tp2_fill_at_12)
    exp_pairs = [
        (100, 40),
        (110, first),
        (120, tp1_at_12),
        (120, tp2_fill_at_12),
        (90, 20),
        (90, stop_after_cancel),
    ]
    exp_pairs = [[p, n] for p, n in exp_pairs if n]
    exp_per_fill = [charge] * len(exp_pairs)
    exp_fees = sum(exp_per_fill)
    exp_cash = 20000 - 4000 + sum(p * n for p, n in exp_pairs[1:]) - exp_fees
    got_per_fill = [int(x) for x in out.native.order_execution.report_fee_counts.tolist()]
    bal_cash = balances(out)[0, 0][:2]
    bal_base = balances(out)[0, 1][:2]
    assert got_per_fill == exp_per_fill
    assert bal_cash == (exp_cash, 0)
    assert bal_base == (0, 0)
    # Two profit orders can trade at the same price. Preserve the order
    # owner even if a swap of IDs would leave fees and cash unchanged.
    actual = fills(out)
    expected_ids = [100, 101, 101]
    if tp2_fill_at_12:
        expected_ids.append(102)
    expected_ids.append(103)
    if stop_after_cancel:
        expected_ids.append(104)
    assert [oid for oid, _, _ in actual] == expected_ids
    got = {
        "fills": [[int(px), int(n)] for _, px, n in actual],
        "per_fill_fees": got_per_fill,
        "fees_total": int(sum(got_per_fill)),
        "tp2_lots": sum(n for oid, _, n in actual if oid == 102),
        "cash": int(bal_cash[0]),
        "cash_reserved": int(bal_cash[1]),
        "base_held": int(bal_base[0]),
        "base_reserved": int(bal_base[1]),
        "nav": int(out.nav),
    }
    exp = {
        "fills": exp_pairs,
        "per_fill_fees": exp_per_fill,
        "fees_total": exp_fees,
        "tp2_lots": int(tp2_fill_at_12),
        "cash": exp_cash,
        "cash_reserved": 0,
        "base_held": 0,
        "base_reserved": 0,
        "nav": exp_cash,
    }
    assert _first_diff(got, exp) is None

    if tp2_fill_at_12:
        wrong_owner = [(101 if oid == 102 else oid, px, n) for oid, px, n in actual]
        bad = deepcopy(got)
        bad["tp2_lots"] = sum(n for oid, _, n in wrong_owner if oid == 102)
        assert _first_diff(bad, exp) == "tp2_lots"

    bad = deepcopy(got)
    bad["nav"] += 1
    assert _first_diff(bad, exp) == "nav"

    _record(
        {
            "round": "AG352",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"activation": activation, "first": first, "second": second, "charge": charge},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("clip", [1, 4])
@pytest.mark.parametrize("trigger", [104, 106])
def test_ag352_h2_reg_trailing_rebound_remainder(request, clip: int, trigger: int):
    policy = AlgorithmTrailing(source="last", distance=TrailingDistance(kind="ticks", value=5))
    spec = task(policy, place=template(style="market", price_ticks=None))
    ticks = tuple(observation(i, 2 * i + 2, p) for i, p in enumerate([100, 110, trigger, 107], 1))
    quotes = (
        opportunity(1, 3, 5),
        opportunity(2, 7, 5, side=-1, price=111),
        opportunity(3, 9, clip, side=-1, price=101),
        opportunity(4, 11, 6, side=-1, price=106),
    )
    res = run(charged(algo_request(spec, observations=ticks, opportunities=quotes), 2))
    expected = [(100, 5)] + ([(101, clip), (106, 5 - clip)] if trigger <= 105 else [])
    spot(res, expected, 2)
    _record(
        {
            "round": "AG352",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"clip": clip, "trigger": trigger},
        }
    )


@pytest.mark.parametrize("feedback", minute.FEEDBACK_POLICIES)
def test_ag352_h3_bar1m_priority_cold_restore_guard(request, feedback: str):
    z = minute
    timed, req, market = z.combined_case(z.amend(total=2, price=106), z.C2 + 14 * z.SECOND, entry_price=115)
    market = replace(z.cor12_market(volume="15"), modeled_lifecycle_policy=market.modeled_lifecycle_policy)
    result, _ = z.execute(req, market, timed, feedback)
    replay = cold(req, market, timed, feedback)
    assert z.facts(replay) == z.facts(result)
    assert replay.native.modeled_bar_path_fills_v1() == result.native.modeled_bar_path_fills_v1()
    _record(
        {
            "round": "AG352",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"feedback": feedback},
        }
    )
