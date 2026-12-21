"""AG428 independent audit: Halt trailing settlement quote lifetime boundary
(`test_halt_trailing_settlement.py` & `AG380`, built strictly inside AG worktree
— zero cross-tree imports!). Shifts quote `12` (`2` lots @ `100 + side*21`) to
`t=7` or `t=8`, with `maximum_age_ns` right at vs 1 ns below eligibility at
trigger `t=9` (`(at, age) in ((7, 1), (7, 2), (8, 0), (8, 1))`)! Keeps fixing
at `t=9`, flips funding rate sign (`rate in ("0.01", "-0.01")`), adds minimum
fee per fill (`min_fee=1`), compares `commands(result)` vs fills, verifies
5-lot entitlement at `t=9`, cash postings, and cold restore at `cut=9`!

Hypotheses:
  - H1 [new, ENGINE] (16 cases): side in (-1, 1), (at, age) in ((7, 1), (7, 2), (8, 0), (8, 1)),
    rate in ("0.01", "-0.01"), cold restore at `cut=9`.
  - H2 [regression, ENGINE] (4 cases): zero-fee reference `tape(side, 2, 17, cut)`
    subset (side in (-1, 1), cut in (9, 10)).
  - H3 [new, GUARD] (2 cases): `(at=7, age=1)` expires 1 ns before trigger `t=9`
    -> zero fill on quote `12` (`early == 0`), 3 exit lots deferred to `t=20`!

Seed: 20261428.
Route: NativeFinancialStreamSessionV2 / trailing quote lifetime + funding.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import commands, reports
from tests.q12116.test_halt_trailing_settlement import tape
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import _quote, restart
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261428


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


def _build(side: int, at: int, age: int, rate: str, cut: int, *, min_fee: int = 1):
    req = tape(side, 2, 17, cut)
    f = req.financial
    b = f.order_bundle
    quotes = tuple(q for q in b.opportunities if q.liquidity_id != 12)
    if at <= cut:
        q = replace(_quote(12, at, -side, 2, 100 + side * 21), economic_at=5, maximum_age_ns=age)
        quotes = tuple(sorted((*quotes, q), key=lambda x: x.available_at))
    events = tuple(
        replace(e, rate=rate) if e.kind == "funding_payment" else e
        for e in f.carry_bundle.events
    )
    fees = (OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=min_fee),) if min_fee else ()
    return replace(
        req,
        financial=replace(
            f,
            order_bundle=replace(
                b,
                instruments=(replace(b.instruments[0], maker_fees=fees, taker_fees=fees),),
                opportunities=quotes,
            ),
            carry_bundle=CarryBundle(events),
        ),
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("at,age", [(7, 1), (7, 2), (8, 0), (8, 1)])
@pytest.mark.parametrize("rate", ["0.01", "-0.01"])
def test_ag428_h1_quote_age_boundary_rate_sign_and_fee(
    request, side: int, at: int, age: int, rate: str
):
    full = _build(side, at, age, rate, 100, min_fee=1)
    direct = _simulate(full)
    cold = restart(_build(side, at, age, rate, 9, min_fee=1), full)
    assert reports(direct) == reports(cold)
    assert commands(direct) == commands(cold)

    # Trigger at t=9; quote age runs from availability `at` (inclusive: 9 - at <= age).
    early = 2 if (9 - at <= age) else 0
    exp_fills = [[4, 7, 5, 100]]
    if early:
        exp_fills.append([9, 12, early, 100 + side * 21])
    exp_fills.extend([[14, 17, 2, 100 + side * 12], [20, 23, 3 - early, 100 - side * 7]])
    rate_sign = 1 if rate == "0.01" else -1
    exp_funding = -side * rate_sign * 5
    exp_fees = [1] * len(exp_fills)
    exp_nav = 20000 + 21 * early + 24 - 7 * (3 - early) + exp_funding - sum(exp_fees)

    got = {
        "fills": [
            [int(r["economic_at"]), int(r["received_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
            for r in reports(cold) if r["fill_delta_lots"]
        ],
        "entitlement_lots": [int(r["lots"]) for r in _rows(cold, "carry.entitlements")],
        "funding_amount": [int(r["amount"]) for r in _rows(cold, "carry.funding_payments")],
        "fees": [int(x) for x in cold.native.order_execution.report_fee_counts.tolist()],
        "has_reduce_cmd": any(int(c["side"]) == -side for c in commands(cold)),
        "nav_exact": format(Decimal(str(cold.nav)).normalize(), "f"),
    }
    exp = {
        "fills": exp_fills,
        "entitlement_lots": [5 * side],
        "funding_amount": [exp_funding],
        "fees": exp_fees,
        "has_reduce_cmd": True,
        "nav_exact": format(Decimal(exp_nav).normalize(), "f"),
    }
    assert _first_diff(got, exp) is None

    bad = deepcopy(got)
    bad["funding_amount"][0] = -bad["funding_amount"][0]
    assert _first_diff(bad, exp) == "funding_amount"

    _record(
        {
            "round": "AG428",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "at": at, "age": age, "rate": rate, "cut": 9},
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("cut", [9, 10])
def test_ag428_h2_reg_halt_trailing_baseline(request, side: int, cut: int):
    full = tape(side, 2, 17, 100)
    direct = _simulate(full)
    cold = restart(tape(side, 2, 17, cut), full)
    assert reports(direct) == reports(cold)
    assert cold.nav == 20000 + 24 - 21 - side * 5
    _record(
        {
            "round": "AG428",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"side": side, "cut": cut},
        }
    )


@pytest.mark.parametrize("side", [-1, 1])
def test_ag428_h3_quote_expired_by_1ns_not_used(request, side: int):
    out = _simulate(_build(side, 7, 1, "0.01", 100, min_fee=1))
    fill_times = [int(r["economic_at"]) for r in reports(out) if r["fill_delta_lots"]]
    assert fill_times == [4, 14, 20]
    _record(
        {
            "round": "AG428",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"side": side, "at": 7, "age": 1},
            "expected": "stale_quote_1ns_short_skipped",
        }
    )
