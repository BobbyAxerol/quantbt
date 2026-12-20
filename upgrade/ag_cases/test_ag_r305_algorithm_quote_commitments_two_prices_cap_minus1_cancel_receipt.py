"""AG305 independent audit: Algorithm quote commitments across two fills at
DIFFERENT prices (`100` @ `t=3`, chase reprice to `103` @ `t=6`, fill #2 @ `t=9`),
testing initial budget cap boundary (`offset in (-1, 0, 1)` around exact 2-fill
cost `203 + 2*per_fee`; note: `AlgorithmChase` route has no post-fill target
cap amendment, so H1a distinguishes initial cap vs lot cap), plus a competing
rival order claiming cash around release/receipt (`short in (0, 1)` edge!) and
explicitly tagged TWAP release/receipt regression (`H2b`).

Hypotheses:
  - H1a [ENGINE] (new, 24 cases): unit in UNITS, fee in (1, 3),
    offset in (-1, 0, 1), cut in (3, 7).
    * Pure independent oracle separating quote commitment (`actual_filled_count`),
      lot count (`actual_entry_fill_lots`), and actual cash spent (`sum(px*n + fee)`).
    * Cold restore parity at cuts 3 and 7.
    * Single-field mutations on copy of real `got` (`actual_filled_count`,
      `actual_cash_paid`) pinpoint cleanly.
  - H1b [ENGINE] (new, 8 cases): Rival order #17 contending for released cash
    with `fee in (1, 3)`, `short in (0, 1)`, `unit in UNITS` across cold restore
    (`cut=3`, `end=5`), proving exact 1-unit cash boundary decides who gets filled
    (`INSUFFICIENT_NATIVE_CURRENCY` on rival #17 iff `short == 1`).
  - H2 [ENGINE] (regression, 8 cases): `test_twap_new_child_gets_only_released_quote`
    subset (unit in UNITS, fee in (1, 3), delay in (0, 10), cut=11).
  - H3 [GUARD] (new, 1 case): Zero `demand_count` raises `ValueError`.

Seed: 20261305.
Route: native Q121 `AlgorithmChase` / `AlgorithmSlicing` (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import commands, orders, reports, template
from tests.q12116.test_algorithm_quote_commitments import UNITS, bid, both, buy, reconcile, trade
from tests.q12116.test_depth_definition_epoch import _audited as depth
from tests.q12116.test_literal_fok_chase import _records
from tests.q12116.test_native_maintenance_price_grid import _simulate

SEED = 20261305


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("actual_filled_count", "actual_entry_fill_lots", "actual_cash_paid", "working", "terminal_remainder"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("unit", UNITS)
@pytest.mark.parametrize("fee", [1, 3])
@pytest.mark.parametrize("offset", [-1, 0, 1])
@pytest.mark.parametrize("cut", [3, 7])
def test_ag305_h1a_two_price_fills_exact_cap_vs_minus1_restore(
    request, unit: str, fee: int, offset: int, cut: int
):
    per_fee = fee if unit == "quote_fee_inclusive" else 0
    target = 203 + 2 * per_fee + offset
    events = (bid(1, 1, 100), trade(2, 3, 2, 100), bid(3, 6, 103), trade(4, 9, 5, 103))
    raw = buy(unit, target, 8, fee, books=events, chase=True)

    exp_fills = [(100, 100, 1)] if offset < 0 else [(100, 100, 1), (100, 103, 1)]
    exp_spent = sum(px * n + per_fee for _, px, n in exp_fills)
    exp_cash_paid = sum(px * n + fee for _, px, n in exp_fills)
    exp_lots = len(exp_fills)

    exp_held = (100 + fee) if offset < 0 else 0
    for out in both(raw, cut, 11):
        row = reconcile(out, unit, target, fee, exp_fills, exp_held)
        (order,) = orders(out)
        got = {
            "actual_filled_count": int(row["actual_filled_count"]),
            "actual_entry_fill_lots": int(row["actual_entry_fill_lots"]),
            "actual_cash_paid": 20000 - exp_held - int(out.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"]),
            "working": int(order["working"]),
            "terminal_remainder": int(order["terminal_remainder"]),
        }
        exp = {
            "actual_filled_count": exp_spent,
            "actual_entry_fill_lots": exp_lots,
            "actual_cash_paid": exp_cash_paid,
            "working": target - exp_spent,
            "terminal_remainder": 0,
        }
        assert _first_diff(got, exp) is None, (unit, fee, offset, cut, got, exp)
        if offset < 0:
            assert "QUANTITY_MINIMUM" in [r["reason"] for r in reports(out) if r["reason"]]

    mut_pins = None
    if unit == "quote_fee_inclusive" and fee == 1 and offset == -1 and cut == 7:
        m1 = deepcopy(got)
        m1["actual_filled_count"] += 1
        assert _first_diff(m1, exp) == "actual_filled_count"
        m2 = deepcopy(got)
        m2["actual_cash_paid"] += 1
        assert _first_diff(m2, exp) == "actual_cash_paid"
        mut_pins = {"actual_filled_count": "actual_filled_count", "actual_cash_paid": "actual_cash_paid"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG305",
        "kind": "new",
        "tag": "ENGINE",
        "unit": unit,
        "fee": fee,
        "offset": offset,
        "cut": cut,
        "actual_filled_count": got["actual_filled_count"],
        "actual_cash_paid": got["actual_cash_paid"],
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("unit", UNITS)
@pytest.mark.parametrize("fee", [1, 3])
@pytest.mark.parametrize("short", [0, 1])
def test_ag305_h1b_rival_cash_contention_exact_1unit_edge(
    request, unit: str, fee: int, short: int
):
    each = 100 + fee
    opening = 3 * each - short
    raw = buy(
        unit, 505, 2, fee,
        books=(bid(), trade(2, 3, 2), trade(3, 5, 4)),
        chase=True, rival=True, opening=opening,
    )
    for out in both(raw, 3, 5):
        exp = [(100, 100, 1), (100, 100, 1)] + ([] if short else [(17, 100, 1)])
        reconcile(out, unit, 505, fee, exp, 0, opening)
        assert [r["order_id"] for r in reports(out) if r["reason"] == "INSUFFICIENT_NATIVE_CURRENCY"] == ([17] if short else [])
    _record({
        "test_id": request.node.nodeid,
        "round": "AG305",
        "kind": "new",
        "tag": "ENGINE",
        "unit": unit,
        "fee": fee,
        "short": short,
        "rival_filled": short == 0,
    })


@pytest.mark.parametrize("unit", UNITS)
@pytest.mark.parametrize("fee", [1, 3])
@pytest.mark.parametrize("delay", [0, 10])
def test_ag305_h2_twap_released_quote_regression(
    request, unit: str, fee: int, delay: int
):
    per_fee = fee if unit == "quote_fee_inclusive" else 0
    target = 400 + 3 * per_fee
    raw = buy(
        unit, target, 2, fee, delay=delay,
        books=(bid(), trade(2, 3, 2), trade(3, 4, 1), trade(4, 16, 4)),
    )
    for out in both(raw, 11, 29):
        row = reconcile(out, unit, target, fee, [(100, 100, 1), (100, 100, 1), (101, 100, 2)], 0)
        exp_cmds = [(100, 2, target)]
        if delay == 10:
            exp_cmds.append((100, 12, None))
        exp_cmds.append((101, max(12, 4 + delay), 200 + per_fee))
        if delay == 10:
            exp_cmds.append((101, 24, None))
        assert [(c["order_id"], c["requested_at"], c["demand_count"]) for c in commands(out)] == exp_cmds
        assert row["known_filled_count"] == target
    _record({"test_id": request.node.nodeid, "round": "AG305", "kind": "regression", "tag": "ENGINE", "unit": unit, "fee": fee, "delay": delay})


def test_ag305_h3_zero_demand_guard(request):
    with pytest.raises(ValueError, match="demand_count"):
        template(demand_unit="quote_fee_inclusive", demand_count=0)
    _record({"test_id": request.node.nodeid, "round": "AG305", "kind": "new", "tag": "GUARD", "guard": "zero_quote_demand"})
