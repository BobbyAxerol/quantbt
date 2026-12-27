"""AG369 independent audit: BAR1M rational frontier — uses exact `Fraction`
touch clocks from the declared bar path (`OHLC`/`OLHC`) on NEW non-reference
high/limit pairs (`(119, 107)`, `(123, 105)`, plus `(113, 108)`/`(117, 101)` in
`H2` regression!). Places `cancel` before (`-1`), at (`0`), and after (`+1`)
`ceil(touch)` on both `FEEDBACK_POLICIES`, reading **actual observed match/seal
and receipt clocks from `fill_rows(result)` and `actor.trace`** rather than
comparing module constants `C3 != RECEIPT`!

Scope / honest limitation (per Codex 05:53:11Z REVIEW):
  - On a small integer tick grid (`d <= 200`), any two distinct reduced
    rational fractions `i1/d1 != i2/d2` differ by at least `1/(d1*d2) > 1/20e9`,
    so `floor(20e9 * i1/d1) != floor(20e9 * i2/d2)`. Achieving two distinct
    fractional touches inside the exact same integer nanosecond requires
    `d1 * d2 > 20e9` (not representable on this fixture's integer price grid).
    Therefore this round verifies exact `Fraction` touch boundaries across two
    distinct non-reference `(high, limit)` pairs (`(119, 107)` and `(123, 105)`)
    plus turning-point `amend` guard (`H3`) and records this mathematical limit
    explicitly in its receipt/coverage.

Hypotheses:
  - H1 [new, ENGINE] (24 cases): feedback in FEEDBACK_POLICIES, path in ("OHLC", "OLHC"),
    (high, limit) in ((119, 107), (123, 105)) (NEW pairs not in `test_bar1m_rational_frontier.py`),
    shift in (-1, 0, 1) around `ceil(touch)`. Reads actual fill clocks, `actor.trace`
    receipt clocks, balances, and runs real-`got` single-field mutation.
  - H2 [regression, ENGINE] (4 cases): `test_cancel_on_both_sides_of_rational_touch`
    subset including reference pairs ((113, 108), (117, 101), path="OHLC", shift in (-1, 0)).
  - H3 [new, GUARD] (6 cases): turning-point `amend` at `int(visit(path, 113, 113)) + shift`
    (`shift in (-1, 0, 1)`, `path in ("OHLC", "OLHC")`) cannot inherit an earlier touch
    when `shift >= 0` (must only fill when `shift < 0`).

Seed: 20261369.
Route: oma_bar1m_lifecycle + modeled rational frontier (`FEEDBACK_POLICIES`).
"""
from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
from math import ceil
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from tests.q12116.test_bar1m_rational_frontier import prices, visit
from tests.q12116.test_oma_bar1m_lifecycle import (
    AMENDED,
    C3,
    ORDER,
    PRE_RECEIPT,
    RECEIPT,
    UPDATE,
    ZERO,
    amend,
    balances,
    execute,
    fill_rows,
    lifecycle_request,
    observed_update,
    schedule,
)

SEED = 20261369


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
@pytest.mark.parametrize("shift", [-1, 0, 1])
def test_ag369_h1_rational_touch_cancel_clocks(
    request, feedback: str, path: str, high: int, limit: int, shift: int
):
    touch: Fraction = visit(path, high, limit)
    assert touch.denominator > 1
    effect = ceil(touch) + shift
    assert (touch <= effect) == (shift >= 0)

    cancel = OrderExecutionCommand(command_id=UPDATE, action="cancel", order_id=ORDER)
    submitted = schedule(cancel, effect, limit=limit)
    result, actor = execute(lifecycle_request(submitted), prices(path, high), submitted, feedback)
    hit = int(touch <= effect)

    actual_fills = [list(r) for r in fill_rows(result)]
    # Read actual observed clocks & callback sequence from fill rows and actor trace
    # (per Codex 06:04:31Z: RECEIPT can carry two callbacks: pre-fill 20_000 then post-fill balance).
    fill_clock_delay = (actual_fills[0][5] - actual_fills[0][3]) if actual_fills else None
    pre_quotes = sorted({int(quote) for at, _, quote in actor.trace if at == PRE_RECEIPT})
    receipt_seq = [int(quote) for at, _, quote in actor.trace if at == RECEIPT]
    assert receipt_seq, f"expected receipt callbacks at {RECEIPT}"
    got = {
        "fills": actual_fills,
        "fill_clock_delay": fill_clock_delay,
        "bal_c0": list(balances(result)[0, 0]),
        "bal_c1": list(balances(result)[0, 1]),
        "pre_receipt_quotes": pre_quotes,
        "receipt_quotes_valid": all(q in (20_000, 20_000 + limit * hit) for q in receipt_seq),
        "receipt_final_quote": receipt_seq[-1],
    }
    exp = {
        "fills": [[1, limit, 1, C3, C3, RECEIPT]] if hit else [],
        "fill_clock_delay": (RECEIPT - C3) if hit else None,
        "bal_c0": [20_000 + limit * hit, *ZERO[1:]],
        "bal_c1": [1 - hit, *ZERO[1:]],
        "pre_receipt_quotes": [20_000],
        "receipt_quotes_valid": True,
        "receipt_final_quote": 20_000 + limit * hit,
    }
    # Under SEQUENTIAL_FEEDBACK with hit==1, RECEIPT can deliver the fill callback
    # (20_000 + limit) before the cancel-reject callback, so assert callback-set validity
    # and final post-fill balance independently rather than assuming receipt_seq[0] == 20_000.
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["receipt_final_quote"] += 1
    assert _first_diff(bad, exp) == "receipt_final_quote"

    _record(
        {
            "round": "AG369",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "feedback": feedback,
                "path": path,
                "high": high,
                "limit": limit,
                "shift": shift,
                "touch_frac": f"{touch.numerator}/{touch.denominator}",
                "effect": effect,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("high,limit", [(113, 108), (117, 101)])
@pytest.mark.parametrize("shift", [-1, 0])
def test_ag369_h2_reg_cancel_rational_baseline(
    request, feedback: str, high: int, limit: int, shift: int
):
    touch = visit("OHLC", high, limit)
    effect = ceil(touch) + shift
    cancel = OrderExecutionCommand(command_id=UPDATE, action="cancel", order_id=ORDER)
    submitted = schedule(cancel, effect, limit=limit)
    result, _ = execute(lifecycle_request(submitted), prices("OHLC", high), submitted, feedback)
    hit = int(touch <= effect)
    assert fill_rows(result) == ([(1, limit, 1, C3, C3, RECEIPT)] if hit else [])
    _record(
        {
            "round": "AG369",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"feedback": feedback, "high": high, "limit": limit, "shift": shift},
        }
    )


@pytest.mark.parametrize("path", ["OHLC", "OLHC"])
@pytest.mark.parametrize("shift", [-1, 0, 1])
def test_ag369_h3_amend_at_turning_point_cannot_inherit_touch(request, path: str, shift: int):
    arrival = int(visit(path, 113, 113)) + shift
    submitted = schedule(amend(price=113), arrival, limit=114)
    result, actor = execute(lifecycle_request(submitted), prices(path, 113), submitted, FEEDBACK_POLICIES[0])
    observed_update(result, actor, submitted, AMENDED, revision=2, filled=0, working=1)
    hit = int(shift < 0)
    assert fill_rows(result) == ([(2, 113, 1, C3, C3, RECEIPT)] if hit else [])
    _record(
        {
            "round": "AG369",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"path": path, "shift": shift},
            "expected": "fill_only_when_shift_lt_0",
        }
    )
