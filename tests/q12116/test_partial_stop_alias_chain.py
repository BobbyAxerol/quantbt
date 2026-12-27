"""Only an accepted replacement can extend the alias chain of a live stop."""

from dataclasses import replace

import pytest

from quantbt import OrderAction, OrderCommand, OrderType, TimeInForce
from quantbt.core.event import REJECT_UNKNOWN_ORDER

from .test_r3_b_chronology import _commands, _market, _run
from .test_reopen_expiry import interrupted
from .test_triggered_replace_contention import RATE, _ledger


@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("route", ["orders", "strategy"])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("target", ["root", "middle", "stop", "expired"])
@pytest.mark.parametrize("cancel", [False, True])
def test_edit_after_rejected_successor_and_partial_fill(
    version, backend, route, side, target, cancel
):
    _, entry, stop = interrupted(side, OrderType.STOP_LIMIT)
    frame = _market(*[(100 + side * d,) * 4 for d in (0, 0, -10, -14, 20, -14, 4)])
    root = replace(stop, order_id="root")
    middle = replace(
        stop, order_id="middle", action=OrderAction.REPLACE, target_order_id="root"
    )
    live = replace(stop, action=OrderAction.REPLACE, target_order_id="middle")
    expired = replace(
        live,
        timestamp=frame.index[3],
        target_order_id="root",
        order_id="expired",
        tif=TimeInForce.GTD,
        expires_at=frame.index[2],
    )
    edit = OrderCommand(
        timestamp=frame.index[5],
        order_id="edit",
        target_order_id=target,
        action=OrderAction.CANCEL if cancel else OrderAction.AMEND,
        qty=None if cancel else 1,
    )
    out = _run(
        frame,
        (entry, root, middle, live, expired, edit),
        version,
        backend,
        route=route,
        fee=RATE,
        capacity=(0, 5, 0, 0, 3, 0, 5),
    )
    audit = _commands(out)
    assert audit.loc["expired", "reject_reason"] == "REPLACEMENT_EXPIRED_AT_INGRESS"
    # Three sold at the first return. An unknown target cannot release or
    # resize the two remaining lots. A valid amend names one remaining lot.
    unknown = target == "expired"
    assert audit.loc["edit", "reject_code"] == (REJECT_UNKNOWN_ORDER if unknown else 0)
    leaves = 2 if unknown else int(not cancel)
    expected = [(1, "entry", 5 * side, 100), (4, "stop", -3 * side, 100 + 20 * side)]
    if leaves:
        expected.append((6, "stop", -leaves * side, 100 + 4 * side))
    _ledger(out, frame, expected)
    events = out.metadata["chronology_lifecycle_v1"]
    triggers = events.loc[events.event_name == "trigger"]
    assert list(zip(triggers.bar, triggers.order_id)) == [(2, "stop")]
    assert not audit.working_qty.any()
