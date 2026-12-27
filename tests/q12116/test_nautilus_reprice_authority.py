"""A changed limit price is sent only after the venue has confirmed the cancel, for what is left."""
from decimal import Decimal
from types import SimpleNamespace as NS

import pytest

from quantbt.adapters.nautilus.owned_cycles import NautilusOwnedCycles, _State
from quantbt.core.orders import OrderAction, OrderCommand
from quantbt.core.parent_outcomes import ParentOutcomeFacts
from quantbt.core.schema import OrderSide, OrderType


class Canceled:
    client_order_id, ts_event = "tp", 1


def working(on_cancel, *, filled="0", leaves="2"):
    """A resting sell of 2 at 103 on a real 0.5 Nautilus price grid; `on_cancel` is the venue's answer."""
    objects = pytest.importorskip("nautilus_trader.model.objects")
    instrument = NS(price_increment=objects.Price.from_str("0.5"),
                    make_price=lambda value: objects.Price.from_str(f"{value:.1f}"))
    order = NS(is_closed=False, last_event=None, price=objects.Price.from_str("103.0"),
               leaves_qty=objects.Quantity.from_str(leaves), filled_qty=objects.Quantity.from_str(filled))
    controller = NautilusOwnedCycles(NS(cancel_order=lambda row: on_cancel(row)), NS(OrderCanceled=Canceled),
                                     {"A": instrument}, {}, NS())
    command = OrderCommand(timestamp=0, symbol="A", side=OrderSide.SELL, order_type=OrderType.LIMIT,
                           qty=2., price=103., order_id="tp")
    state = _State(command, ("tp",), ParentOutcomeFacts("tp"), order=order, native_id="tp", status="ACTIVE")
    controller.aliases = {"tp": state}
    controller.states = [state]
    controller.native_states = {"tp": state}
    sent = []
    controller._place = lambda row, **kw: sent.append((row.price, row.qty, order.is_closed))
    return controller, sent


def amend(price, **changes):
    return OrderCommand(timestamp=1, action=OrderAction.AMEND, symbol="A", target_order_id="tp", price=price, **changes)


def acknowledge(order):
    order.is_closed, order.last_event = True, Canceled()


@pytest.mark.parametrize("filled,leaves,left", [("0", "2", 2.), ("1", "1", 1.)])
def test_reprice_sends_only_the_remaining_lots_after_the_ack(filled, leaves, left):
    controller, sent = working(acknowledge, filled=filled, leaves=leaves)
    controller.apply(amend(102.5))
    assert sent == [(102.5, left, True)]
    assert controller.cancel_requests == {"tp": "ACK_CANCELED"}


def late(order):
    """The request is in flight: nothing has come back."""


def refused(order):
    order.last_event = NS(reason="too late to cancel")


def filled_first(order):
    order.is_closed, order.last_event = True, NS(client_order_id="tp", ts_event=1)


@pytest.mark.parametrize("answer", [late, refused, filled_first])
def test_no_replacement_without_a_cancel_ack(answer):
    controller, sent = working(answer)
    with pytest.raises(RuntimeError, match="no terminal acknowledgment"):
        controller.apply(amend(102.5))
    assert sent == [] and controller.cancel_requests == {"tp": "REQUESTED"} and not controller.replacing


def test_an_off_tick_amend_leaves_the_working_order_alone():
    controller, sent = working(lambda order: pytest.fail("the order must keep working"))
    controller.apply(amend(102.7))
    assert sent == [] and controller.cancel_requests == {}
    assert controller.events[-1]["reason"] in {"ORDER_PRICE_INVALID_TICK", "ORDER_PRICE_OFF_TICK"}


def test_the_price_grid_reads_the_native_integer():
    """A plain Decimal has no `raw`: only a venue price can pass the grid."""
    from quantbt.adapters.nautilus.price_grid import native_grid_price
    objects = pytest.importorskip("nautilus_trader.model.objects")
    tick = objects.Price.from_str("0.5")
    instrument = NS(price_increment=tick, make_price=lambda value: objects.Price.from_str(str(value)))
    requested, native = native_grid_price(instrument, Decimal("102.5"))
    assert requested == native.as_decimal() == Decimal("102.5") and native.raw % tick.raw == 0
    with pytest.raises(AttributeError, match="raw"):
        native_grid_price(NS(price_increment=tick, make_price=lambda value: value), Decimal("102.5"))
