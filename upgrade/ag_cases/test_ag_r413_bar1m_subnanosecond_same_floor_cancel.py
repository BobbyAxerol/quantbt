"""AG413 independent audit: BAR1M same-floor sub-nanosecond rational frontier
(GOAL_AG411_415_VI.md + Codex `07:52:57Z` & `07:59:59Z` REVIEW)!
  - Keeps the default `BAR1M_PATH_PRICE_BAND` prepare guard (`H3`)!
  - Uses synthetic instrument with `upper_price_ticks=2_500_000` (fixed across
    all variants!) via `replace(financial.order_bundle.instruments[0], ...)`.
  - Two OHLC scenarios: `Open=100, limit=101`:
    - `High=200100`: `touch = C2 + 20_000_000_000/200_000 = C2 + 100_000 ns` (EXACT!)
    - `High=200099`: `touch = C2 + 20_000_000_000/199_999 = C2 + 100_000 + 100_000/199_999 ns`
      (SAME `floor=100_000`, strictly LATER by `100_000/199_999 ns`!)
  - Places `cancel` at `99_999`, `100_000`, and `100_001` ns after `Open` (`C2`)
    across both `FEEDBACK_POLICIES` — proving opposite outcomes at EXACTLY
    `cancel = C2 + 100_000` (`High=200100` FILLS, `High=200099` CANCELS!)!
  - Captures FULL ordered callback sequence `(received_at, fill_report_ids, cash)`
    via `_CallbackTraceActor`, asserting cash remains `20_000` strictly BEFORE
    the fill report callback and transitions to `20_000 + limit` AT/AFTER the
    fill report callback (NO set-membership shortcut!).

Hypotheses:
  - H1 [new, ENGINE] (12 cases): feedback in FEEDBACK_POLICIES,
    high in (200100, 200099), offset_ns in (99_999, 100_000, 100_001).
  - H2 [regression, ENGINE] (2 cases): `high=110, limit=108` baseline cancel
    at `ceil(touch) + shift` (`shift in (-1, 0)`).
  - H3 [new, GUARD] (2 cases): default instrument band (`upper_price_ticks`
    unwidened) rejects `high in (200100, 200099)` with `BAR1M_PATH_PRICE_BAND`!

Seed: 20261413.
Route: oma_bar1m_lifecycle + widened synthetic instrument band.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
from math import ceil
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import FEEDBACK_POLICIES, OrderExecutionCommand
from quantbt.planning.bar1m import prepare_bar1m_close
from tests.q12116.test_bar1m_rational_frontier import prices, visit
from tests.q12116.test_oma_bar1m_lifecycle import (
    C2,
    C3,
    ORDER,
    PRE_RECEIPT,
    RECEIPT,
    UPDATE,
    ZERO,
    LifecycleActor,
    balances,
    execute,
    fill_rows,
    lifecycle_request,
    schedule,
)
from tests.q12116.test_oma_bar1m_public_close import endpoint

SEED = 20261413


class _CallbackTraceActor(LifecycleActor):
    def __init__(self, scheduled):
        super().__init__(scheduled)
        self.callbacks: list[tuple[int, tuple[int, ...], int]] = []

    def on_order_event(self, context):
        obs = context.observations
        fill_rids = tuple(
            int(row[0])
            for row, code in zip(
                obs.received_report_ids.reshape(-1, 6),
                obs.received_report_codes.reshape(-1, 2),
                strict=True,
            )
            if int(code[0]) == 3
        )
        cash = int(context.known_balance_count(0, 0))
        self.callbacks.append((int(context.received_at), fill_rids, cash))
        super().on_order_event(context)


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


def _widened_request(submitted):
    req = lifecycle_request(submitted)
    fin = req.financial
    b = fin.order_bundle
    inst0 = replace(b.instruments[0], upper_price_ticks=2_500_000)
    return replace(req, financial=replace(fin, order_bundle=replace(b, instruments=(inst0, *b.instruments[1:]))))


@pytest.mark.parametrize("feedback", FEEDBACK_POLICIES)
@pytest.mark.parametrize("high", [200_100, 200_099])
@pytest.mark.parametrize("offset_ns", [99_999, 100_000, 100_001])
def test_ag413_h1_same_floor_subnanosecond_cancel_frontier(
    request, feedback: str, high: int, offset_ns: int
):
    limit = 101
    touch: Fraction = visit("OHLC", high, limit)
    assert int(touch - C2) == 100_000
    effect = C2 + offset_ns
    hit = int(touch <= effect)
    if offset_ns == 100_000:
        assert hit == (1 if high == 200_100 else 0)

    cancel = OrderExecutionCommand(command_id=UPDATE, action="cancel", order_id=ORDER)
    submitted = schedule(cancel, effect, limit=limit)
    actor = _CallbackTraceActor(submitted)
    result = endpoint().simulate(
        financial_request=_widened_request(submitted),
        market_inputs=prices("OHLC", high),
        strategy=actor,
        feedback_policy=feedback,
    )

    # Strict per-callback causality: cash == 20_000 iff no fill report has been received yet!
    expected_cash_seq_ok = all(
        cash == (20_000 + limit if (hit and len(rids) > 0) else 20_000)
        for _, rids, cash in actor.callbacks
    )
    pre_quotes = sorted({cash for at, _, cash in actor.callbacks if at == PRE_RECEIPT})
    final_cash = actor.callbacks[-1][2] if actor.callbacks else -1

    got = {
        "fills": [list(r) for r in fill_rows(result)],
        "bal_c0": list(balances(result)[0, 0]),
        "bal_c1": list(balances(result)[0, 1]),
        "pre_receipt_quotes": pre_quotes,
        "callback_cash_matches_fill_reports": expected_cash_seq_ok,
        "receipt_final_quote": final_cash,
    }
    exp = {
        "fills": [[1, limit, 1, C3, C3, RECEIPT]] if hit else [],
        "bal_c0": [20_000 + limit * hit, *ZERO[1:]],
        "bal_c1": [1 - hit, *ZERO[1:]],
        "pre_receipt_quotes": [20_000],
        "callback_cash_matches_fill_reports": True,
        "receipt_final_quote": 20_000 + limit * hit,
    }
    assert _first_diff(got, exp) is None

    # Negative mutation on the callback trace causality flag!
    bad = deepcopy(got)
    bad["callback_cash_matches_fill_reports"] = False
    assert _first_diff(bad, exp) == "callback_cash_matches_fill_reports"

    _record(
        {
            "round": "AG413",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "feedback": feedback, "high": high, "limit": limit, "offset_ns": offset_ns,
                "touch_frac": f"{touch.numerator - C2 * touch.denominator}/{touch.denominator}",
                "floor_ns": int(touch - C2),
                "callback_count": len(actor.callbacks),
                "callbacks": [[at, list(rids), c] for at, rids, c in actor.callbacks],
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("shift", [-1, 0])
def test_ag413_h2_reg_small_grid_rational_cancel(request, shift: int):
    touch = visit("OHLC", 110, 108)
    effect = ceil(touch) + shift
    cancel = OrderExecutionCommand(command_id=UPDATE, action="cancel", order_id=ORDER)
    submitted = schedule(cancel, effect, limit=108)
    result, _ = execute(lifecycle_request(submitted), prices("OHLC", 110), submitted, FEEDBACK_POLICIES[0])
    assert fill_rows(result) == ([(1, 108, 1, C3, C3, RECEIPT)] if touch <= effect else [])
    _record(
        {
            "round": "AG413",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"shift": shift},
        }
    )


@pytest.mark.parametrize("high", [200_100, 200_099])
def test_ag413_h3_default_price_band_blocks_wide_high(request, high: int):
    cancel = OrderExecutionCommand(command_id=UPDATE, action="cancel", order_id=ORDER)
    submitted = schedule(cancel, C2 + 100_000, limit=101)
    with pytest.raises(ValueError, match="BAR1M_PATH_PRICE_BAND"):
        prepare_bar1m_close(lifecycle_request(submitted), prices("OHLC", high), feedback_policy=FEEDBACK_POLICIES[0])
    _record(
        {
            "round": "AG413",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"high": high},
            "expected": "BAR1M_PATH_PRICE_BAND",
        }
    )
