"""AG449. Separate actual cash, liabilities and spendable rebates across quote and depth."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

import pytest

from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.q12116.test_spot_fee_debt_frontier import maker, replay, wallet

SEED = 20261449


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


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("liability", [None, "accrue_interest", "accrue_payable"])
@pytest.mark.parametrize("tier", [0, 1])
@pytest.mark.parametrize("delta", [-1, 0, 1])
def test_ag449_h1_split_next_grant_rebate_and_liability_frontier(
    request, route: str, liability, tier: int, delta: int
):
    step = 500
    n = step + delta
    # Split the next grant after t=5 rebate print into two grants at t=7 (1 lot) and t=9 (3 lots)!
    raw = maker(
        n * step,
        n + 3,
        [(5, n + 2), (7, 1), (9, 3)],
        liability=liability,
        step=step,
        tier=tier,
        route=route,
    )
    out = replay(raw, cut=6)
    again = n >= step + max(tier, 0)
    sales = [(12, 101, n)] + ([(12, 101, 1)] if again else [])
    fees = [-n] + ([tier] if again else [])
    wallet(out, n * step, sales, fees, liability=liability, step=step, volume=True)

    book = balances(out)
    got = {
        "quote_cash": list(book[0, 0][:2]),
        "base_row": list(book.get((0, 1), (0,) * 7)),
        "fill_times": [int(r["economic_at"]) for r in reports(out) if r["report_kind"] == 3],
        "report_fees": [int(x) for x in out.native.order_execution.report_fee_counts.tolist()],
        "nav": int(out.nav),
    }
    owned_end = n * step - n * step + n - ((step + tier) if again else 0)
    # Under `route="depth"`, the replenished remainder rejoins behind 1 refreshed external lot, so
    # the 1-lot print at t=7 consumes external depth and our next fill executes on the 3-lot print at t=9.
    # Under `route="quote"`, quotes report net grants (no external queue), so our next fill executes at t=7!
    exp_second_at = 9 if route == "depth" else 7
    exp = {
        "quote_cash": [20000 + 101 * step * (n + int(again)), 0],
        "base_row": [
            owned_end + 3 * int(bool(liability)),
            0,
            0,
            2 * int(bool(liability)),
            int(liability == "accrue_interest"),
            0,
            int(liability == "accrue_payable"),
        ],
        "fill_times": [5] + ([exp_second_at] if again else []),
        "report_fees": fees,
        "nav": 20000 + 101 * step * (n + int(again)) + 100 * owned_end,
    }
    assert _first_diff(got, exp) is None

    _record({
        "round": "AG449", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"route": route, "liability": liability, "tier": tier, "delta": delta},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("route", ["depth", "quote"])
def test_ag449_h2_reg_single_next_grant_baseline(request, route: str):
    step = 500
    raw = maker(step * step, step + 3, [(5, step + 2), (7, 4)], liability="accrue_interest", step=step, tier=1, route=route)
    out = replay(raw, cut=5)
    wallet(out, step * step, [(12, 101, step)], [-step], liability="accrue_interest", step=step, volume=True)
    _record({
        "round": "AG449", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"route": route},
    })


@pytest.mark.parametrize("mutation", ["prefinanced_rebate", "wrong_payable_bucket"])
def test_ag449_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"fill_times": [5], "base_row": [502, 0, 0, 2, 0, 0, 1]}
    bad = deepcopy(exp)
    if mutation == "prefinanced_rebate":
        bad["fill_times"] = [5, 7]
        assert _first_diff(bad, exp) == "fill_times"
    else:
        bad["base_row"][4] = 1
        bad["base_row"][6] = 0
        assert _first_diff(bad, exp) == "base_row"
    _record({
        "round": "AG449", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
