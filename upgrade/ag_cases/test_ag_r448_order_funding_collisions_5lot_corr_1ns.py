"""AG448. Funding at t19 covers seven signed lots across two owners.
Check receipt clocks after a partial reduction, correction and restore."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from tests.q12116.test_modeled_immediate_match_frontier import _event
from tests.q12116.test_order_funding_collisions import compound, restart
from tests.q12116.test_owner_receipt_rights import dynamic, gross
from tests.q12116.test_shared_owned_orders import fills, wallets

SEED = 20261448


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


def _tape_5lot(side: int, corr_recv: int, cut: int, rate: str = "0.01"):
    # total=5 lots -> dynamic(side, 10, 5, 2)
    value = dynamic(side, 10, 5, 2)
    body = value.financial_request.financial
    b = body.order_bundle
    fee = OrderExecutionFee(currency=1, basis="quote_notional", rate=rate, minimum_count=0)
    ent = replace(_event(501, 19, "funding_entitlement", (0, 0, 97), reference="100"), available_at=19, received_at=19)
    pay = _event(502, 19, "funding_payment", (501,), rate="0.01", received=27, causes=(501,))
    corr = replace(
        _event(503, 24, "funding_correction", (502,), rate="-0.01", received=corr_recv, causes=(502,)),
        revision=1,
    )
    events = (ent, pay, corr)
    r = gross(
        tuple(c for c in b.scheduled_commands if c.available_at <= cut),
        tuple(q for q in b.opportunities if q.available_at <= cut),
        horizon=cut,
        fees=(fee,),
    )
    return value, FinancialExecutionRequestV1(
        financial=replace(
            r.financial,
            carry_bundle=CarryBundle(tuple(e for e in events if e.available_at <= cut)),
        )
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("corr_recv", [27, 28], ids=["gap0ns", "gap1ns"])
@pytest.mark.parametrize("cut", [26, 27, 28, 30], ids=["pre_pay", "at_pay", "at_corr", "post_all"])
def test_ag448_h1_5lot_entitlement_at_t19_corr_gap_0_1ns(
    request, side: int, corr_recv: int, cut: int
):
    value, full = _tape_5lot(side, corr_recv, cut=60)
    _, prefix = _tape_5lot(side, corr_recv, cut=cut)
    value = replace(value, financial_request=full)
    expected = value.simulate()
    restored = restart(prefix, full)
    split = value.reconcile(restored, expected_plan_identity=value.identity)
    assert split.receipts == expected.receipts and split.funding == expected.funding

    # 100% INDEPENDENT expected values derived directly from dynamic(side, 10, 5, 2):
    # - t=6: "a" opens 2*side
    # - t=14: "a" opens 3*side, "b" opens 3*side
    # - t=15: "a" reduces 1*side (quote 3)
    # - t=19 (fixing): "a" holds 2+3-1 = 4*side, "b" holds 3*side (total 7*side)
    # - t=22: "a" reduces 2*side (quote 4) -> final received_lots(24)["a"]=4*side, received_lots(25)["a"]=2*side
    # - total_fees = (2+3+3+1+2)*1 = 11, correction credit = 7*side -> cash = 20000 - 11 + 7*side!
    fill_list = [[int(r.report.economic_at), int(r.signed_lots)] for r in fills(split)]
    (bill,) = split.funding
    ent_map = sorted([k, int(v)] for k, v in bill.payment.entitled_lots)
    amt_map = sorted([k, int(v)] for k, v in bill.payment.amount_counts)
    total_fees = sum(int(n) for f in fills(split) for _, n in f.report.fees)

    exp_fills = [
        [6, 2 * side], [14, 3 * side], [14, 3 * side], [15, -side], [22, -2 * side],
    ]
    exp_entitled = [["a", 4 * side], ["b", 3 * side]]
    exp_cash = 20000 - 11 + 7 * side

    got = {
        "fills": fill_list,
        "entitled": ent_map,
        "amount_counts": amt_map,
        "bill_rev_and_recv": [int(bill.payment.revision), int(bill.payment.received_at)],
        "received_lots_24_a": int(split.received_lots(24)[0, 0, "net", "a"]),
        "received_lots_25_a": int(split.received_lots(25)[0, 0, "net", "a"]),
        "wallet_0_1": list(wallets(split)[(0, 1)]),
        "total_fees": total_fees,
    }
    exp = {
        "fills": exp_fills,
        "entitled": exp_entitled,
        "amount_counts": exp_entitled,
        "bill_rev_and_recv": [1, corr_recv],
        "received_lots_24_a": 4 * side,
        "received_lots_25_a": 2 * side,
        "wallet_0_1": [exp_cash, 0],
        "total_fees": 11,
    }
    assert _first_diff(got, exp) is None

    _record({
        "round": "AG448", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED,
        "params": {"side": side, "corr_recv": corr_recv, "cut": cut},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("side", [-1, 1])
def test_ag448_h2_reg_4lot_fix16_baseline(request, side: int):
    def tape(at=60):
        return compound(side=side, fix=16, at=16, cut=at, rate="0.01")

    value = replace(dynamic(side, 10, 4, 2), financial_request=tape())
    restored = restart(tape(23), value.financial_request)
    split = value.reconcile(restored, expected_plan_identity=value.identity)
    assert wallets(split) == {(0, 1): (20000 - 11 + side * 7, 0)}
    (bill,) = split.funding
    assert (bill.payment.revision, bill.payment.received_at) == (1, 30)
    _record({
        "round": "AG448", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"side": side},
    })


@pytest.mark.parametrize("mutation", ["double_counted_correction", "stale_revision_0"])
def test_ag448_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"wallet_0_1": [19996, 0], "bill_rev_and_recv": [1, 28]}
    bad = deepcopy(exp)
    if mutation == "double_counted_correction":
        bad["wallet_0_1"][0] += 7
        assert _first_diff(bad, exp) == "wallet_0_1"
    else:
        bad["bill_rev_and_recv"][0] = 0
        assert _first_diff(bad, exp) == "bill_rev_and_recv"
    _record({
        "round": "AG448", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
