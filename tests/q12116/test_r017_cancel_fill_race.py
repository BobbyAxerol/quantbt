"""AG-R017 defense-in-depth unit test (simulated callback, NOT a user-observed live failure).

The live Nautilus engine in owned_candle.py:145 runs with use_message_queue=False,
bar_execution=False, and trade_execution=False (synchronous matching), so cancel_order()
does not normally trigger a fill between request and ACK. This test simulates callbacks
delivering fills during cancel_order() to verify NautilusOwnedCycles adjusts remaining qty
accurately, fails loudly on full-fill/no-ACK, and activates waiting children properly.
"""
from __future__ import annotations

from decimal import Decimal
from types import SimpleNamespace as NS

import pytest

from quantbt.adapters.nautilus.owned_cycles import NautilusOwnedCycles, _State
from quantbt.core.orders import OrderAction, OrderActivationPolicy, OrderCommand
from quantbt.core.parent_outcomes import ParentOutcomeFacts
from quantbt.core.schema import OrderSide, OrderType


class _Tick(Decimal):
    raw = property(lambda self: int(self * 10))

    def as_decimal(self):
        return Decimal(self)


class _Inventory:
    def __init__(self, initial: float = 0.0):
        self.qty = initial

    def quantity(self, strategy_id, col):
        return self.qty

    def fill(self, *, strategy_id, symbol, delta, price, fee, bar, order_id):
        self.qty += delta


class _Recorder:
    def capture(self, event, *, source, cash_change):
        signed = event.last_qty if event.order_side == "BUY" else -event.last_qty
        return NS(
            signed_quantity=float(signed),
            price=float(event.last_px),
            commission=0.0,
            timestamp_ns=int(event.ts_event),
        )


def _setup_reprice(
    *,
    new_filled: str,
    new_leaves: str,
    reduce_only: bool = False,
    owned: float = 0.0,
    emit_ack: bool = True,
    route_fill_via_controller: bool = False,
    full_fill_last_event: bool = False,
):
    class NativeCanceled:
        def __init__(self, cid, ts):
            self.client_order_id = cid
            self.ts_event = ts

    class NativeFilled:
        def __init__(self, cid, ts, last_qty, order_side="SELL", last_px="103"):
            self.client_order_id = cid
            self.ts_event = ts
            self.last_qty = Decimal(last_qty)
            self.last_px = Decimal(last_px)
            self.order_side = order_side

    order = NS(is_closed=False, price=Decimal("103"), leaves_qty=Decimal("2"), filled_qty=Decimal("0"), last_event=None)
    placed = []
    inventory = _Inventory(owned)
    events = []
    money = NS(fill=lambda fact, **kw: None)

    def cancel_order(target_order):
        prev_filled = Decimal(str(target_order.filled_qty))
        target_order.filled_qty = Decimal(new_filled)
        target_order.leaves_qty = Decimal(new_leaves)
        delta_filled = target_order.filled_qty - prev_filled
        if full_fill_last_event:
            fill_ev = NativeFilled("native-1", 9, str(delta_filled))
            target_order.last_event = fill_ev
            target_order.is_closed = True
            if route_fill_via_controller:
                controller.filled(fill_ev)
            return
        if route_fill_via_controller and delta_filled > 0:
            fill_ev = NativeFilled("native-1", 9, str(delta_filled))
            controller.filled(fill_ev)
        if emit_ack:
            ack = NativeCanceled("native-1", 10)
            target_order.last_event = ack
            target_order.is_closed = True
            controller.canceled(ack)
        else:
            target_order.is_closed = False
            target_order.last_event = None

    strategy = NS(
        cancel_order=cancel_order,
        execution_recorder=_Recorder(),
        observe_cash_change=lambda ev: 0.0,
        money_observer=money,
    )
    controller = NautilusOwnedCycles(
        strategy,
        NS(OrderCanceled=NativeCanceled, OrderFilled=NativeFilled),
        {"A": NS(make_price=_Tick, make_qty=Decimal, price_increment=_Tick("0.5"))},
        {"A": 0},
        inventory,
    )
    controller.event = lambda cmd, kind, status, **kw: events.append((cmd.order_id, kind, status))
    original = OrderCommand(
        timestamp=0, symbol="A", side=OrderSide.SELL, order_type=OrderType.LIMIT,
        qty=2.0, price=103.0, order_id="tp", reduce_only=reduce_only,
    )
    parent_facts = controller.parents.register("tp", ("tp",))
    state = _State(original, ("tp",), parent_facts, order=order, native_id="native-1")
    controller.aliases["tp"] = state
    controller.native_states["native-1"] = state
    controller.states = [state]
    controller._place = lambda command, **kw: placed.append(command)
    return controller, placed, events


