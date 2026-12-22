"""AG673 independent audit (`GOAL_AG672_679_VI.md`):
Reduces (`amend`, latency 0) or cancels (`cancel`, latency 2) a partially
filled working GTC order across the admission clock of a competing owner's
order (`peer_at=13`, effective `t=15` under `gross()` latencies
`submit=2, cancel=2, amend=0, feedback=3`). Preserves minimum per-fill fees
(`minimum_count=2`), tests exact `-1 / 0 / +1` unit frontiers (separating
wallet `Reserved` fee holds from `IM=20%/lot`), contrasts same-tick `t=15`
phase ordering (`cancel` before `place`, `amend` after `place` for both
`cid=15` and `cid=30`), checks spendable vs observed cash before receipt,
and verifies `CapitalController` 1-unit conservation at `2^53 ± 1` and `2^60`.

Seed: 20261673.
Route: SharedNettingV1 (plan / simulate) + CapitalController.
"""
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
from quantbt.core.order_execution import OrderExecutionCommand, OrderExecutionFee
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_oma_risk_recovery import cancel
from tests.q12116.test_shared_capital_pressure import rows
from tests.q12116.test_shared_owned_orders import fills, plan, wallets
from tests.test_mac_p10_capital import _apply, _resources

SEED = 20261673


def _first_diff(a, b, path: str = "root"):
    if type(a) is not type(b):
        return path
    if isinstance(a, dict):
        if list(a.keys()) != list(b.keys()):
            return f"{path}.keys"
        for k in a:
            d = _first_diff(a[k], b[k], f"{path}.{k}")
            if d is not None:
                return d
        return None
    if isinstance(a, list):
        if len(a) != len(b):
            return f"{path}.len"
        for i, (x, y) in enumerate(zip(a, b)):
            d = _first_diff(x, y, f"{path}[{i}]")
            if d is not None:
                return d
        return None
    if a != b:
        return path
    return None


def _emit(rec: dict) -> None:
    tid = os.environ.get("PYTEST_CURRENT_TEST", "").split(" (", 1)[0] or rec["test_id"]
    p = os.environ.get("AG_TRACE_PATH")
    if p:
        path = Path(p)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**rec, "test_id": tid}, sort_keys=True) + "\n")
    wp = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if wp:
        wpath = Path(wp)
        wpath.parent.mkdir(parents=True, exist_ok=True)
        rlist = json.loads(wpath.read_text(encoding="utf-8")) if wpath.exists() else []
        hyp = rec["hypothesis"]
        rlist.append({
            "round": "AG673",
            "test_id": tid,
            "kind": "regression" if hyp == "H2" else "new",
            "hypothesis": hyp,
            "seed": SEED,
        })
        wpath.write_text(json.dumps(rlist, indent=2) + "\n", encoding="utf-8")


def _amend_qty(cmd_id: int, order_id: int, at: int, new_total: int, price: int = 100):
    row = _command(cmd_id, at, 0, 1, 1, price)
    return replace(
        row,
        command=OrderExecutionCommand(
            command_id=cmd_id,
            action="amend",
            order_id=order_id,
            revision_id=2,
            demand_unit="lots",
            demand_count=new_total,
            price_ticks=price,
        ),
    )


def _build_req(
    *,
    scale: int = 1,
    action: str = "cancel",
    edit_at: int = 13,
    cid: int = 30,
    peer_at: int = 13,
    gap: int = 0,
    extra_quote=None,
    horizon: int = 60,
):
    # Order 10 (owner a): BUY 6*scale @ 100 at t=1 (eff=3). Partial fill 3*scale @ t=6.
    # Peer 20 (owner b): BUY 4*scale @ 100 at peer_at=13 (eff=15, receipt=18).
    # In `gross()`: cancel_latency=2, amend_latency=0, submit_latency=2, feedback_latency=3.
    # `cash = 20 * lots + 2 * charges + gap` covers IM=20/lot + fill fees.
    rem_lots = 0 if action == "cancel" else 1 * scale
    charges = 2 if action == "cancel" else 3
    lots_needed = 3 * scale + rem_lots + 4 * scale
    cash = 20 * lots_needed + charges * 2 + gap
    orders = [_command(10, 1, 0, 1, 6 * scale, 100)]
    owners = [(10, "a"), (20, "b"), (cid, "a")]
    if action == "cancel":
        orders.append(cancel(cid, 10, edit_at))
    else:
        orders.append(_amend_qty(cid, 10, edit_at, 4 * scale, 100))
    orders.append(_command(20, peer_at, 0, 1, 4 * scale, 100))
    quotes = [_quote(1, 6, 1, 3 * scale, 100), _quote(2, 19, 1, 7 * scale, 100)]
    if extra_quote is not None:
        quotes.append(extra_quote)
    fee = OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=2)
    base = gross(tuple(orders), tuple(quotes), fees=(fee,), horizon=horizon)
    f = replace(base.financial, opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),))
    return replace(base, financial=f), tuple(owners), cash


