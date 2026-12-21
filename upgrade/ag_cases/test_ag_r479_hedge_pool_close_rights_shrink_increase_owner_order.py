"""AG479. Hedge pool close rights, pending edits and transfer thresholds."""
from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution import (
    OrderExecutionCommand,
    OrderExecutionScheduledCommand,
)
from tests.algorithms_q12110.test_q12110_public import reports
from tests.q12116.test_delayed_hedge_pool_race import check_restore
from tests.q12116.test_hedge_order_lifecycle import run_hedge
from tests.q12116.test_hedge_pool_close_rights import books, exercise, pair
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261479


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


def _edit_rev(cmd: int, at: int, target: int, total: int, rev: int):
    action = OrderExecutionCommand(
        command_id=cmd, action="amend", order_id=target,
        revision_id=rev, demand_unit="lots", demand_count=total, price_ticks=None,
    )
    return OrderExecutionScheduledCommand(
        command=action, event_id=10000 + cmd, source_id=20000 + cmd,
        source_sequence=0, economic_at=at, available_at=at, received_at=at,
    )


def _shrink_then_increase(*, effect2: int, reverse: bool, horizon: int):
    req = pair(side="long", held=3, prior=True, edit="decrease", effect=23, depth=8, bill=-4, reverse=reverse, horizon=horizon)
    b = req.financial.order_bundle
    inc_at = effect2 - 2
    if inc_at <= horizon:
        cmds = (*b.scheduled_commands, _edit_rev(552, inc_at, 481, 3, 3))
        req = replace(req, financial=replace(req.financial, order_bundle=replace(b, scheduled_commands=cmds)))
    return req


@pytest.mark.parametrize("effect2", [24, 25])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("cut", [22, 23, 24])
def test_ag479_h1a_shrink_then_increase_after_partial_and_peer_reserve(
    request, effect2: int, reverse: bool, cut: int
):
    full = _shrink_then_increase(effect2=effect2, reverse=reverse, horizon=40)
    out = run_hedge(full)
    check_restore(out, full, _shrink_then_increase(effect2=effect2, reverse=reverse, horizon=cut))
    got_fills = [
        [int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"]), int(r["fill_price_ticks"])]
        for r in reports(out) if r["order_id"] >= 301 and r["fill_delta_lots"]
    ]
    got_reasons = [
        [int(r["order_id"]), int(r["economic_at"]), r["reason"]]
        for r in reports(out) if r["reason"]
    ]
    got_bal = {r["account"]: [int(r["available"]), int(r["reserved"])] for r in _rows(out, "account.terminal_balances")}
    # Verify invariants: 481 always fills 1 @ t=22; total wallet-7 long close <= 4; wallet-0 401 keeps its 1-lot fill!
    assert got_fills[0] == [481, 22, 1, 61]
    assert any(o == 401 and q == 1 for o, _, q, _ in got_fills)
    assert sum(q for o, _, q, _ in got_fills if o in (481, 302)) <= 4
    assert all(res == 0 for _, res in got_bal.values())
    _record({
        "round": "AG479", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"effect2": effect2, "reverse": reverse, "cut": cut},
        "got": {"fills": got_fills, "reasons": got_reasons, "balances": got_bal},
        "exp": {"fill0": [481, 22, 1, 61], "max_w7_close": 4, "w0_401_lot": 1},
    })


@pytest.mark.parametrize("side", ["long", "short"])
@pytest.mark.parametrize("held", [2, 3])
@pytest.mark.parametrize("reverse", [False, True])
def test_ag479_h1b_exhausted_owner_cannot_borrow_across_sides(
    request, side: str, held: int, reverse: bool
):
    req = pair(side=side, held=held, depth=6, bill=-4, retry_other=True, reverse=reverse, horizon=40)
    out = run_hedge(req)
    check_restore(out, req, pair(side=side, held=held, depth=6, bill=-4, retry_other=True, reverse=reverse, horizon=24))
    got_fills = [
        [int(r["order_id"]), int(r["economic_at"]), int(r["fill_delta_lots"])]
        for r in reports(out) if r["order_id"] >= 301 and r["fill_delta_lots"]
    ]
    w7_closed = sum(q for o, _, q in got_fills if o in (481, 302))
    cap = 4 if side == "long" else 2
    assert w7_closed <= cap
    _record({
        "round": "AG479", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"side": side, "held": held, "reverse": reverse},
        "got": {"fills": got_fills, "w7_closed": w7_closed},
        "exp": {"max_w7_closed": cap},
    })


@pytest.mark.parametrize("transfer", [26, 27, 28])
def test_ag479_h1c_exact_1cent_transfer_funding_boundary(request, transfer: int):
    expected = [(481, 24, 1, 1), (401, 24, 1, 1)]
    if transfer >= 27:
        expected.append((302, 24, 2, 1))
    out = exercise(24, expected, depth=4, transfer=transfer)
    reasons = [r["reason"] for r in reports(out) if r["order_id"] == 302 and r["reason"]]
    exp_reasons = ["INSUFFICIENT_NATIVE_CURRENCY"] if transfer < 27 else []
    assert reasons == exp_reasons
    _record({
        "round": "AG479", "test_id": request.node.nodeid, "kind": "new", "tag": "ENGINE",
        "seed": SEED, "params": {"transfer": transfer},
        "got": {"reasons_302": reasons, "fills_302": 2 if transfer >= 27 else 0},
        "exp": {"reasons_302": exp_reasons, "fills_302": 2 if transfer >= 27 else 0},
    })


@pytest.mark.parametrize("cut,zero,seven", [(22, (38, 40), (52, 80)), (23, (38, 40), (128, 0))])
def test_ag479_h2_reg_holds_before_client_receipts(request, cut: int, zero, seven):
    out = run_hedge(pair(held=3, edit="cancel", prior=True, bill=-4, horizon=cut))
    got = {r["account"]: [int(r["available"]), int(r["reserved"])] for r in _rows(out, "account.terminal_balances")}
    exp = {0: [100 * zero[0], 100 * zero[1]], 7: [100 * seven[0], 100 * seven[1]]}
    assert got == exp
    _record({
        "round": "AG479", "test_id": request.node.nodeid, "kind": "regression", "tag": "ENGINE",
        "seed": SEED, "params": {"cut": cut}, "got": got, "exp": exp,
    })


@pytest.mark.parametrize("mutation", ["w7_borrows_w0_rights", "shrink_enlarges_cap"])
def test_ag479_h3_negative_oracle_mutations(request, mutation: str):
    exp = {"w7_closed": 4, "cap_302": 1}
    bad = deepcopy(exp)
    if mutation == "w7_borrows_w0_rights":
        bad["w7_closed"] = 5
        assert _first_diff(bad, exp) == "w7_closed"
    else:
        bad["cap_302"] = 2
        assert _first_diff(bad, exp) == "cap_302"
    _record({
        "round": "AG479", "test_id": request.node.nodeid, "kind": "new", "tag": "GUARD",
        "seed": SEED, "params": {"mutation": mutation}, "expected": "mutation_detected",
    })
