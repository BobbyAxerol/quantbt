"""AG394. Base fees, interest and lot sizes on two spot books."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import fills
from tests.q12116.test_order_depth_cash_path import fee
from tests.q12116.test_shared_spot_quote_wallets import assert_book, wallet
from tests.q12116.test_spot_liability_frontier import replay

SEED = 20261394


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


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize("edit", ["keep", "shrink"])
@pytest.mark.parametrize("step", [2, 3])
@pytest.mark.parametrize("reverse", [False, True])
def test_ag394_h1_lot_step_with_base_fee_after_shrink(
    request, route: str, edit: str, step: int, reverse: bool
):
    raw = wallet(route, edit=edit, senior=4, step=step, loan=2, charge=0, reverse=reverse, kind="accrue_interest")
    b = raw.order_bundle
    a, second = b.instruments
    charges = (fee(1, 1),)
    second = replace(second, maker_fees=charges, taker_fees=charges)
    raw = replace(raw, order_bundle=replace(b, instruments=(a, second)))
    out = replay(raw, 7)

    # Opening base=8 + loan=2 - interest=1 => 7 owned spendable before t5 partial.
    # Book A sells 2 at t5. Remaining senior claim on A: 2 (keep) or 1 (shrink to total 3).
    # Spendable left = 5 - senior. With base_fee=1 charged on B, B can sell max (5 - senior - 1) // step lots!
    senior = 2 if edit == "keep" else 1
    b_lots = max(0, (5 - senior - 1) // step)
    tail = [(13, 103, b_lots)] if b_lots else []
    if senior:
        tail = ([(12, 101, senior)] + tail) if reverse else (tail + [(12, 101, senior)])
    expected = [(12, 101, 2)] + tail

    # Reconstruct exact balances independently:
    assert_book(out, expected, 2, 1, 0, step=step, kind="accrue_interest", base_fee=1 if b_lots else 0)
    w = balances(out)
    cash = [20000, 10, 1000]
    for oid, px, lots in expected:
        sym = oid - 12
        amt = lots * (step if sym else 1)
        cash[1] -= amt
        cash[2 * sym] += amt * px
        if sym:
            cash[1] -= 1
    got = {
        "fills": [list(x) for x in fills(out)],
        "w0": list(w[0, 0][:2]),
        "w1": list(w[0, 1][:2]),
        "w2": list(w[0, 2][:2]),
        "nav_exact": format(Decimal(str(out.nav)).normalize(), "f"),
    }
    exp = {
        "fills": [list(x) for x in expected],
        "w0": [cash[0], 0],
        "w1": [cash[1], 0],
        "w2": [cash[2], 0],
        "nav_exact": format(Decimal(cash[0] + cash[2] + 100 * (cash[1] - 3)).normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["w1"][0] += 1
    assert _first_diff(bad, exp) == "w1"

    _record(
        {
            "round": "AG394",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"route": route, "edit": edit, "step": step, "reverse": reverse},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("route", ["quote", "depth"])
@pytest.mark.parametrize("step", [2, 3])
def test_ag394_h2_reg_sibling_lot_grid_baseline(request, route: str, step: int):
    raw = wallet(route, senior=4, step=step, loan=2, charge=1, reverse=False)
    out = replay(raw, 7)
    last = [(13, 103, 3 // step), (12, 101, 2)]
    assert_book(out, [(12, 101, 2), *last], 2, 1, 1, step=step)
    _record(
        {
            "round": "AG394",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"route": route, "step": step},
        }
    )


@pytest.mark.parametrize("route", ["quote", "depth"])
def test_ag394_h3_odd_remainder_stays_idle_not_pledged(request, route: str):
    raw = wallet(route, edit="keep", senior=4, step=3, loan=2, charge=0, reverse=False, kind="accrue_interest")
    b = raw.order_bundle
    a, second = b.instruments
    second = replace(second, maker_fees=(fee(1, 1),), taker_fees=(fee(1, 1),))
    raw = replace(raw, order_bundle=replace(b, instruments=(a, second)))
    out = replay(raw, 7)
    # 5 - 2(senior) - 1(base_fee) = 2 < step(3) -> B cannot fill!
    assert all(oid != 13 for oid, _, _ in fills(out))
    _record(
        {
            "round": "AG394",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"route": route},
            "expected": "book_b_zero_fill_when_remainder_lt_step",
        }
    )
