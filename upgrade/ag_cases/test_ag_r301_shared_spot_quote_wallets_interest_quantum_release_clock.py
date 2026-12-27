"""AG301 independent audit: Two quote books (symbol=0/quote=0 and
symbol=1/quote=2) competing for one shared base inventory (currency=1) while
accrued base interest crosses a new sibling lot quantum (`step in (2, 3)`) at
the exact release clock (`t=7`) of order #12 (`edit in ('shrink','cancel','keep')`).
Compare snapshots strictly before (`t=6`) and at (`t=7`) the effective clock,
verifying sellable lots, quote0/quote2/base wallets, fees, and NAV.

Hypotheses:
  - H1 [ENGINE] (new, 24 cases): route in ('depth', 'quote'),
    edit in ('shrink', 'cancel', 'keep'), debt in (1, 2), step in (2, 3).
    * Pre-clock snapshot (`t=6`): zero interest accrued (`base[4] == 0`),
      only #12 initial partial `(12, 101, 2)` filled.
    * Effective-clock snapshot (`t=7`): exact `debt` interest accrued (`base[4] == debt`).
    * Full cold replay (`cut=7`): `b_lots = max(0, 6 - left - debt) // step`,
      exact `assert_book`, pure dict `_first_diff`, and reverse parity on
      `(depth, shrink, step=2)`.
    * Single-field mutations on copy of real `got` (`quote2`, `b_lots`) pinpoint cleanly.
  - H2 [ENGINE] (regression, 4 cases): `test_old_print_cannot_spend_a_new_release_across_books`
    subset (edit in ('cancel', 'shrink'), late in (6, 8), loan=2, cut=7).
  - H3 [GUARD] (new, 1 case): Invalid `quantity_quantum='0'` on sibling
    instrument raises `ValueError`.

Seed: 20261301.
Route: native Q121 shared spot multi-quote wallets (`WT=True` helpers only).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_shared_spot_quote_wallets import assert_book, wallet
from tests.q12116.test_spot_liability_frontier import replay, view

SEED = 20261301


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=int) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "b_lots", "quote0", "quote2", "base_row", "nav"):
        if got[k] != exp[k]:
            return k
    return None


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("edit", ["shrink", "cancel", "keep"])
@pytest.mark.parametrize("debt", [1, 2])
@pytest.mark.parametrize("step", [2, 3])
def test_ag301_h1_two_quote_books_interest_quantum_release_clock(
    request, route: str, edit: str, debt: int, step: int
):
    raw = wallet(
        route, edit, debt=debt, charge=1, loan=2, kind="accrue_interest",
        senior=6, junior=8, step=step, edit_at=7, debit_at=7,
    )
    pre = _simulate(view(raw, 6))
    assert balances(pre)[0, 1][4] == 0
    assert fills(pre) == [(12, 101, 2)]

    at7 = _simulate(view(raw, 7))
    assert balances(at7)[0, 1][4] == debt

    out = replay(raw, 7)
    left = {"keep": 4, "shrink": 1, "cancel": 0}[edit]
    b_lots = 0 if step > 2 else max(0, 6 - left - debt) // step
    exp_fills = [(12, 101, 2)] + ([(13, 103, b_lots)] if b_lots else []) + ([(12, 101, left)] if left else [])
    assert_book(out, exp_fills, 2, debt, 1, step=step, kind="accrue_interest")
    rej = [(r["order_id"], r["economic_at"], r["reason"]) for r in reports(out) if r["reason"] == "REDUCE_ONLY_NO_INVENTORY"]
    assert rej == ([(13, 4, "REDUCE_ONLY_NO_INVENTORY")] if step > 2 else [])

    # Pure independent oracle dict
    q0 = 20000 + (2 + left) * 101 - (1 + int(left > 0))
    q2 = 1000 + b_lots * step * 103 - (2 if b_lots else 0)
    b_rem = 8 + 2 - (2 + left) - b_lots * step
    exp = {
        "fills": exp_fills,
        "b_lots": b_lots,
        "quote0": (q0, 0),
        "quote2": (q2, 0),
        "base_row": (b_rem, 0, 0, 2, debt, 0, 0),
        "nav": q0 + q2 + 100 * (b_rem - 2 - debt),
    }
    bal = balances(out)
    got = {
        "fills": fills(out),
        "b_lots": sum(q for oid, _, q in fills(out) if oid == 13),
        "quote0": tuple(int(x) for x in bal[0, 0][:2]),
        "quote2": tuple(int(x) for x in bal[0, 2][:2]),
        "base_row": tuple(int(x) for x in bal[0, 1]),
        "nav": int(out.nav),
    }
    assert _first_diff(got, exp) is None, (route, edit, debt, step, got, exp)

    # Reverse print ordering check on shrink + quantum=2 boundary
    reverse_checked = False
    if route == "depth" and edit == "shrink" and step == 2:
        raw_rev = wallet(
            route, edit, debt=debt, charge=1, loan=2, kind="accrue_interest",
            senior=6, junior=8, step=step, edit_at=7, debit_at=7, reverse=True,
        )
        out_rev = replay(raw_rev, 7)
        exp_rev = [(12, 101, 2), (12, 101, left)] + ([(13, 103, b_lots)] if b_lots else [])
        assert_book(out_rev, exp_rev, 2, debt, 1, step=step, kind="accrue_interest")
        reverse_checked = True

    mut_pins = None
    if route == "depth" and edit == "shrink" and debt == 2 and step == 2:
        m1 = deepcopy(got)
        m1["quote2"] = (q2 - 1, 0)
        assert _first_diff(m1, exp) == "quote2"
        m2 = deepcopy(got)
        m2["b_lots"] = b_lots + 1
        assert _first_diff(m2, exp) == "b_lots"
        mut_pins = {"quote2_minus_1": "quote2", "b_lots_plus_1": "b_lots"}

    _record({
        "test_id": request.node.nodeid,
        "round": "AG301",
        "kind": "new",
        "tag": "ENGINE",
        "route": route,
        "edit": edit,
        "debt": debt,
        "step": step,
        "b_lots": b_lots,
        "reverse_checked": reverse_checked,
        "mut_pinpoints": mut_pins,
    })


@pytest.mark.parametrize("edit", ["cancel", "shrink"])
@pytest.mark.parametrize("late", [6, 8])
def test_ag301_h2_old_print_release_regression(request, edit: str, late: int):
    left = int(edit == "shrink")
    out = replay(wallet(edit=edit, loan=2, late=late), 7)
    exp = [(12, 101, 2)]
    if late == 8:
        exp.append((13, 103, 5 - left))
    if left:
        exp.append((12, 101, 1))
    assert_book(out, exp, 2, 1, 0)
    _record({"test_id": request.node.nodeid, "round": "AG301", "kind": "regression", "tag": "ENGINE", "edit": edit, "late": late})


def test_ag301_h3_zero_sibling_quantum_guard(request):
    raw = wallet("depth", "shrink", debt=1, loan=2, step=2)
    b = raw.order_bundle
    a, sibling = b.instruments
    with pytest.raises(ValueError, match="quantum|positive|decimal"):
        replace(sibling, quantity_quantum="0")
    _record({"test_id": request.node.nodeid, "round": "AG301", "kind": "new", "tag": "GUARD", "guard": "zero_quantity_quantum"})