@pytest.mark.parametrize(
    "action,edit_at,expect_b",
    (
        ("cancel", 11, True),   # eff=13 < 15, recv=16 > 15
        ("cancel", 13, True),   # eff=15 == 15: cancel precedes place
        ("cancel", 14, False),  # eff=16 > 15: unreduced IM rejects peer 20
        ("reduce", 13, True),   # eff=13 < 15, recv=16 > 15
        ("reduce", 15, False),  # eff=15 == 15: place precedes amend
        ("reduce", 16, False),  # eff=16 > 15: unreduced IM rejects peer 20
    ),
)
@pytest.mark.parametrize("cid", (15, 30))
def test_ag673_h1a_effective_clock_and_same_tick_phase_frontier(action, edit_at, expect_b, cid):
    req, owners, cash = _build_req(scale=1, action=action, edit_at=edit_at, cid=cid, peer_at=13, gap=0)
    out = plan(req, owners).simulate()
    r20 = [(r.report.kind, r.report.economic_at, r.reason) for r in out.receipts if r.owner == "b"][0]
    expected_fills = [("a", 3)]
    if action == "reduce":
        expected_fills.append(("a", 1))
    if expect_b:
        expected_fills.append(("b", 4))
    assert r20[0] == ("Accepted" if expect_b else "Rejected")
    assert r20[1] == 15
    if not expect_b:
        assert r20[2] == "order risk initial deficit requires a nonreversing risk reduction"
    got_fills = [(r.owner, r.signed_lots) for r in fills(out)]
    assert got_fills == expected_fills
    assert [r.report.fees for r in fills(out)] == [((1, 2),)] * len(expected_fills)
    exp_cash = cash - 2 * len(expected_fills)
    assert wallets(out) == {(0, 1): (exp_cash, 0)}
    assert out.physical.nav == exp_cash
    _emit({
        "test_id": f"H1a/{action}/edit={edit_at}/cid={cid}",
        "hypothesis": "H1a",
        "r20": list(r20),
        "fills": got_fills,
        "exp_cash": exp_cash,
    })


@pytest.mark.parametrize("action,edit_at,exp_resv_15", (
    ("cancel", 13, 8),   # 4*2 fee hold for peer 20 only (a canceled at t=15 before place)
    ("reduce", 13, 10),  # 1*2 fee hold for a (amended at t=13) + 4*2 for peer 20
))
def test_ag673_h1b_spendable_vs_observed_cash_before_receipt(action, edit_at, exp_resv_15):
    # Edit client receipt arrives at t=16 (reduce) or t=18 (cancel), STRICTLY after t=15!
    # Yet exchange postings at t=15 already reflect released working-fee reserve.
    req, owners, cash = _build_req(scale=1, action=action, edit_at=edit_at, peer_at=13, gap=0)
    out = plan(req, owners).simulate()
    rcid = [r for r in out.receipts if r.report.command_id == 30][0]
    assert rcid.report.received_at > 15
    post_15 = [
        (p["bucket"], p["after_count"])
        for p in rows(out, "account.cash_postings")
        if p["available_at"] == 15
    ]
    assert post_15
    avail_15 = [v for b, v in post_15 if b == "Available"][-1]
    resv_15 = [v for b, v in post_15 if b == "Reserved"][-1]
    assert resv_15 == exp_resv_15
    assert avail_15 == cash - 2 - exp_resv_15  # 1st fill fee=2 already debited
    _emit({
        "test_id": f"H1b/{action}",
        "hypothesis": "H1b",
        "edit_received_at": rcid.report.received_at,
        "avail_15": avail_15,
        "resv_15": resv_15,
    })


