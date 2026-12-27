"""A minimum waiver belongs to the pending order, including after failed edits."""

from dataclasses import replace
from decimal import Decimal

import pytest

from quantbt.backends.native_event import _NativeEventReactiveSession

from .test_event_quantity_amendment import amend, fixture


@pytest.mark.parametrize("reduce", [False, True])
@pytest.mark.parametrize("target_id", ["original", "alias"])
@pytest.mark.parametrize(
    "first", [0.05, 0.09999999999999, 0.1, 0.5, 0.9999999999999, 1.0]
)
@pytest.mark.parametrize("second", [0.29999999999999, 0.3])
def test_minimum_and_step_after_prior_edit(reduce, target_id, first, second):
    owner, target, events = fixture(step=0.1, minimum=1.0, reduce=reduce)
    before = (2.0, 50.0, 75.0)
    for tick, qty in enumerate((first, second, 1.1), 2):
        # Distinct prices ensure even a partially applied rejection is visible.
        cmd = replace(
            amend(qty, target_order_id=target_id, symbol="B"),
            price=90.0 + tick,
            trigger_price=80.0 + tick,
        )
        _NativeEventReactiveSession._apply_command(owner, tick, cmd)
        steps = int(Decimal(str(qty)) // Decimal("0.1"))
        accepted = steps >= (1 if reduce else 10)
        assert len(events) == tick - 1
        args, kwargs = events[-1]
        assert args[2] == ("amend" if accepted else "reject")
        if accepted:
            before = (steps * 0.1, cmd.price, cmd.trigger_price)
        else:
            assert kwargs["reject_code"] == 4
        assert (
            target.working_qty,
            target.working_price,
            target.working_trigger,
        ) == before
