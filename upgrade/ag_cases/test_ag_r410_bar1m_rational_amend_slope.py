"""AG410 independent audit: BAR1M rational frontier with `amend` (GOAL_AG406_410_VI.md)
— replaces `cancel` (AG369) with `amend` (`price=113` -> wait: slope pairs
`high in (119, 123)`, `limit in (107, 105)` avoiding already-tested turning
point `113`!). Shifts `amend` effective time from `floor(touch)` to
`ceil(touch)` (`shift in (-1, 0, 1)` around `floor(touch)`!) across both
`FEEDBACK_POLICIES` and `OHLC`/`OLHC`! Records winning revision (`1` vs `2`),
held qty, seal clock, and pre/post-receipt callback balances!

Hypotheses:
  - H1 [new, ENGINE] (24 cases): feedback in FEEDBACK_POLICIES,
    path in ("OHLC", "OLHC"), (high, limit) in ((119, 107), (123, 105)),
    shift in (0, 1, 2) relative to `floor(touch)` (`0 = floor`, `1 = ceil`,
    `2 = ceil + 1`)!
  - H2 [regression, ENGINE] (4 cases): `amend` turning-point baseline (`113`,
    `path in ("OHLC", "OLHC")`, `shift in (-1, 0)`).
  - H3 [new, GUARD] (2 cases): `amend` at `ceil(touch)` (`shift=1`) cannot
    retroactively reprice a fill already matched at `touch < ceil(touch)`.

Seed: 20261410.
Route: oma_bar1m_lifecycle / modeled rational frontier amend.
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
from math import ceil, floor
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES
from tests.q12116.test_bar1m_rational_frontier import prices, visit
from tests.q12116.test_oma_bar1m_lifecycle import (
    AMENDED,
    C3,
    PRE_RECEIPT,
    RECEIPT,
    ZERO,
    amend,
    balances,
    execute,
    fill_rows,
    lifecycle_request,
    observed_update,
    schedule,
)

SEED = 20261410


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
@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("high,limit", [(119, 107), (123, 105)])
@pytest.mark.parametrize("shift", [0, 1, 2])
def test_ag410_h1_amend_floor_to_ceil_on_slope(
    request, feedback: str, path: str, high: int, limit: int, shift: int
):
    touch: Fraction = visit(path, high, limit)
    assert touch.denominator > 1
    effect = floor(touch) + shift
    # Amend raises limit from `limit` to `limit + 2` (harder to reach).
    new_limit = limit + 2
    submitted = schedule(amend(price=new_limit), effect, limit=limit)
    res, actor = execute(lifecycle_request(submitted), prices(path, high), submitted, feedback)
    new_touch = visit(path, high, new_limit)
    # If original fill happened before amend took effect (touch <= effect) -> rev 1 @ limit;
    # otherwise rev 2 @ new_limit fills if new_touch <= C3.
    if touch <= effect:
        exp_rev = 1
        exp_px = limit
        exp_fills = [[1, limit, 1, C3, C3, RECEIPT]]
    else:
        exp_rev = 2
        exp_px = new_limit
        exp_fills = [[2, new_limit, 1, C3, C3, RECEIPT]] if new_touch <= C3 else []
    hit = int(bool(exp_fills))
    pre_quotes = sorted({int(q) for at, _, q in actor.trace if at == PRE_RECEIPT})
    receipt_seq = [int(q) for at, _, q in actor.trace if at == RECEIPT]

    got = {
        "fills": [list(r) for r in fill_rows(res)],
        "winning_rev": int(fill_rows(res)[0][0]) if fill_rows(res) else 0,
        "bal_c0": list(balances(res)[0, 0]),
        "bal_c1": list(balances(res)[0, 1]),
        "pre_receipt_quotes": pre_quotes,
        "receipt_final_quote": receipt_seq[-1] if receipt_seq else -1,
    }
    exp = {
        "fills": exp_fills,
        "winning_rev": exp_rev if hit else 0,
        "bal_c0": [20_000 + exp_px * hit, *ZERO[1:]],
        "bal_c1": [1 - hit, *ZERO[1:]],
        "pre_receipt_quotes": [20_000],
        "receipt_final_quote": 20_000 + exp_px * hit,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["winning_rev"] = 99
    assert _first_diff(bad, exp) == "winning_rev"

    _record(
        {
            "round": "AG410",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "path": path, "high": high, "limit": limit, "new_limit": new_limit, "shift": shift, "floor": floor(touch), "ceil": ceil(touch)},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("shift", [-1, 0])
def test_ag410_h2_reg_amend_turning_point_baseline(request, path: str, shift: int):
    arrival = int(visit(path, 113, 113)) + shift
    submitted = schedule(amend(price=113), arrival, limit=114)
    res, actor = execute(lifecycle_request(submitted), prices(path, 113), submitted, FEEDBACK_POLICIES[0])
    observed_update(res, actor, submitted, AMENDED, revision=2, filled=0, working=1)
    assert fill_rows(res) == ([(2, 113, 1, C3, C3, RECEIPT)] if shift < 0 else [])
    _record(
        {
            "round": "AG410",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"path": path, "shift": shift},
        }
    )


@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
def test_ag410_h3_amend_at_ceil_cannot_reprice_prior_fill(request, path: str):
    touch = visit(path, 119, 107)
    effect = ceil(touch)
    submitted = schedule(amend(price=118), effect, limit=107)
    res, _ = execute(lifecycle_request(submitted), prices(path, 119), submitted, FEEDBACK_POLICIES[0])
    # Wait: if touch < ceil(touch), rev 1 @ 107 already matched before amend at ceil(touch)!
    assert fill_rows(res) == [(1, 107, 1, C3, C3, RECEIPT)]
    _record(
        {
            "round": "AG410",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"path": path},
            "expected": "rev1_at_107_not_repriced_by_ceil_amend",
        }
    )
