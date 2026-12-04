"""Independent boundaries for the admitted shared-capacity rounding repair."""
import math
import pytest
from quantbt.core.capacity_quantity import capacity_quantity_floor


@pytest.mark.parametrize('capacity,step,want', [
    (0.9999999999999, 1., 0.), (0.09999999999999, .1, 0.),
    (.3, .1, 3*.1), (.7, .1, 7*.1), (1., .1, 1.),
    (0., 1., 0.), (1.99, 1., 1.), (2., 1., 2.),
    (3e-9, 1e-9, 3*1e-9), (1.999999999e-9, 1e-9, 1e-9),
    (3e-323, 5e-323, 0.), (1e-323, 5e-324, 1e-323),
    (math.nextafter(1., 0.), 1., 1.),
    (9_007_199_254_740_991., 1., 9_007_199_254_740_991.),
])
def test_capacity_uses_the_lot_floor_with_only_bounded_binary_grid_noise(capacity, step, want):
    assert capacity_quantity_floor(capacity, step) == want


@pytest.mark.parametrize('capacity,step', [
    (1., 1e-300), (1e308, 1e-308), (9_007_199_254_740_992., 1.),
    (-1., 1.), (1., -1.), (float('inf'), 1.), (1., float('nan')),
    (True, 1.), (1., False),
])
def test_unknown_or_unrepresentable_quantized_capacity_never_becomes_zero_liquidity(capacity, step):
    with pytest.raises(ValueError):
        capacity_quantity_floor(capacity, step)


@pytest.mark.parametrize('capacity', [0., 1e-300, .3, 1., 1e300])
def test_explicit_continuous_quantity_model_does_not_invent_a_lot_grid(capacity):
    assert capacity_quantity_floor(capacity, 0.) == capacity


def owner(capacity, step):
    from types import SimpleNamespace
    import numpy as np
    from quantbt.core.candle_capacity import CandleFillCapacityV1
    return SimpleNamespace(chronology=SimpleNamespace(fill_capacity=CandleFillCapacityV1(((capacity,),))),
        _capacity_bar=0, _capacity_used=np.zeros(1), _capacity_total=np.zeros(1),
        constraints=SimpleNamespace(qty_step=np.array([step])), equity=17.)


def test_original_shared_available_helper_no_longer_grants_a_whole_ineligible_lot():
    from quantbt.backends.chronological_capacity import available
    assert available(owner(.9999999999999, 1.), 0) == 0.


def test_over_budget_commit_refuses_before_any_financial_or_journal_access():
    from types import SimpleNamespace
    from quantbt.backends.native_event_commit import commit_execution
    o=owner(.9999999999999, 1.)
    # There is deliberately no command, position or journal on this passive
    # double: validation must fail before touching any of those authorities.
    with pytest.raises(ValueError, match='declared capacity'):
        commit_execution(o, 0, SimpleNamespace(symbol_col=0), qty=1., exec_price=100.,
            fee_cost=1., close=100., trade_notional=100., parent_fully_filled=True)
    assert o.equity == 17. and o._capacity_used[0] == o._capacity_total[0] == 0.


def test_fractional_grid_consumption_is_cumulative_once_and_exhausts_the_budget():
    from types import SimpleNamespace
    from quantbt.backends.chronological_capacity import available,commit
    o=owner(.3, .1);state=SimpleNamespace(symbol_col=0)
    commit(o,state,.1);commit(o,state,.2)
    assert o._capacity_used[0] == o._capacity_total[0] == 3*.1
    assert available(o,0) == 0.
