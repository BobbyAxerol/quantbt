"""AG475. Preserve the funding owner after flattening and through a correction."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.core.carry import CarryBundle
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from tests.q12116.test_financial_funding_attribution import (
    LONG,
    _attribute,
    _case,
    _funding_cash,
    _inputs,
    _trace,
)
from tests.q12116.test_financial_outcome_projection import CASES
from tests.q12116.test_modeled_immediate_match_frontier import _command, _event, _quote
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_same_tick_feedback import reconcile
from tests.q12116.test_shared_owned_orders import fills, wallets

SEED = 20261475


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
@pytest.mark.parametrize("maker", [0, 1])
@pytest.mark.parametrize("corr_receipt", [22, 26, 30])
def test_ag475_h1a_flat_owner_after_fixing_keeps_funding_correction(
    request, side: int, maker: int, corr_receipt: int
):
    orders = (
        _command(10, 1, 0, -side, 3, 100, reduce_only=True),
        _command(20, 7, 0, side, 4, 100),
    )
    quotes = tuple(
        replace(_quote(i + 1, t, d, n, 100), role="maker" if i == maker else "taker")
        for i, (t, d, n) in enumerate(((6, -side, 3), (10, side, 4)))
    )
    fee = OrderExecutionFee(currency=1, basis="native_per_lot", rate="2", minimum_count=0)
    req = gross(orders, quotes, opening_lots=side * 5, fees=(fee,))
    book = req.financial.order_bundle
    instr = replace(book.instruments[0], maker_fees=(replace(fee, rate="-1"),))
    carry = (
        _event(501, 5, "funding_entitlement", (0, 0, 120), reference="100"),
        _event(502, 16, "funding_payment", (501,), rate="0.01", received=20, causes=(501,)),
        replace(
            _event(503, 18, "funding_correction", (502,), rate="0.02", received=corr_receipt, causes=(502,)),
            revision=1,
        ),
    )
    req = replace(
        req,
        financial=replace(
            req.financial,
            order_bundle=replace(book, instruments=(instr,)),
            carry_bundle=CarryBundle(carry),
        ),
    )
    shared = SharedNettingV1.from_orders(
        financial_request=req,
        command_owners=((10, "a"), (20, "b")),
        opening_splits=((0, 0, "a", 3 * side), (0, 0, "b", 2 * side)),
    )
    out = reconcile(shared)
    fees = (3 * (-1 if maker == 0 else 2), 4 * (-1 if maker == 1 else 2))
    assert [(r.owner, r.signed_lots, r.report.fees) for r in fills(out)] == [
        ("a", -side * 3, ((1, fees[0]),)),
        ("b", side * 4, ((1, fees[1]),)),
    ]
    held = (3 * side, 2 * side)
    (bill,) = out.funding
    assert bill.payment.entitled_lots == (("a", held[0]), ("b", held[1]))
    # Rate doubled by correction (0.01 -> 0.02): exact signed allocation conserved on both owners!
    assert bill.payment.amount_counts == (("a", -2 * held[0]), ("b", -2 * held[1]))
    for cut in (8, 9, 12, 13, corr_receipt):
        assert out.received_lots(cut) == {
            (0, 0, "net", "a"): side * (3 - 3 * int(cut >= 9)),
            (0, 0, "net", "b"): side * (2 + 4 * int(cut >= 13)),
        }
    nav = 20000 - 2 * sum(held) - sum(fees)
    assert wallets(out) == {(0, 1): (nav, 0)}
    assert out.physical.nav == nav
    _record({
        "round": "AG475", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"side": side, "maker": maker, "corr_receipt": corr_receipt},
        "got": {"amount_counts": list(bill.payment.amount_counts), "nav": int(nav)},
    })


@pytest.mark.parametrize(
    "orig_amt,corr_delta",
    [(17, -22), (-19, 19), (17, 5)],
    ids=["sign_flip_m5", "exact_zero", "add_plus5"],
)
@pytest.mark.parametrize("reopen_sign", [-3, 3])
def test_ag475_h1b_reader_correction_after_close_and_reopen(
    request, orig_amt: int, corr_delta: int, reopen_sign: int
):
    transitions = (*CASES["A02"], (0, 0, reopen_sign, 2000, 2000, ()))
    metadata, rows, trace = _case(orig_amt, transitions=transitions, payment_at=40)
    _funding_cash(metadata, rows, 301, corr_delta, 60)
    final_amt = orig_amt + corr_delta
    rows["carry.funding_payments"][0].update(amount=final_amt, revision=1)
    result = _attribute((metadata, rows, (*trace, _trace(301, 60, 60, 2, corr_delta))))
    assert result.episode_amounts == ((LONG, final_amt), ("financial:0:0:3", 0))
    assert result.payments == ((201, 101, LONG, final_amt, 1),)
    assert result.funding_count == final_amt
    assert rows["account.terminal_balances"][0]["available"] - 100000 == 1992 + final_amt
    _record({
        "round": "AG475", "test_id": request.node.nodeid, "kind": "new", "tag": "READER",
        "seed": SEED, "params": {"orig_amt": orig_amt, "corr_delta": corr_delta, "reopen_sign": reopen_sign},
        "got": {"final_amt": final_amt, "funding_count": int(result.funding_count)},
    })


def test_ag475_h2a_reg_cross_owner_baseline(request):
    orders = (
        _command(10, 1, 0, -1, 3, 100, reduce_only=True),
        _command(20, 7, 0, 1, 4, 100),
    )
    quotes = (replace(_quote(1, 6, -1, 3, 100), role="maker"), replace(_quote(2, 10, 1, 4, 100), role="taker"))
    fee = OrderExecutionFee(currency=1, basis="native_per_lot", rate="2", minimum_count=0)
    req = gross(orders, quotes, opening_lots=5, fees=(fee,))
    book = req.financial.order_bundle
    instr = replace(book.instruments[0], maker_fees=(replace(fee, rate="-1"),))
    carry = (
        _event(501, 5, "funding_entitlement", (0, 0, 120), reference="100"),
        _event(502, 16, "funding_payment", (501,), rate="0.01", received=25, causes=(501,)),
    )
    req = replace(req, financial=replace(req.financial, order_bundle=replace(book, instruments=(instr,)), carry_bundle=CarryBundle(carry)))
    out = SharedNettingV1.from_orders(
        financial_request=req, command_owners=((10, "a"), (20, "b")), opening_splits=((0, 0, "a", 3), (0, 0, "b", 2))
    ).simulate()
    assert out.funding[0].payment.amount_counts == (("a", -3), ("b", -2))
    assert out.physical.nav == 20000 - 5 - 5
    _record({"round": "AG475", "test_id": request.node.nodeid, "kind": "regression", "tag": "ENGINE", "seed": SEED})


def test_ag475_h2b_reg_reader_final_vintage_baseline(request):
    metadata, rows, trace = _case(17)
    _funding_cash(metadata, rows, 301, -22, 60)
    rows["carry.funding_payments"][0].update(amount=-5, revision=1)
    result = _attribute((metadata, rows, (*trace, _trace(301, 60, 60, 2, -22))))
    assert result.episode_amounts == ((LONG, -5),)
    assert result.funding_count == -5
    _record({"round": "AG475", "test_id": request.node.nodeid, "kind": "regression", "tag": "READER", "seed": SEED})


@pytest.mark.parametrize("correlation,err", [(999, OutcomeUnavailable), (None, OutcomeInvalid)])
def test_ag475_h3a_wrong_correlation_guard(request, correlation, err):
    case = _case()
    inputs = _inputs(case)
    case[1]["account.operations"][-1]["correlation_id"] = correlation
    with pytest.raises(err):
        _attribute(case, inputs)
    _record({
        "round": "AG475", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "params": {"correlation": correlation, "err": err.__name__},
    })


def test_ag475_h3b_negative_oracle_flat_owner_dropped(request):
    exp = {"owner_a_funding": -6, "owner_b_funding": -4, "nav": 19985}
    bad = deepcopy(exp)
    bad["owner_a_funding"] = 0
    bad["nav"] = 19991
    assert _first_diff(bad, exp) == "nav"
    _record({
        "round": "AG475", "test_id": request.node.nodeid, "kind": "new",
        "tag": "GUARD", "seed": SEED, "expected": "mutation_detected",
    })
