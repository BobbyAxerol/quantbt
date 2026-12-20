"""AG328 independent audit: Shared netted IOC capacity clock — IOC #1 exhausts
symbol-0 depth (`volume=7`) and returns surplus IM for 3 unfilled lots. Swaps
the funding payment clock (`pay_at=14` vs `15`) across IOC #2 execution at 14,
with decision at 12 and a fixed depth clock at 13, testing exact minimum fee (`1` vs `3`), 1-cent
cash boundary (`gap in (-1, 0, 1)`), fill allocations, funding proof, NAV, IM,
and single-field mutation on real `got`.

Hypotheses:
  - H1 [new, ENGINE] (24 cases): order_mode in (fund_at_ioc2_exec, fund_after_ioc2_exec),
    charge in (-1, 1), fee in (1, 3), gap in (-1, 0, 1).
    Independent oracle reconciles fills, owner positions, funding proof, fees,
    NAV, initial_margin, and mutates real `got`.
  - H2 [regression, ENGINE] (4 cases): `test_joint_commitments_and_released_ioc_capacity`
    subset (cash in (200, 201, 341, 342)).
  - H3 [new, GUARD] (2 cases): `gap=-1` at `when=12` cleanly rejects IOC #2
    without touching `accounts[1]` or NAV.

Seed: 20261328.
Route: native Q121 SharedNettingV1 + NettedTargetBatchV1 (WT=True).
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.alpha_portfolio import NettedTargetBatchV1
from quantbt.core.carry import CarryEvent
from tests.q12116.test_shared_ioc_capacity_clock import execute
from tests.q12116.test_shared_netting import PX, book_rows, fill_rows, market, request, run
from tests.test_mac_p11_joint import _opportunity, _qualified_request

SEED = 20261328


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(got: dict, exp: dict):
    for k in ("fills", "fees_total", "nav", "initial_margin", "acc1_a"):
        if got[k] != exp[k]:
            return k
    return None


def _execute_swapped(cash: int, when: int, pay_at: int, *, volume: int = 7, charge: int = 1, fee: int = 1):
    def target(at: int, a: int, b: int):
        return NettedTargetBatchV1(
            decision_at=at,
            reference_received_at=at - 1,
            expires_at=at + 7,
            reference_ticks=PX,
            limit_ticks=PX,
            targets=(("A", a), ("B", b)),
        )

    pair = (market(0, target(3, 14, -4)), market(1, target(when, 6, 4)))
    events = (
        CarryEvent(601, "funding_entitlement", (0, 0, volume), 9, 9, 701, 0, reference="100"),
        CarryEvent(
            602,
            "funding_payment",
            (601,),
            pay_at,
            pay_at,
            701,
            1,
            rate="0.01" if charge > 0 else "-0.01",
            received_at=22,
            causes=(601,),
        ),
    )
    req = request(cash=cash, liquidity=volume, fee=fee, carry=events)
    b = req.financial.order_bundle
    last = replace(
        _opportunity(2, at=when + 1, symbol=1, side=1, price=PX, lots=10),
        maximum_age_ns=2,
    )
    req = _qualified_request(
        replace(req.financial, order_bundle=replace(b, opportunities=(b.opportunities[0], last)))
    )
    actor, result = run(req, pair)
    return actor, result, actor.financial_attribution(result)


@pytest.mark.parametrize("order_mode", ["fund_at_ioc2_exec", "fund_after_ioc2_exec"])
@pytest.mark.parametrize("charge", [-1, 1])
@pytest.mark.parametrize("fee", [1, 3])
@pytest.mark.parametrize("gap", [-1, 0, 1])
def test_ag328_h1_swap_funding_and_depth_clocks_min_fee_frontier(
    request, order_mode: str, charge: int, fee: int, gap: int
):
    volume = 7
    when = 12
    # IOC #2 decision is t=12, depth opportunity arrives at when+1=13, and execution/admission occurs at when+2=14.
    # Test the exact 1-ns boundary: pay_at=14 (seen at exec_at=14) vs pay_at=15 (strictly after exec_at=14).
    pay_at = 14 if order_mode == "fund_at_ioc2_exec" else 15
    fund_seen_at_ioc2 = pay_at <= when + 2
    first_cost = 20 * volume + fee + (volume * charge if fund_seen_at_ioc2 else 0)
    ioc2_req = 200 + fee
    cash = first_cost + ioc2_req + gap

    actor, result, proof = _execute_swapped(
        cash, when, pay_at, volume=volume, charge=charge, fee=fee
    )
    second = 10 if gap >= 0 else 0
    exp_fills = [[200000, 5, volume, 100]]
    if second:
        exp_fills.append([200002, when + 2, 10, 100])
    exp_fees = fee * (1 + bool(second))
    # Final NAV always includes the posted payment (pay_at <= 20) regardless of IOC #2 timing.
    exp_nav = cash - exp_fees - volume * charge
    exp_im = 20 * (volume + second)
    (unit,) = result.native.risk_summary()["actual"]["units"]

    got = {
        "fills": [list(x) for x in fill_rows(result)],
        "fees_total": int(sum(r["count"] for r in book_rows(result, "account.fees"))),
        "nav": int(result.nav),
        "initial_margin": int(unit["initial_margin"]),
        "acc1_a": int(actor.accounts[1]["A"].lots),
    }
    exp = {
        "fills": exp_fills,
        "fees_total": exp_fees,
        "nav": exp_nav,
        "initial_margin": exp_im,
        "acc1_a": 6 if second else 0,
    }
    assert _first_diff(got, exp) is None

    (bill,) = proof[0].funding
    assert (bill.fixing_at, bill.economic_at, bill.received_at) == (9, pay_at, 22)
    assert bill.entitled_lots == (("A", 4 + volume), ("B", -4))

    bad = deepcopy(got)
    bad["nav"] += 1
    assert _first_diff(bad, exp) == "nav"

    _record(
        {
            "round": "AG328",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {
                "order_mode": order_mode,
                "pay_at": pay_at,
                "when": when,
                "charge": charge,
                "fee": fee,
                "gap": gap,
            },
            "got": got,
            "exp": exp,
        }
    )


@pytest.mark.parametrize("cash", [200, 201, 341, 342])
def test_ag328_h2_reg_released_ioc_capacity(request, cash: int):
    actor, result, _ = execute(cash, 12, reverse=True)
    first = [(200000, 5, 7, 100)] if cash >= 201 else []
    expected = first + ([(200002, 14, 10, 100)] if cash >= 342 else [])
    assert fill_rows(result) == expected
    assert result.nav == cash - len(expected)
    assert actor.accounts[0]["B"].lots == -4
    _record(
        {
            "round": "AG328",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "tag": "ENGINE",
            "seed": SEED,
            "params": {"cash": cash},
        }
    )


@pytest.mark.parametrize("charge", [-1, 1])
def test_ag328_h3_short_1_unit_rejects_second_ioc(request, charge: int):
    cash = 20 * 7 + 1 + 7 * charge + 201 - 1
    actor, result, _ = execute(cash, 12, volume=7, charge=charge)
    assert fill_rows(result) == [(200000, 5, 7, 100)]
    assert {k: v.lots for k, v in actor.accounts[1].items()} == {"A": 0, "B": 0}
    assert result.nav == cash - 1 - 7 * charge
    _record(
        {
            "round": "AG328",
            "test_id": request.node.nodeid,
            "kind": "new",
            "tag": "GUARD",
            "seed": SEED,
            "params": {"charge": charge},
        }
    )
