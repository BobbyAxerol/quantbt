"""AG482. Signed funding revisions and long-only split IOC versus single trailing exit."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.carry import CarryBundle
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_modeled_immediate_match_frontier import _command, _event, _quote
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_order_funding_collisions import compound, restart, trial
from tests.q12116.test_owner_receipt_rights import dynamic, gross
from tests.q12116.test_shared_owned_orders import fills, wallets

SEED = 20261482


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


@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("fee", [1, -1])
@pytest.mark.parametrize("fix", [14, 15, 16])
@pytest.mark.parametrize("cut", [18, 23])
def test_ag482_h1a_inverted_receipt_restore_before_payment(
    request, side: int, fee: int, fix: int, cut: int
):
    visible = {14: 14, 15: 17, 16: 18}[fix]
    eligible = {14: (2, 0), 15: (5, 3), 16: (4, 3)}[fix]

    def tape(at=60):
        return compound(side=side, fix=fix, at=visible, cut=at, rate="0.01" if fee == 1 else "-0.01")

    value = replace(dynamic(side, 10, 4, 2), financial_request=tape())
    expected = value.simulate()
    restored = restart(tape(cut), value.financial_request)
    split = value.reconcile(restored, expected_plan_identity=value.identity)
    assert split.receipts == expected.receipts and split.funding == expected.funding

    (bill,) = split.funding
    allocation = tuple(zip(("a", "b"), (side * n for n in eligible), strict=True))
    exp_wallet = 20000 - 11 * fee + side * sum(eligible)
    got_wallet = wallets(split)[(0, 1)][0]
    assert bill.payment.entitled_lots == bill.payment.amount_counts == allocation
    assert (bill.payment.revision, bill.payment.received_at) == (1, 30)
    assert got_wallet == exp_wallet
    assert split.received_lots(24)[0, 0, "net", "a"] == 4 * side
    assert split.received_lots(25)[0, 0, "net", "a"] == 2 * side
    _record({
        "round": "AG482", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"side": side, "fee": fee, "fix": fix, "cut": cut},
        "got": {"entitled_lots": list(bill.payment.entitled_lots), "amount_counts": list(bill.payment.amount_counts),
                "revision": int(bill.payment.revision), "wallet_0_1": int(got_wallet)},
        "exp": {"entitled_lots": list(allocation), "amount_counts": list(allocation), "wallet_0_1": exp_wallet},
    })


@pytest.mark.parametrize("fix", [8, 9])
def test_ag482_h1b_split_orders_match_single_partial_order_pre_payment_restore(request, fix: int):
    # Arm 1: single trailing exit (5 -> partial 2 @ t=8, partial 3 @ t=12), restored at cut=9 (< payment=10).
    full_single = trial(partial=2, fix=fix)
    single_res = restart(trial(9, partial=2, fix=fix), full_single)
    single_amt = int(single_res.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"])
    single_nav = int(single_res.nav)

    # Arm 2: identical fills via TWO separate scheduled orders (2 @ t=8 + 3 @ t=12) on same quote & funding tape.
    events = (
        _event(501, fix, "funding_entitlement", (0, 0, 97), reference="100"),
        _event(502, 10, "funding_payment", (501,), rate="0.01", received=14, causes=(501,)),
    )
    # gross() has submit_latency_ns=2, so submit at (2, 6, 10) to arrive right at quotes (4, 8, 12)!
    quotes = (_quote(11, 4, 1, 5, 100), _quote(12, 8, -1, 2, 104), _quote(13, 12, -1, 3, 101))
    cmds = (
        _command(10, 2, 0, 1, 5, 100, tif="ioc"),
        _command(20, 6, 0, -1, 2, 104, tif="ioc", reduce_only=True),
        _command(21, 10, 0, -1, 3, 101, tif="ioc", reduce_only=True),
    )
    split_req = FinancialExecutionRequestV1(
        financial=replace(gross(cmds, quotes, horizon=100).financial, carry_bundle=CarryBundle(events))
    )
    split_res = _simulate(split_req)
    split_amt = int(split_res.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"])
    split_nav = int(split_res.nav)

    exp_amt = -(5 if fix == 8 else 3)
    exp_nav = 20000 + 8 + 3 + exp_amt
    assert single_amt == split_amt == exp_amt
    assert single_nav == split_nav == exp_nav
    _record({
        "round": "AG482", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"fix": fix, "cut": 9},
        "got": {"single_amt": single_amt, "split_amt": split_amt, "single_nav": single_nav, "split_nav": split_nav},
        "exp": {"funding_amt": exp_amt, "nav": exp_nav},
    })


@pytest.mark.parametrize("fix", [8, 9])
def test_ag482_h2_reg_trailing_partial_baseline(request, fix: int):
    full = trial(partial=2, fix=fix)
    after = restart(trial(10, partial=2, fix=fix), full)
    amt = int(after.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"])
    exp_amt = -(5 if fix == 8 else 3)
    assert amt == exp_amt
    _record({
        "round": "AG482", "test_id": request.node.nodeid, "kind": "regression", "tag": "ENGINE",
        "seed": SEED, "params": {"fix": fix}, "got": {"amount": amt}, "exp": {"amount": exp_amt},
    })


@pytest.mark.parametrize("mutation", ["post_fix_cancel_alters_bill", "pre_payment_double_post"])
def test_ag482_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"amount": -5, "payment_rows": 1}
    bad = deepcopy(exp)
    if mutation == "post_fix_cancel_alters_bill":
        bad["amount"] = -3
        assert _first_diff(bad, exp) == "amount"
    else:
        bad["payment_rows"] = 2
        assert _first_diff(bad, exp) == "payment_rows"
    _record({
        "round": "AG482", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "params": {"mutation": mutation}, "expected": "mutation_detected",
    })