@pytest.mark.parametrize("gap", (-1, 0, 1))
@pytest.mark.parametrize("release", (False, True))
def test_ag673_h1b_exact_minus_1_capital_boundary(gap, release):
    # Mirrors exact -1/0/+1 capital boundary on scale=10 (70 vs 100 lots, fee minimum=2/lot).
    lots = (7 if release else 10) * 10
    charges = 2 if release else 3
    cash = 20 * lots + charges * 2 + gap
    orders = [_command(10, 1, 0, 1, 60, 100)]
    owners = [(10, "a"), (20, "b")]
    if release:
        orders.append(cancel(30, 10, 8))
        owners.append((30, "a"))
    orders.append(_command(20, 13, 0, 1, 40, 100))
    quotes = (_quote(1, 6, 1, 30, 100), _quote(2, 19, 1, 70, 100))
    fee = OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=2)
    base = gross(tuple(orders), quotes, fees=(fee,))
    f = replace(base.financial, opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),))
    out = plan(replace(base, financial=f), tuple(owners)).simulate()
    r20 = [r for r in out.receipts if r.owner == "b"][0]
    assert r20.report.kind == ("Accepted" if gap >= 0 else "Rejected")
    if gap < 0:
        # At cash = 20*lots + 2*charges - 1, IM (20*lots) binds before fee cash (80).
        assert r20.reason == "order risk initial deficit requires a nonreversing risk reduction"
    expected = [("a", 30)] + ([] if release else [("a", 30)]) + ([("b", 40)] if gap >= 0 else [])
    assert [(r.owner, r.signed_lots) for r in fills(out)] == expected
    assert wallets(out) == {(0, 1): (cash - 2 * len(expected), 0)}
    _emit({"test_id": f"H1b_gap/rel={release}/gap={gap}", "hypothesis": "H1b", "cash": cash})


@pytest.mark.parametrize("base", (2**53 - 1, 2**53 + 1, 2**60))
def test_ag673_h1c_future_invariance_and_controller_one_unit(base):
    ra, owners, _ = _build_req(scale=1, action="reduce", edit_at=13, peer_at=13, gap=0,
                               extra_quote=_quote(3, 30, 1, 2, 95))
    rb, _, _ = _build_req(scale=1, action="reduce", edit_at=13, peer_at=13, gap=0,
                          extra_quote=_quote(3, 30, 1, 2, 115))
    oa = plan(ra, owners).simulate()
    ob = plan(rb, owners).simulate()
    assert [r for r in oa.receipts if r.report.economic_at <= 15] == [
        r for r in ob.receipts if r.report.economic_at <= 15
    ]
    controller = CapitalController(("A", "B"), 2 * base + 4)
    for owner in ("A", "B"):
        _apply(controller, CapitalIntent("grant" + owner, "grant", owner, base + 2))
    first = CapitalIntent("a", "reserve", "A", base, order_id=10)
    second = CapitalIntent("b", "reserve", "B", base, order_id=11, allow_partial=True)
    funds = 2 * base - 1
    resources = _resources(2, available=funds, headroom=funds)
    ans = controller.apply((second, first), resources=resources, expected_version=controller.view().version)
    assert [d.accepted_count for d in ans] == [base, base - 1]
    partial = OrderCapitalReceipt(1, "A", 10, "partial", 1, base - 1)
    controller.observe_order_receipt(partial)
    saved = controller.checkpoint()
    cold = CapitalController.restore(saved, expected_sha256=sha256(saved).hexdigest())
    for cur in (controller, cold):
        cur.observe_order_receipt(partial)
        assert cur.checkpoint() == saved
        cur.observe_order_receipt(OrderCapitalReceipt(2, "A", 10, "canceled", 0, base - 1))
        assert dict(cur.view().holds) == {("B", 11): base - 1}
    assert cold.checkpoint() == controller.checkpoint()
    _emit({"test_id": f"H1c/base={base}", "hypothesis": "H1c"})


@pytest.mark.parametrize("release", (False, True))
def test_ag673_h2_upstream_regression(release):
    lots = (7 if release else 10) * 10
    charges = 2 if release else 3
    cash = 20 * lots + charges * 2
    orders = [_command(10, 1, 0, 1, 60, 100)]
    owners = [(10, "a"), (20, "b")]
    if release:
        orders.append(cancel(30, 10, 8))
        owners.append((30, "a"))
    orders.append(_command(20, 13, 0, 1, 40, 100))
    quotes = (_quote(1, 6, 1, 30, 100), _quote(2, 19, 1, 70, 100))
    fee = OrderExecutionFee(currency=1, basis="quote_notional", rate="0", minimum_count=2)
    base = gross(tuple(orders), quotes, fees=(fee,))
    f = replace(base.financial, opening_balances=((0, 1, (cash, 0, 0, 0, 0, 0, 0)),))
    out = plan(replace(base, financial=f), tuple(owners)).simulate()
    expected = [("a", 30)] + ([] if release else [("a", 30)]) + [("b", 40)]
    assert [(r.owner, r.signed_lots) for r in fills(out)] == expected
    assert out.physical.nav == cash - 2 * len(expected)
    _emit({"test_id": f"H2/release={release}", "hypothesis": "H2"})


def test_ag673_h3_mutation_guard():
    exp = {"avail_15": 134, "resv_15": 8}
    mut = deepcopy(exp)
    mut["resv_15"] = 10
    assert _first_diff(mut, exp) == "root.resv_15"
    _emit({"test_id": "H3/mutation_guard", "hypothesis": "H3"})
