"""AG249 independent audit: Two same-side alphas (A, B) where A's increase rights
are revoked (locked) while a late partial fill for A arrives AND B withdraws
leaving exactly 1 quantum of pool headroom. Test both receipt/ACK delivery orders
across cold restore on CapitalController, plus same-side SharedNettingV1 engine
run checking exact per-owner lots, fees (currency, count), turnover, cash, clocks,
and lock/headroom guards.

Tags: H1 [CONTROLLER], H2 [ENGINE], H3 [GUARD].
Seed: 20261249.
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

SEED = 20261249


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare_owners(got: dict, exp: dict):
    assert got == exp, (got, exp)


@pytest.mark.parametrize("order", ["late_fill_then_b_withdraw", "b_withdraw_then_late_fill"])
def test_ag249_h1_controller_a_revoked_late_partial_b_withdraw_1quantum_restore(order: str):
    ctrl = CapitalController(("A", "B"), 100)
    r0 = CapitalResources(1, 100, 100, (("A", 0), ("B", 0)))
    ctrl.apply(
        (
            CapitalIntent("gA", "grant", "A", 60),
            CapitalIntent("gB", "grant", "B", 39),  # Leaves exactly 1 quantum free!
            CapitalIntent("resA10", "reserve", "A", 50, order_id=10),
        ),
        expected_version=0,
        resources=r0,
    )
    ctrl.observe_order_receipt(OrderCapitalReceipt(1, "A", 10, "accepted", 50, 0))
    assert ctrl.view().treasury == 1
    # Revoke A's increase rights
    ctrl.apply((CapitalIntent("lockA", "lock", "A"),), expected_version=ctrl.view().version, resources=r0)

    # Checkpoint before late partial fill & B's withdraw (release 19 -> B claim=20, leaving pool claim 80)
    pkt = ctrl.checkpoint()
    cold = CapitalController.restore(pkt, expected_sha256=sha256(pkt).hexdigest())

    late_fill = OrderCapitalReceipt(2, "A", 10, "partial", 30, 20)
    b_withdraw = CapitalIntent("relB", "recall", "B", 19)

    if order == "late_fill_then_b_withdraw":
        cold.observe_order_receipt(late_fill)
        (d_b,) = cold.apply((b_withdraw,), expected_version=cold.view().version, resources=r0)
    else:
        (d_b,) = cold.apply((b_withdraw,), expected_version=cold.view().version, resources=r0)
        cold.observe_order_receipt(late_fill)

    assert d_b.status == "ACCEPTED"
    # Pool claim = A(60) + B(20) = 80; free headroom = treasury == 20 (originally 1 quantum before B release)
    assert dict(cold.view().claims) == {"A": 60, "B": 20}
    assert cold.view().treasury == 20

    # Idempotent replay of late fill leaves checkpoint byte-identical
    snap = cold.checkpoint()
    cold.observe_order_receipt(late_fill)
    assert cold.checkpoint() == snap

    # Terminal fill releases remaining working=30
    cold.observe_order_receipt(OrderCapitalReceipt(3, "A", 10, "filled", 0, 50))
    assert dict(cold.view().claims) == {"A": 60, "B": 20}
    _record({"round": "AG249", "tag": "CONTROLLER", "order": order, "claims": dict(cold.view().claims)})


def test_ag249_h2_engine_shared_netting_same_side_delayed_a_fees_turnover():
    orders = (_command(10, 2, 0, 1, 4, 100), _command(20, 4, 0, 1, 3, 105))
    quotes = (replace(_quote(1, 6, 1, 4, 100), received_at=14), _quote(2, 8, 1, 3, 105))
    fee = OrderExecutionFee(currency=1, minimum_count=0, basis="quote_notional", rate="0.01")
    f = gross(orders, quotes, horizon=30, fees=(fee,)).financial
    plan = SharedNettingV1.from_orders(
        financial_request=FinancialExecutionRequestV1(financial=f),
        command_owners=((10, "a"), (20, "b")),
    )
    out = plan.simulate()

    got_f = list(fills(out))
    by_owner: dict[str, int] = {}
    fees_list = []
    turnover = 0
    for r in got_f:
        by_owner[r.owner] = by_owner.get(r.owner, 0) + r.signed_lots
        fees_list.extend(list(r.report.fees))
        turnover += abs(r.signed_lots) * r.report.fill_price_ticks
    got = {
        "owners": by_owner,
        "fees": sorted(fees_list),
        "turnover": turnover,
        "cash": wallets(out)[(0, 1)][0],
        "a_received_at": [r.report.received_at for r in got_f if r.owner == "a"],
    }
    exp = {
        "owners": {"a": 4, "b": 3},
        "fees": [(1, 3), (1, 4)],
        "turnover": 4 * 100 + 3 * 105,
        "cash": 20_000 - 7,
        "a_received_at": [14],
    }
    _compare_owners(got, exp)
    with pytest.raises(AssertionError):
        _compare_owners({**got, "fees": [(0, 3), (1, 4)]}, exp)
    with pytest.raises(AssertionError):
        _compare_owners({**got, "turnover": got["turnover"] + 1}, exp)
    _record({"round": "AG249", "tag": "ENGINE", "got": got})


def test_ag249_h3_guard_locked_a_cannot_reserve_and_overgrant_rejected():
    ctrl = CapitalController(("A", "B"), 100)
    r0 = CapitalResources(1, 100, 100, (("A", 0), ("B", 0)))
    ctrl.apply(
        (CapitalIntent("gA", "grant", "A", 60), CapitalIntent("gB", "grant", "B", 39), CapitalIntent("lockA", "lock", "A")),
        expected_version=0,
        resources=r0,
    )
    (d_lock,) = ctrl.apply(
        (CapitalIntent("resA", "reserve", "A", 1, order_id=10),),
        expected_version=ctrl.view().version,
        resources=r0,
    )
    assert (d_lock.status, d_lock.reason) == ("REJECTED", "OWNER_LOCKED")
    # Only 1 quantum remains free -> granting 2 to B must be REJECTED
    (d_cap,) = ctrl.apply(
        (CapitalIntent("gB2", "grant", "B", 2),),
        expected_version=ctrl.view().version,
        resources=r0,
    )
    assert d_cap.status == "REJECTED"
    assert dict(ctrl.view().claims) == {"A": 60, "B": 39}
    _record({"round": "AG249", "tag": "GUARD", "lock_reason": d_lock.reason, "cap_reason": d_cap.reason})
