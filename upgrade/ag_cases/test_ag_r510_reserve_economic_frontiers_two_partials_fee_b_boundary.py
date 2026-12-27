"""AG510. Shared cash admission at the per-fill fee boundary."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.alpha_portfolio._capital import (
    CapitalController,
    CapitalIntent,
    OrderCapitalReceipt,
)
from quantbt.core.order_execution import OrderExecutionFee
from tests.q12116.test_reserve_economic_frontiers import (
    _apply,
    _command,
    _quote,
    _resources,
    cancel,
    fills,
    gross,
    plan,
    wallets,
)

SEED = 20261510


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2, default=str) + "\n", encoding="utf-8")


def _first_diff(a, b, path="root"):
    if type(a) is not type(b):
        return f"{path}: type {type(a).__name__} != {type(b).__name__} ({a!r} vs {b!r})"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}: missing"
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d:
                return d
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


@pytest.mark.parametrize("scale", [1, 10, 100])
@pytest.mark.parametrize("gap", [-1, 0, 1])
@pytest.mark.parametrize("a_slices", [1, 2])
def test_ag510_h1a_one_vs_two_partials_fee_reserve_and_b_boundary(
    request, scale: int, gap: int, a_slices: int
):
    # A always fills total 6*scale lots; B requests 4*scale lots at t=13 (total 10*scale).
    # - a_slices=1: q1 at t=6 offers 6*scale -> A fills completely with 1 fee (2) -> reserve for B needs 2 fees total (1 paid + 1 for B)!
    # - a_slices=2: q1 at t=6 offers 3*scale -> A fills 3*scale (1 fee), still holds remaining slice + 1 fee -> B needs 3 fees total!
    lots = 10 * scale
    charges = 2 if a_slices == 1 else 3
    fee_min = 2
    cash = 20 * lots + charges * fee_min + gap
    orders = (_command(10, 1, 0, 1, 6 * scale, 100), _command(20, 13, 0, 1, 4 * scale, 100))
    owners = ((10, "a"), (20, "b"))
    if a_slices == 1:
        quotes = (_quote(1, 6, 1, 6 * scale, 100), _quote(2, 19, 1, 4 * scale, 100))
    else:
        quotes = (_quote(1, 6, 1, 3 * scale, 100), _quote(2, 19, 1, 7 * scale, 100))
    fee = OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=fee_min)
    base = gross(orders, quotes, fees=(fee,))
    f = replace(base.financial, opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),))
    res = plan(replace(base, financial=f), owners).simulate()

    exp_fills = [["a", 6 * scale]] if a_slices == 1 else [["a", 3 * scale], ["a", 3 * scale]]
    if gap >= 0:
        exp_fills.append(["b", 4 * scale])
    got_fills = [[r.owner, int(r.signed_lots)] for r in fills(res)]
    assert got_fills == exp_fills
    exp_fee_count = len(exp_fills)
    assert [r.report.fees for r in fills(res)] == [((1, fee_min),)] * exp_fee_count
    exp_cash = cash - fee_min * exp_fee_count
    assert wallets(res) == {(0, 1): (exp_cash, 0)}
    assert int(res.physical.nav) == exp_cash
    b_receipt = [r.report.kind for r in res.receipts if r.owner == "b"][0]
    exp_b_kind = "Accepted" if gap >= 0 else "Rejected"
    assert b_receipt == exp_b_kind
    _record(
        {
            "round": "AG510",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"scale": scale, "gap": gap, "a_slices": a_slices, "opening_cash": cash},
            "clock": {"a_submit": 1, "q1": 6, "b_submit": 13, "q2": 19},
            "currency": "minor_units_int",
            "got": {"fills": got_fills, "final_cash": exp_cash, "b_receipt": b_receipt, "fee_count": exp_fee_count},
            "exp": {"fills": exp_fills, "final_cash": exp_cash, "b_receipt": exp_b_kind, "fee_count": exp_fee_count},
        }
    )


@pytest.mark.parametrize("base", [10, 2**53, 2**60])
@pytest.mark.parametrize("allow_partial", [False, True])
def test_ag510_h1b_delegated_controller_restore_and_mutation(
    request, base: int, allow_partial: bool
):
    controller = CapitalController(("A", "B"), 2 * base + 4)
    for owner in ("A", "B"):
        _apply(controller, CapitalIntent("grant" + owner, "grant", owner, base + 2))
    first = CapitalIntent("a", "reserve", "A", base, order_id=10)
    second = CapitalIntent("b", "reserve", "B", base, order_id=11, allow_partial=allow_partial)
    funds = 2 * base - 1
    resources = _resources(2, available=funds, headroom=funds)
    answers = controller.apply((second, first), resources=resources, expected_version=controller.view().version)
    got_accepted = [int(d.accepted_count) for d in answers]
    exp_accepted = [base, base - 1 if allow_partial else 0]
    assert got_accepted == exp_accepted

    partial = OrderCapitalReceipt(1, "A", 10, "partial", 1, base - 1)
    controller.observe_order_receipt(partial)
    saved = controller.checkpoint()
    cold = CapitalController.restore(saved, expected_sha256=sha256(saved).hexdigest())
    for cur in (controller, cold):
        cur.observe_order_receipt(partial)
        assert cur.checkpoint() == saved
        cur.observe_order_receipt(OrderCapitalReceipt(2, "A", 10, "canceled", 0, base - 1))
        exp_holds = {("B", 11): exp_accepted[1]} if exp_accepted[1] else {}
        assert dict(cur.view().holds) == exp_holds
    assert cold.checkpoint() == controller.checkpoint()
    mutated = deepcopy(got_accepted)
    mutated[1] += 1
    diff = _first_diff(mutated, exp_accepted)
    assert diff
    _record(
        {
            "round": "AG510",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "ENGINE",
            "params": {"base": str(base), "allow_partial": allow_partial, "funds": str(funds)},
            "clock": {"partial_receipt": 1, "cancel_receipt": 2},
            "currency": "minor_units_int",
            "got": {"accepted": [str(x) for x in got_accepted], "mutation_diff": diff},
            "exp": {"accepted": [str(x) for x in exp_accepted]},
        }
    )


@pytest.mark.parametrize("release", [False, True])
def test_ag510_h2_regression_partial_gtc_release(request, release: bool):
    scale = 1
    lots = (7 if release else 10) * scale
    charges = 2 if release else 3
    cash = 20 * lots + charges * 2
    orders = [_command(10, 1, 0, 1, 6 * scale, 100)]
    owners = [(10, "a"), (20, "b")]
    if release:
        orders.append(cancel(30, 10, 8))
        owners.append((30, "a"))
    orders.append(_command(20, 13, 0, 1, 4 * scale, 100))
    quotes = (_quote(1, 6, 1, 3 * scale, 100), _quote(2, 19, 1, 7 * scale, 100))
    fee = OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=2)
    base = gross(tuple(orders), quotes, fees=(fee,))
    f = replace(base.financial, opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),))
    res = plan(replace(base, financial=f), tuple(owners)).simulate()
    expected = [["a", 3]] + ([] if release else [["a", 3]]) + [["b", 4]]
    got = [[r.owner, int(r.signed_lots)] for r in fills(res)]
    assert got == expected
    assert wallets(res) == {(0, 1): (cash - 2 * len(expected), 0)}
    _record(
        {
            "round": "AG510",
            "test_id": request.node.nodeid,
            "kind": "regression",
            "layer": "ENGINE",
            "params": {"release": release},
            "clock": {},
            "currency": "minor_units_int",
            "got": {"fills": got, "final_cash": cash - 2 * len(expected)},
            "exp": {"fills": expected},
        }
    )


@pytest.mark.parametrize("guard", ["physical_b_rejected", "controller_no_partial"])
def test_ag510_h3_guard_explicit_rejection(request, guard: str):
    if guard == "physical_b_rejected":
        fee = OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=2)
        cash = 20 * 10 + 3 * 2 - 1
        orders = (_command(10, 1, 0, 1, 6, 100), _command(20, 13, 0, 1, 4, 100))
        quotes = (_quote(1, 6, 1, 3, 100), _quote(2, 19, 1, 7, 100))
        base = gross(orders, quotes, fees=(fee,))
        f = replace(base.financial, opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),))
        res = plan(replace(base, financial=f), ((10, "a"), (20, "b"))).simulate()
        b_rcpt = [r.report.kind for r in res.receipts if r.owner == "b"][0]
        assert b_rcpt == "Rejected"
        got = {"b_receipt": b_rcpt}
        exp = {"b_receipt": "Rejected"}
    else:
        ctrl = CapitalController(("A", "B"), 24)
        for owner in ("A", "B"):
            _apply(ctrl, CapitalIntent("g" + owner, "grant", owner, 12))
        answers = ctrl.apply(
            (CapitalIntent("b", "reserve", "B", 10, order_id=11, allow_partial=False),
             CapitalIntent("a", "reserve", "A", 10, order_id=10)),
            resources=_resources(2, available=19, headroom=19),
            expected_version=ctrl.view().version,
        )
        assert [int(d.accepted_count) for d in answers] == [10, 0]
        got = {"accepted": [int(d.accepted_count) for d in answers]}
        exp = {"accepted": [10, 0]}
    _record(
        {
            "round": "AG510",
            "test_id": request.node.nodeid,
            "kind": "new",
            "layer": "GUARD",
            "params": {"guard": guard},
            "clock": {},
            "currency": "minor_units_int",
            "got": got,
            "exp": exp,
        }
    )
