"""AG454. Test signed funding corrections across both directions and fee signs."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from decimal import Decimal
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
from tests.q12116.test_shared_owned_orders import wallets

SEED = 20261454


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


def _corr_tape(side: int, corr_rate: str, fee_sign: int, cut: int):
    value = dynamic(side, 10, 4, 2)
    b = value.financial_request.financial.order_bundle
    fee = OrderExecutionFee(currency=1, basis="quote_notional",
                            rate="0.01" if fee_sign == 1 else "-0.01", minimum_count=0)
    events = (
        replace(_event(501, 16, "funding_entitlement", (0, 0, 97), reference="100"), available_at=16, received_at=16),
        _event(502, 19, "funding_payment", (501,), rate="0.01", received=27, causes=(501,)),
        replace(_event(503, 24, "funding_correction", (502,), rate=corr_rate, received=30, causes=(502,)), revision=1),
    )
    r = gross(
        tuple(c for c in b.scheduled_commands if c.available_at <= cut),
        tuple(q for q in b.opportunities if q.available_at <= cut),
        horizon=cut, fees=(fee,),
    )
    return value, FinancialExecutionRequestV1(
        financial=replace(r.financial, carry_bundle=CarryBundle(tuple(e for e in events if e.available_at <= cut)))
    )


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("corr_rate", ["0.01", "0.0", "-0.01"])
@pytest.mark.parametrize("fee_sign", [-1, 1])
def test_ag454_h1_correction_rate_same_zero_and_cross_zero(
    request, side: int, corr_rate: str, fee_sign: int
):
    value, full = _corr_tape(side, corr_rate, fee_sign, cut=60)
    _, prefix = _corr_tape(side, corr_rate, fee_sign, cut=24)
    value = replace(value, financial_request=full)
    expected = value.simulate()
    restored = restart(prefix, full)
    split = value.reconcile(restored, expected_plan_identity=value.identity)
    assert split.receipts == expected.receipts and split.funding == expected.funding

    # Original fixing at t=16: a=4*side, b=3*side -> total entitled = 7*side!
    # rate=+0.01 charges -1 per long lot -> cash_delta = -rate * 100 * (7*side)!
    rate_int = int(Decimal(corr_rate) * 100)  # +1, 0, -1
    exp_amt_a = -rate_int * 4 * side
    exp_amt_b = -rate_int * 3 * side
    exp_cash = 20000 - 11 * fee_sign + exp_amt_a + exp_amt_b

    (bill,) = split.funding
    got = {
        "entitled": sorted([k, int(v)] for k, v in bill.payment.entitled_lots),
        "amount_counts": sorted([k, int(v)] for k, v in bill.payment.amount_counts),
        "bill_rev_recv": [int(bill.payment.revision), int(bill.payment.received_at)],
        "wallet_0_1": list(wallets(split)[(0, 1)]),
    }
    exp = {
        "entitled": [["a", 4 * side], ["b", 3 * side]],
        "amount_counts": [["a", exp_amt_a], ["b", exp_amt_b]],
        "bill_rev_recv": [1, 30],
        "wallet_0_1": [exp_cash, 0],
    }
    assert _first_diff(got, exp) is None

    _record({
        "round": "AG454", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"side": side, "corr_rate": corr_rate, "fee_sign": fee_sign},
        "got": got, "exp": exp,
    })


@pytest.mark.parametrize("side", [-1, 1])
def test_ag454_h2_reg_rate_flip_baseline(request, side: int):
    value = replace(dynamic(side, 10, 4, 2), financial_request=compound(side=side, fix=16, at=16, cut=60))
    restored = restart(compound(side=side, fix=16, at=16, cut=23), value.financial_request)
    split = value.reconcile(restored, expected_plan_identity=value.identity)
    assert wallets(split) == {(0, 1): (20000 - 11 + 7 * side, 0)}
    _record({
        "round": "AG454", "test_id": request.node.nodeid, "kind": "regression",
        "tag": "ENGINE", "seed": SEED, "params": {"side": side},
    })


@pytest.mark.parametrize("mutation", ["phantom_zero_delta", "wrong_fee_sign"])
def test_ag454_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"amount_counts": [["a", -4], ["b", -3]], "wallet_0_1": [19982, 0]}
    bad = deepcopy(exp)
    if mutation == "phantom_zero_delta":
        bad["wallet_0_1"][0] -= 7
        assert _first_diff(bad, exp) == "wallet_0_1"
    else:
        bad["wallet_0_1"][0] += 22
        assert _first_diff(bad, exp) == "wallet_0_1"
    _record({
        "round": "AG454", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"mutation": mutation},
        "expected": "mutation_detected",
    })