@pytest.mark.parametrize("filled,leaves,reduce_only,owned,expected_qty", [
    ("0.0", "2.0", False, 0.0, 2.0),   # no fill during cancel
    ("0.5", "1.5", False, 0.0, 1.5),   # partial fill during cancel
    ("0.5", "1.5", True, 1.0, 1.0),    # reduce_only clamped to remaining inventory
    ("0.5", "1.5", True, 0.0, None),   # reduce_only partial fill leaves zero reducible inventory -> NO_REMAINING_QTY
])
def test_r017_reprice_re_reads_leaves_qty_after_cancel_ack(filled, leaves, reduce_only, owned, expected_qty):
    controller, placed, events = _setup_reprice(
        new_filled=filled, new_leaves=leaves, reduce_only=reduce_only, owned=owned,
    )
    amended = OrderCommand(timestamp=1, action=OrderAction.AMEND, symbol="A", target_order_id="tp", price=102.5)
    controller.apply(amended)
    if expected_qty is None:
        assert placed == []
        assert any(k == "reprice_cancel_replace" and s == "NO_REMAINING_QTY" for _, k, s in events)
        assert not any(k == "reprice_cancel_replace" and s == "ACCEPTED" for _, k, s in events)
    else:
        assert len(placed) == 1
        assert placed[0].qty == expected_qty
        assert any(k == "reprice_cancel_replace" and s == "ACCEPTED" for _, k, s in events)


def test_r017_explicit_amend_qty_subtracts_fill_during_cancel():
    # qty on AMEND is remaining quantity: requested 1.2 minus 0.5 filled during cancel -> place 0.7.
    controller, placed, events = _setup_reprice(new_filled="0.5", new_leaves="1.5")
    amended = OrderCommand(timestamp=1, action=OrderAction.AMEND, symbol="A", target_order_id="tp", qty=1.2, price=102.5)
    controller.apply(amended)
    assert len(placed) == 1
    assert placed[0].qty == pytest.approx(0.7, abs=1e-12)
    assert any(k == "reprice_cancel_replace" and s == "ACCEPTED" for _, k, s in events)


def test_r017_reduce_only_no_remaining_activates_waiting_child_once():
    # Realistic sequence: reduce_only order partially fills 0.5 via filled() (closing the last 0.5 long owned),
    # then receives OrderCanceled ACK. Remaining reducible qty is 0 -> NO_REMAINING_QTY (not placed).
    # Because filled() set ever_filled=True, the ON_PARENT_FIRST_FILL child MUST be submitted exactly once.
    controller, placed, events = _setup_reprice(
        new_filled="0.5", new_leaves="1.5", reduce_only=True, owned=0.5,
        route_fill_via_controller=True,
    )
    child_cmd = OrderCommand(
        timestamp=0, symbol="A", side=OrderSide.SELL, order_type=OrderType.LIMIT,
        qty=1.0, price=105.0, order_id="child", parent_order_id="tp",
        activation_policy=OrderActivationPolicy.ON_PARENT_FIRST_FILL,
    )
    child = _State(child_cmd, ("child",), ParentOutcomeFacts("child"), status="WAITING_PARENT")
    controller.states.append(child)
    submitted = []
    controller._submit = lambda st: submitted.append(st.command.order_id)
    amended = OrderCommand(timestamp=1, action=OrderAction.AMEND, symbol="A", target_order_id="tp", price=102.5)
    controller.apply(amended)
    assert controller.replacing == set()
    assert placed == []
    assert any(k == "reprice_cancel_replace" and s == "NO_REMAINING_QTY" for _, k, s in events)
    assert submitted == ["child"]


