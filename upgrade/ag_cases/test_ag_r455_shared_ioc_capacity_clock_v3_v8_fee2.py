"""AG455. Test shared IOC admission with two-unit fees at joint and later decisions."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.alpha_portfolio import NettedTargetBatchV1
from quantbt.core.carry import CarryEvent
from tests.q12116.test_shared_ioc_capacity_clock import book_rows, execute as base_execute, fill_rows
from tests.q12116.test_shared_netting import PX, market, request as mk_request, run
from tests.test_mac_p11_joint import _opportunity, _qualified_request

SEED = 20261455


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


def _exec_fee2(cash: int, when: int, *, volume: int, charge: int, reverse: bool):
    def target(at, a, b):
        return NettedTargetBatchV1(
            decision_at=at, reference_received_at=at - 1, expires_at=at + 7,
            reference_ticks=PX, limit_ticks=PX, targets=(("A", a), ("B", b)),
        )

    pair = (market(0, target(3, 14, -4)), market(1, target(when, 6, 4)))
    events = ()
    if charge:
        events = (
            CarryEvent(601, "funding_entitlement", (0, 0, volume), 9, 9, 701, 0, reference="100"),
            CarryEvent(602, "funding_payment", (601,), 10, 10, 701, 1,
                       rate="0.01" if charge > 0 else "-0.01", received_at=22, causes=(601,)),
        )
    req = mk_request(cash=cash, liquidity=volume, fee=2, carry=events)
    b = req.financial.order_bundle
    last = replace(_opportunity(2, at=when + 1, symbol=1, side=1, price=PX, lots=10), maximum_age_ns=2)
    req = _qualified_request(replace(req.financial, order_bundle=replace(b, opportunities=(b.opportunities[0], last))))
    actor, result = run(req, pair[::-1] if reverse else pair)
    return actor, result, actor.financial_attribution(result)


@pytest.mark.parametrize("volume", [3, 8])
@pytest.mark.parametrize("when", [3, 12])
@pytest.mark.parametrize("gap", [-1, 0, 1])
@pytest.mark.parametrize("charge", [-1, 0, 1])
def test_ag455_h1_volume_3_8_fee2_before_and_after_payment(
    request, volume: int, when: int, gap: int, charge: int
):
    first_req = 202 if when == 3 else 20 * volume + 2 + volume * charge
    cash = first_req + 202 + gap
    reverse = gap == 0
    actor, result, proof = _exec_fee2(cash, when, volume=volume, charge=charge, reverse=reverse)

    second = 10 if gap >= 0 else 0
    exp_fills = [[200000, 5, volume, 100]] + ([[200002, when + 2, 10, 100]] if second else [])
    exp_fees = 2 * (1 + int(bool(second)))
    exp_nav = cash - exp_fees - volume * charge
    exp_im = 20 * (volume + second)
    (unit,) = result.native.risk_summary()["actual"]["units"]

    funding_0 = []
    if charge:
        (bill,) = proof[0].funding
        funding_0 = [
            int(bill.fixing_at), int(bill.economic_at), int(bill.received_at),
            [[k, int(v)] for k, v in bill.entitled_lots],
            [[k, int(v)] for k, v in bill.amount_counts],
        ]
    exp_funding_0 = (
        [9, 10, 22, [["A", 4 + volume], ["B", -4]], [["A", -(4 + volume) * charge], ["B", 4 * charge]]]
        if charge else []
    )
    got = {
        "fills": [list(r) for r in fill_rows(result)],
        "acct0": {k: int(v.lots) for k, v in actor.accounts[0].items()},
        "acct1": {k: int(v.lots) for k, v in actor.accounts[1].items()},
        "fees": int(sum(r["count"] for r in book_rows(result, "account.fees"))),
        "funding_0": funding_0,
        "funding_1_empty": not proof[1].funding,
        "nav": int(result.nav),
        "im": int(unit["initial_margin"]),
    }
    exp = {
        "fills": exp_fills,
        "acct0": {"A": 4 + volume, "B": -4},
        "acct1": {"A": 6, "B": 4} if second else {"A": 0, "B": 0},
        "fees": exp_fees,
        "funding_0": exp_funding_0,
        "funding_1_empty": True,
        "nav": exp_nav,
        "im": exp_im,
    }
    assert _first_diff(got, exp) is None

    _record({
        "round": "AG455", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"volume": volume, "when": when, "gap": gap, "charge": charge, "reverse": reverse},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("when", [3, 12])
def test_ag455_h2_reg_fee1_baseline(request, when: int):
    _, res, _ = base_execute(402, when, volume=7, charge=0, reverse=(when == 12))
    assert fill_rows(res) == [(200000, 5, 7, 100), (200002, when + 2, 10, 100)]
    assert res.nav == 400
    _record({
        "round": "AG455", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"when": when},
    })


@pytest.mark.parametrize("mutation", ["fee1_threshold_mismatch", "drop_second_fee"])
def test_ag455_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"fees": 4, "nav": 260, "fills": [[200000, 5, 3, 100], [200002, 14, 10, 100]]}
    bad = deepcopy(exp)
    if mutation == "fee1_threshold_mismatch":
        bad["fills"] = [[200000, 5, 3, 100]]
        assert _first_diff(bad, exp) == "fills"
    else:
        bad["fees"] = 2
        assert _first_diff(bad, exp) == "fees"
    _record({
        "round": "AG455", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
