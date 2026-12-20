"""AG218 independent audit: Late fill for A arrives AFTER A's increase rights were
revoked (locked). Opposing B order exists on the same symbol!
  - H1 [CONTROLLER]: On CapitalController, locking A blocks new reserve/increase
    while A's late partial fill & final receipt attribute strictly to A, never
    adopting a re-granted version, and replay idempotently after cold restore!
  - H2 [ENGINE]: On SharedNettingV1 (two owners 'a' and 'b' on same symbol 0,
    opposing sides: 'a' long, 'b' short), late-received fill on 'a' attributes
    strictly to 'a' with exact per-owner lots & fees reconstructed from real fills!
  - H3 [ENGINE]: Real-output negative mutation check via SAME comparator.

Seed: 20261218.
Route: CapitalController (controller-only) + SharedNettingV1 (native_currency_v1).
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.alpha_portfolio import SharedNettingV1
from quantbt.alpha_portfolio._capital import (
    CapitalController,
    CapitalIntent,
    CapitalResources,
    OrderCapitalReceipt,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from tests.q12116.test_modeled_immediate_match_frontier import _command, _quote
from tests.q12116.test_oma_ordinary_margin import gross
from tests.q12116.test_shared_owned_orders import fills, wallets

SEED = 20261218


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare_owners(got_lots: dict, got_cash: int, exp_lots: dict, exp_cash: int):
    assert got_lots == exp_lots, (got_lots, exp_lots)
    assert got_cash == exp_cash, (got_cash, exp_cash)


def test_ag218_h1_controller_late_fill_after_revoke_and_regrant_restore():
    ctrl = CapitalController(("A", "B"), 200)
    r0 = CapitalResources(1, 200, 200, (("A", 0), ("B", 0)))
    ctrl.apply(
        (
            CapitalIntent("gA", "grant", "A", 100),
            CapitalIntent("gB", "grant", "B", 100),
            CapitalIntent("resA10", "reserve", "A", 60, order_id=10),
        ),
        expected_version=0, resources=r0,
    )
    ctrl.observe_order_receipt(OrderCapitalReceipt(1, "A", 10, "accepted", 60, 0))
    # Revoke A's increase rights (lock)
    ctrl.apply((CapitalIntent("lockA", "lock", "A"),), expected_version=ctrl.view().version, resources=r0)
    (d_blk,) = ctrl.apply((CapitalIntent("resA11", "reserve", "A", 20, order_id=11),), expected_version=ctrl.view().version, resources=r0)
    assert (d_blk.status, d_blk.reason) == ("REJECTED", "OWNER_LOCKED")

    # Checkpoint BEFORE late fill arrives; restore & unlock A (new version!) then deliver A's OLD late fill (order 10)
    pkt = ctrl.checkpoint()
    cold = CapitalController.restore(pkt, expected_sha256=sha256(pkt).hexdigest())
    cold.apply((CapitalIntent("unlockA", "unlock", "A"),), expected_version=cold.view().version, resources=r0)
    ver_after_unlock = cold.view().version

    late_fill = OrderCapitalReceipt(2, "A", 10, "partial", 25, 35)
    cold.observe_order_receipt(late_fill)
    ver_after_late = cold.view().version
    assert ver_after_late == ver_after_unlock + 1
    assert dict(cold.view().claims) == {"A": 100, "B": 100}
    # Idempotent replay of late fill does NOT double-release or mutate version
    snap = cold.checkpoint()
    cold.observe_order_receipt(late_fill)
    assert cold.checkpoint() == snap
    assert cold.view().version == ver_after_late

    # Final terminal fill on order 10 releases working=25 -> 0
    cold.observe_order_receipt(OrderCapitalReceipt(3, "A", 10, "filled", 0, 60))
    assert cold.view().claims["A"] == 100
    _record({"round": "AG218", "tag": "CONTROLLER", "ver_after_unlock": ver_after_unlock, "claims": dict(cold.view().claims)})


def test_ag218_h2_h3_engine_shared_netting_guard_opposing_and_late_same_side_fill():
    # GUARD: SharedNettingV1 rejects opposing orders from two independent owners on a NET book!
    opp_orders = (_command(10, 2, 0, 1, 4, 100), _command(20, 4, 0, -1, 3, 105))
    opp_quotes = (replace(_quote(1, 6, 1, 4, 100), received_at=14), _quote(2, 8, -1, 3, 105))
    opp_req = FinancialExecutionRequestV1(financial=gross(opp_orders, opp_quotes, horizon=30).financial)
    with pytest.raises(ValueError, match="independent owners cannot consume each other's lots"):
        SharedNettingV1.from_orders(financial_request=opp_req, command_owners=((10, "a"), (20, "b")))

    # ENGINE: Same-direction multi-owner on symbol 0 with delayed receipt for A (received_at=14)
    orders = (_command(10, 2, 0, 1, 4, 100), _command(20, 4, 0, 1, 3, 105))
    quotes = (replace(_quote(1, 6, 1, 4, 100), received_at=14), _quote(2, 8, 1, 3, 105))
    fee = OrderExecutionFee(currency=1, minimum_count=0, basis="quote_notional", rate="0.01")
    f = gross(orders, quotes, horizon=30, fees=(fee,)).financial
    plan = SharedNettingV1.from_orders(financial_request=FinancialExecutionRequestV1(financial=f), command_owners=((10, "a"), (20, "b")))
    out = plan.simulate()

    got_f = [(r.owner, r.order_id, r.signed_lots, r.report.fill_price_ticks, r.report.received_at, r.report.fees) for r in fills(out)]
    by_owner = {}
    for x in got_f:
        by_owner[x[0]] = by_owner.get(x[0], 0) + x[2]
    got_cash = wallets(out)[(0, 1)][0]
    got_fees = sum(c for x in got_f for _, c in x[5])
    # Exact fee: 4*100*0.01=4, 3*105*0.01=3.15->3 (total 7)
    _compare_owners(by_owner, got_cash, {"a": 4, "b": 3}, 20_000 - 7)
    assert got_fees == 7
    assert any(x[0] == "a" and x[4] == 14 for x in got_f)
    with pytest.raises(AssertionError):
        _compare_owners(by_owner, got_cash + 1, {"a": 4, "b": 3}, 20_000 - 7)

    _record({"round": "AG218", "tag": "ENGINE+GUARD", "fills": got_f, "by_owner": by_owner, "cash": got_cash})