def test_r017_full_fill_with_order_filled_last_event_raises_without_releasing_waiters():
    # Realistic full-fill race: last_event is OrderFilled (not OrderCanceled) -> cancel() fails loudly
    # with RuntimeError('acknowledgment'), does NOT place replacement, and does NOT call release_waiters().
    controller, placed, _ = _setup_reprice(
        new_filled="2.0", new_leaves="0.0", emit_ack=False, full_fill_last_event=True,
    )
    released = []
    controller.release_waiters = lambda: released.append("called")
    amended = OrderCommand(timestamp=1, action=OrderAction.AMEND, symbol="A", target_order_id="tp", price=102.5)
    with pytest.raises(RuntimeError, match="acknowledgment"):
        controller.apply(amended)
    assert placed == []
    assert released == []


def test_r017_cancel_without_ack_raises_and_does_not_place_or_release():
    controller, placed, _ = _setup_reprice(new_filled="0.5", new_leaves="1.5", emit_ack=False)
    released = []
    controller.release_waiters = lambda: released.append("called")
    amended = OrderCommand(timestamp=1, action=OrderAction.AMEND, symbol="A", target_order_id="tp", price=102.5)
    with pytest.raises(RuntimeError, match="acknowledgment"):
        controller.apply(amended)
    assert placed == []
    assert released == []


@pytest.mark.parametrize("protected", [False, True])
@pytest.mark.parametrize("ack", [False, True])
def test_flat_during_cancel_does_not_reenter_cancel(protected, ack):
    from quantbt.adapters.nautilus.owned_cycles import _Cycle, identity
    from quantbt.core.owned_protection import OwnedProtectionV2

    controller, placed, events = _setup_reprice(
        new_filled="0.5", new_leaves="1.5", reduce_only=True, owned=0.5,
        route_fill_via_controller=True, emit_ack=ack,
    )
    state = controller.states[0]
    if protected:
        controller.cycles[identity(state.command)] = _Cycle(
            OwnedProtectionV2(0.05, 0.03), state.command, {"group"}, entered=True, sign=1,
        )
    amend = OrderCommand(timestamp=1, action=OrderAction.AMEND, symbol="A", target_order_id="tp", price=102.5)
    if ack:
        controller.apply(amend)
    else:
        with pytest.raises(RuntimeError, match="acknowledgment"):
            controller.apply(amend)
    assert sum(k == "cancel" for _, k, _ in events) == 1
    assert len(controller.cancel_acks) == int(ack)
    assert not placed and not controller.replacing and not controller.cycles


def test_partial_during_cancel_does_not_modify_pending_cancel():
    controller, placed, _ = _setup_reprice(
        new_filled="0.5", new_leaves="1.5", reduce_only=True, owned=1.0,
        route_fill_via_controller=True,
    )
    controller.strategy.modify_order = lambda *args, **kw: pytest.fail("modify during pending cancel")
    controller.apply(OrderCommand(timestamp=1, action=OrderAction.AMEND, symbol="A",
                                  target_order_id="tp", price=102.5))
    assert [p.qty for p in placed] == [0.5]
    assert len(controller.cancel_acks) == 1


def test_cancel_fill_independent_of_decimal_context():
    from decimal import Inexact, localcontext

    controller, placed, _ = _setup_reprice(new_filled="0.000001", new_leaves="1.999999")
    with localcontext() as ctx:
        ctx.prec = 6
        ctx.traps[Inexact] = True
        controller.apply(OrderCommand(timestamp=1, action=OrderAction.AMEND, symbol="A",
                                      target_order_id="tp", price=102.5))
    assert [p.qty for p in placed] == [1.999999]
