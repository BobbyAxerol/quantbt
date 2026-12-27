"""AG395. Split fees after the first maker sale already crossed the tier threshold."""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import fills, place
from tests.q12116.test_spot_fee_debt_frontier import competing, maker, replay, wallet

SEED = 20261395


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


@pytest.mark.parametrize("split", [False, True])
@pytest.mark.parametrize("threshold", [100, 102])
@pytest.mark.parametrize("units", [301, 302, 303])
def test_ag395_h1_split_fill_with_mid_tier_upgrade_and_restore(
    request, split: bool, threshold: int, units: int
):
    # Competing sibling FOK (1 lot @ 101 -> turnover 101) arrives at t=6,
    # strictly BETWEEN first fill (t=5) and second fill (t=7) on symbol 0!
    prints = ([(5, 1), (7, 1)] if split else [(5, 2)]) + [(9, 2)]
    raw = maker(units, 4, prints, charge=1, tier=2, route="depth")
    raw = competing(
        raw, threshold, place(15, 6, lots=1, price=101, tif="fok"),
        ((-1, 101, 2),), different_base=True,
    )
    out = replay(raw, 6)

    actual_fills = fills(out)
    got_maker_lots = [int(n) for oid, _, n in actual_fills if oid == 12]
    got_sib_lots = [int(n) for oid, _, n in actual_fills if oid == 15]
    got_fees = [int(x) for x in out.native.order_execution.report_fee_counts.tolist()]
    got_nav = format(Decimal(str(out.nav)).normalize(), "f")

    # Independent sequential ledger oracle (step=100, base min_fee=1, upgraded tier fee=2 at vol>=threshold):
    owned = units
    vol = 0
    cash = 20000
    exp_maker_lots = []
    exp_fees = []
    pending_events = sorted([(t, "print", n) for t, n in prints] + [(6, "sib", 1)])
    rem_demand = 4
    for _, kind, qty in pending_events:
        if kind == "sib":
            cash -= 101
            vol += 101
        else:
            unit_fee = 2 if vol >= threshold else 1
            take = min(qty, rem_demand)
            # Can only fill as many lots as owned - unit_fee >= take * 100
            max_take = max(0, (owned - unit_fee) // 100)
            fill_n = min(take, max_take)
            if fill_n > 0:
                owned -= fill_n * 100 + unit_fee
                cash += 101 * fill_n * 100
                vol += 101 * fill_n * 100
                rem_demand -= fill_n
                exp_maker_lots.append(fill_n)
                exp_fees.append(unit_fee)

    exp_nav = str(Decimal(cash + 100 * (owned + 1)))
    got = {
        "maker_lots": got_maker_lots,
        "sibling_lots": got_sib_lots,
        "report_fees": got_fees,
        "bal_cash": int(balances(out)[0, 0][0]),
        "bal_base_total": int(sum(balances(out)[0, 1][:2])),
        "nav_exact": got_nav,
    }
    exp = {
        "maker_lots": exp_maker_lots,
        "sibling_lots": [1],
        "report_fees": exp_fees,
        "bal_cash": cash,
        "bal_base_total": owned + 3,
        "nav_exact": exp_nav,
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["report_fees"][0] += 1
    assert _first_diff(bad, exp) == "report_fees"

    _record(
        {
            "round": "AG395",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"split": split, "threshold": threshold, "units": units, "cut": 6},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("split", [False, True])
@pytest.mark.parametrize("units", [301, 302, 303])
def test_ag395_h2_reg_minimum_charged_per_fill(request, split: bool, units: int):
    prints = ([(5, 1), (6, 1)] if split else [(5, 2)]) + [(9, 2)]
    out = replay(maker(units, 4, prints, charge=1, route="depth"), 6)
    lots = ([1, 1] if split else [2]) + [1] * (units >= 302 + int(split))
    wallet(out, units, [(12, 101, n) for n in lots], [1] * len(lots))
    _record(
        {
            "round": "AG395",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"split": split, "units": units},
        }
    )


@pytest.mark.parametrize("fee", [1, 2])
def test_ag395_h3_tier_upgrade_one_quantum_short_cancels_seller(request, fee: int):
    raw = maker(100, 2, [(8, 4)], tier=fee)
    raw = competing(
        raw, 100, place(15, 5, lots=1, price=101, tif="fok"),
        ((-1, 101, 2),), different_base=True,
    )
    out = replay(raw, 5)
    assert balances(out)[0, 1][1] == 0
    assert next(r for r in orders(out) if r["order_id"] == 12)["working"] == 0
    assert [(r["reason"], r["economic_at"]) for r in reports(out) if r["order_id"] == 12 and r["reason"]] == [
        ("NO_TRADABLE_REMAINDER", 5)
    ]
    _record(
        {
            "round": "AG395",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"fee": fee},
            "expected": "NO_TRADABLE_REMAINDER_at_t5",
        }
    )
