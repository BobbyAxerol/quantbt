"""Concurrent recalls debit one shared frontier across retries and restores."""

from dataclasses import replace
from hashlib import sha256
import pytest

from quantbt.alpha_portfolio._capital import (
    CapitalController,
    CapitalIntent,
    CapitalResources,
    ExternalCapitalReceipt,
    OrderCapitalReceipt,
)
from quantbt.contracts._shared import ContractError


def _resume(controller):
    packet = controller.checkpoint()
    restored = CapitalController.restore(
        packet, expected_sha256=sha256(packet).hexdigest()
    )
    assert restored.checkpoint() == packet
    return restored


@pytest.mark.parametrize("order", [("A", "B"), ("B", "A")])
@pytest.mark.parametrize("reverse", [True, False])
@pytest.mark.parametrize("cash", [29, 30, 31, 40])
@pytest.mark.parametrize("paid", [0, 10])
@pytest.mark.parametrize("shift", [0, 2**53])
def test_claim_transfer_and_recall_cannot_both_spend_the_cancel(
    order, reverse, cash, paid, shift
):
    ctrl = CapitalController(order, 100)

    def apply(resources, *actions):
        return ctrl.apply(
            actions, expected_version=ctrl.view().version, resources=resources
        )

    resources = CapitalResources(1, 100, 100, ())
    apply(
        resources,
        CapitalIntent("a", "grant", "A", 60),
        CapitalIntent("b", "grant", "B", 40),
        CapitalIntent("res", "reserve", "A", 50, order_id=shift + 1),
    )
    first = OrderCapitalReceipt(shift, "A", shift + 1, "partial", 30, 20)
    ctrl.observe_order_receipt(first)
    ctrl = _resume(ctrl)
    hold = ctrl.order_hold("A", shift + 1)
    assert (hold.working, hold.committed, hold.terminal) == (30, 20, False)
    apply(resources, CapitalIntent("lock", "lock", "A"))
    margins = (("A", 20), ("B", 30))
    wait = CapitalResources(2, 60, 60, margins, pending_owner=("A",))
    move = CapitalIntent("pre", "reallocate", "A", 30, True, target_alpha="B")
    (blocked,) = apply(wait, move)
    assert (blocked.status, blocked.reason) == ("WAIT", "PENDING_OWNER_RECEIPT")
    canceled = OrderCapitalReceipt(shift + 1, "A", shift + 1, "canceled", 0, 20)
    ctrl.observe_order_receipt(canceled)
    if paid:
        ctrl.observe_external_receipt(ExternalCapitalReceipt(shift + 2, 3, -paid))
    ctrl = _resume(ctrl)
    version = ctrl.checkpoint()
    for receipt in (first, canceled):
        ctrl.observe_order_receipt(receipt)
    with pytest.raises(ContractError, match="DUPLICATE_RECEIPT_CONFLICT"):
        ctrl.observe_order_receipt(replace(canceled, committed=21))
    assert ctrl.checkpoint() == version
    state = CapitalResources(3, cash, 35, margins)
    pair = (
        replace(move, action_key="post"),
        CapitalIntent("recall", "recall", "B", 10, True),
    )
    decisions = apply(state, *(pair[::-1] if reverse else pair))
    limit = min(cash, 35)
    amounts = {}
    for name in order:
        amounts[name] = min(limit, 30 if name == "A" else 10)
        limit -= amounts[name]
    assert [(d.alpha, d.accepted_count) for d in decisions] == [
        (name, amounts[name]) for name in order
    ]
    ctrl = _resume(ctrl)
    saved = ctrl.checkpoint()
    assert apply(state, *pair) == decisions
    assert ctrl.checkpoint() == saved
    view = ctrl.view(authoritative_root_count=100 - paid)
    assert view.treasury == amounts["B"] - paid
    assert dict(view.claims) == {
        "A": 60 - amounts["A"],
        "B": 40 + amounts["A"] - amounts["B"],
    }
    assert view.root_residual_count == 0 and not view.holds
    assert not ctrl.allows_increase("A", 1, resources=state)
    assert ctrl.allows_increase("A", 1, resources=state, reduce_only=True)
    assert not ctrl.allows_increase("B", 1, resources=state)
    (refused,) = apply(
        state, CapitalIntent("late", "reserve", "B", 1, order_id=shift + 2)
    )
    assert refused.reason == "RESOURCE_LIMIT" and refused.accepted_count == 0


@pytest.mark.parametrize("ids", [(2**53, 2**53 + 1), ("old", "new")])
@pytest.mark.parametrize("old_first", [True, False])
@pytest.mark.parametrize("cold", [True, False])
def test_mixed_retry_cannot_reopen_an_old_budget(ids, old_first, cold):
    ctrl = CapitalController(("A", "B"), 100)

    def apply(state, *actions):
        return ctrl.apply(
            actions, expected_version=ctrl.view().version, resources=state
        )

    prior = CapitalResources(ids[0], 100, 100, ())
    current = CapitalResources(ids[1], 10, 10, ())
    apply(
        prior,
        CapitalIntent("ga", "grant", "A", 60),
        CapitalIntent("gb", "grant", "B", 40),
    )
    debit = CapitalIntent("recall", "recall", "B", 10)
    (accepted,) = apply(prior, debit)
    assert accepted.accepted_count == 10
    apply(current, CapitalIntent("lock", "lock", "A"))
    if cold:
        ctrl = _resume(ctrl)
    snapshot = ctrl.checkpoint()
    assert apply(prior, debit) == (accepted,)
    fresh = CapitalIntent("reserve", "reserve", "A", 1, order_id=1)
    batch = (debit, fresh) if old_first else (fresh, debit)
    with pytest.raises(ContractError, match="STALE_RESOURCE_FRONTIER"):
        apply(prior, *batch)
    assert ctrl.checkpoint() == snapshot
    blocked, retry = apply(current, *batch)
    assert (blocked.status, blocked.reason) == ("REJECTED", "OWNER_LOCKED")
    assert retry == accepted
    (peer,) = apply(current, CapitalIntent("other", "reserve", "B", 10, order_id=1))
    assert peer.accepted_count == 10
    assert ctrl.view().treasury == 10
    assert dict(ctrl.view().claims) == {"A": 60, "B": 30}
