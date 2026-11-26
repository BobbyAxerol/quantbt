"""A stop's accepted native trigger, not its stale submitted intent, activates it."""
import pytest
from quantbt.core.schema import OrderSide
from .test_nautilus_latched_stops import controller


@pytest.mark.parametrize('side,working,quote', [
    (OrderSide.SELL, 900., 940.), (OrderSide.BUY, 1100., 1060.),
])
def test_loosened_native_stop_does_not_activate_at_the_original_trigger(side, working, quote):
    owner, state, canceled, children, _ = controller(side)
    state.order.trigger_price = working
    owner.latch_stops('A', quote)
    assert not canceled and not children and not state.stop_latched


@pytest.mark.parametrize('side,working,quote', [
    (OrderSide.SELL, 980., 970.), (OrderSide.BUY, 1020., 1030.),
])
def test_tightened_native_stop_activates_without_a_fill_at_empty_supply(side, working, quote):
    owner, state, canceled, _, _ = controller(side)
    submitted = state.command.trigger_price
    state.order.trigger_price = working
    owner.latch_stops('A', quote)
    assert canceled == ['native-stop'] and state.stop_market_pending
    activation, = [row for row in owner.events if row['kind'] == 'stop_activation']
    assert activation['original_trigger'] == working
    assert activation['submitted_trigger'] == submitted
    assert activation['trigger_authority'] == 'native_working_order'


@pytest.mark.parametrize('working', [0., -1., float('nan'), float('inf')])
def test_invalid_native_working_trigger_is_not_replaced_by_a_caller_value(working):
    owner, state, canceled, children, _ = controller()
    state.order.trigger_price = working
    with pytest.raises(RuntimeError, match='working stop trigger'):
        owner.latch_stops('A', 940.)
    assert not canceled and not children and not state.stop_latched


def test_partial_native_fill_remains_activation_authority_after_trigger_change():
    owner, state, canceled, _, _ = controller()
    state.order.trigger_price = 900.
    state.facts.ever_filled = True
    owner.latch_stops('A', 1000.)
    assert canceled == ['native-stop'] and state.stop_market_pending
    activation, = [row for row in owner.events if row['kind'] == 'stop_activation']
    assert activation['original_trigger'] == 900.


def test_default_guard_does_not_inspect_or_activate_a_modified_trigger():
    owner, state, canceled, children, _ = controller(ceiling=None)
    state.order.trigger_price = float('nan')
    owner.latch_stops('A', 940.)
    assert not canceled and not children and not state.stop_latched
