"""AG446. Align native decision times with target ingress at t11, t12 and t13.
Keep unaligned clocks as negative controls. The main matrix has 54 configurations."""
from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path

from dataclasses import replace

import pytest

from quantbt.alpha_portfolio import NettedTargetBatchV1
from quantbt.core.carry import CarryEvent
from tests.q12116.test_shared_ioc_capacity_clock import book_rows, execute, fill_rows
from tests.q12116.test_shared_netting import PX, market as mk_market, request as mk_request, run as mk_run
from tests.test_mac_p11_joint import _opportunity, _qualified_request

SEED = 20261446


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


def _execute_at_when(cash: int, when: int, *, volume: int, charge: int, reverse: bool):
    def target(at, a, b):
        return NettedTargetBatchV1(
            decision_at=at, reference_received_at=at - 1, expires_at=at + 7,
            reference_ticks=PX, limit_ticks=PX, targets=(("A", a), ("B", b)),
        )

    pair = (mk_market(0, target(3, 14, -4)), mk_market(1, target(when, 6, 4)))
    events = ()
    if charge:
        events = (
            CarryEvent(601, "funding_entitlement", (0, 0, volume), 9, 9, 701, 0, reference="100"),
            CarryEvent(602, "funding_payment", (601,), 10, 10, 701, 1,
                       rate="0.01" if charge > 0 else "-0.01", received_at=22, causes=(601,)),
        )
    req = mk_request(cash=cash, liquidity=volume, fee=1, carry=events)
    b = req.financial.order_bundle
    # Replace pinned t=12 in order_bundle.decision_times with `when` so virtual book clocks align!
    new_times = tuple(when if t == 12 else t for t in b.decision_times)
    last = replace(_opportunity(2, at=when + 1, symbol=1, side=1, price=PX, lots=10), maximum_age_ns=2)
    req = _qualified_request(
        replace(req.financial, order_bundle=replace(b, decision_times=new_times, opportunities=(b.opportunities[0], last)))
    )
    actor, result = mk_run(req, pair[::-1] if reverse else pair)
    return actor, result, actor.financial_attribution(result)


@pytest.mark.parametrize("volume", [4, 9])
@pytest.mark.parametrize("when", [11, 12, 13])
@pytest.mark.parametrize("gap", [-1, 0, 1])
@pytest.mark.parametrize("charge", [-1, 0, 1])
def test_ag446_h1_volume_4_9_when_11_12_13_funding_frontier(
    request, volume: int, when: int, gap: int, charge: int
):
    reverse = (gap == 0) or (when == 13 and gap == 1)
    first_req = 20 * volume + 1 + volume * charge
    cash = first_req + 201 + gap
    actor, result, proof = _execute_at_when(cash, when, volume=volume, charge=charge, reverse=reverse)

    second = 10 if gap >= 0 else 0
    exp_fills = [[200000, 5, volume, 100]]
    if second:
        exp_fills.append([200002, when + 2, 10, 100])
    exp_fees = 1 + int(bool(second))
    exp_nav = cash - exp_fees - volume * charge
    exp_im = 20 * (volume + second)
    (unit,) = result.native.risk_summary()["actual"]["units"]

    funding_0 = []
    if charge:
        (bill,) = proof[0].funding
        funding_0 = [
            int(bill.fixing_at),
            int(bill.economic_at),
            int(bill.received_at),
            [[k, int(v)] for k, v in bill.entitled_lots],
            [[k, int(v)] for k, v in bill.amount_counts],
        ]
    exp_funding_0 = (
        [9, 10, 22, [["A", 4 + volume], ["B", -4]], [["A", -(4 + volume) * charge], ["B", 4 * charge]]]
        if charge else []
    )

    got = {
        "fills": [list(r) for r in fill_rows(result)],
        "outstanding": {int(k): list(v) for k, v in actor.outstanding_target_times.items()},
        "acct0": {k: int(v.lots) for k, v in actor.accounts[0].items()},
        "acct1": {k: int(v.lots) for k, v in actor.accounts[1].items()},
        "transfer_lots": int(actor.internal_transfers[0][0].lots),
        "fees": int(sum(r["count"] for r in book_rows(result, "account.fees"))),
        "funding_0": funding_0,
        "funding_1_empty": not proof[1].funding,
        "nav": int(result.nav),
        "im": int(unit["initial_margin"]),
    }
    exp = {
        "fills": exp_fills,
        "outstanding": {0: [], 1: []},
        "acct0": {"A": 4 + volume, "B": -4},
        "acct1": {"A": 6, "B": 4} if second else {"A": 0, "B": 0},
        "transfer_lots": 4,
        "fees": exp_fees,
        "funding_0": exp_funding_0,
        "funding_1_empty": True,
        "nav": exp_nav,
        "im": exp_im,
    }
    assert _first_diff(got, exp) is None

    _record({
        "round": "AG446", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"volume": volume, "when": when, "gap": gap, "charge": charge, "reverse": reverse},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("cash", [200, 342, 402])
def test_ag446_h2_reg_released_ioc_capacity_baseline(request, cash: int):
    _, res_t, _ = execute(cash, 3)
    _, res_l, _ = execute(cash, 12, reverse=True)
    first = [(200000, 5, 7, 100)] if cash >= 201 else []
    assert fill_rows(res_t) == first + ([(200002, 5, 10, 100)] if cash >= 402 else [])
    assert fill_rows(res_l) == first + ([(200002, 14, 10, 100)] if cash >= 342 else [])
    _record({
        "round": "AG446", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"cash": cash},
    })


@pytest.mark.parametrize("mutation", ["flip_admission", "wrong_im", "unaligned_when_11", "unaligned_when_13"])
def test_ag446_h3_negative_oracle_mutations(request, mutation: str):
    if mutation in ("unaligned_when_11", "unaligned_when_13"):
        bad_when = 11 if mutation == "unaligned_when_11" else 13
        with pytest.raises(ValueError, match="each native decision must identify every bound virtual book"):
            execute(282, bad_when, volume=4, charge=0)
        _record({
            "round": "AG446", "test_id": request.node.nodeid, "kind": "new",
            "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation, "when": bad_when},
            "expected": "ValueError:each native decision must identify every bound virtual book",
        })
        return
    exp = {"fills": [[200000, 5, 4, 100]], "im": 80, "nav": 281}
    bad = deepcopy(exp)
    if mutation == "flip_admission":
        bad["fills"].append([200002, 14, 10, 100])
        assert _first_diff(bad, exp) == "fills"
    else:
        bad["im"] = 280
        assert _first_diff(bad, exp) == "im"
    _record({
        "round": "AG446", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
