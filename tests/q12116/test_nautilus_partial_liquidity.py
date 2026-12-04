"""Pure exogenous capacity/clock contracts; no optional native account execution."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace as NS

import pytest

from quantbt import NautilusCandleExecutionV2, NautilusVertexLiquidityV1, QuantBTEndpoint
from quantbt.core.nautilus_liquidity import is_native_candle_profile, plan_liquid_vertices
from quantbt.core.nautilus_liquidity_facts import NautilusLiquidityObserverV1, verify_native_liquidity
from .test_nautilus_candle_contract import fixture


def profile(path='OHLC', size=.001):
    index, data, base = fixture(path)
    result = NautilusCandleExecutionV2(base.chronology, price_ceiling=130.,
        liquidity=NautilusVertexLiquidityV1(sizes=tuple((size, size) for _ in range(9))))
    return index, data, result


@pytest.mark.parametrize('sizes', [[], (), ((-1., 1.),), ((True, 1.),), ((float('nan'), 1.),),
                                  ((1., float('inf')),), ([1., 1.],), ((1.,),)])
def test_liquidity_requires_finite_immutable_nonnegative_pairs(sizes):
    with pytest.raises(ValueError):
        NautilusVertexLiquidityV1(sizes=sizes)


@pytest.mark.parametrize('path', ['OHLC', 'OLHC'])
def test_book_precedes_quote_and_new_open_follows_previous_close(path):
    index, data, p = profile(path)
    calendar, quotes, books = plan_liquid_vertices(data, ['A'], p)
    assert len(books) == 9 and len(quotes) == 65
    assert books[1][0] == int(index.asi8[0]) + 1
    assert quotes[1][0] == int(index.asi8[0]) + 2
    assert books[-1][0] < quotes[-1][0] == int(index.asi8[-1])
    assert len([b for b in books if b[1] == 1]) == 4
    assert [b[3] for b in books if b[1] == 1] == (['OPEN', 'HIGH', 'LOW', 'CLOSE'] if path == 'OHLC' else ['OPEN', 'LOW', 'HIGH', 'CLOSE'])
    assert is_native_candle_profile(p)
    assert p.to_metadata()['opening_quote_offset_ns'].startswith('2+')
    assert p.to_metadata()['quantity_model'] == 'native_partial_declared_per_side_vertex_capacity'


@pytest.mark.parametrize('count', [8, 10])
def test_every_vertex_must_have_exactly_one_capacity_pair(count):
    _, data, p = profile()
    with pytest.raises(ValueError, match='cover every|extra unconsumed'):
        plan_liquid_vertices(data, ['A'], replace(p, liquidity=NautilusVertexLiquidityV1(sizes=((.001, .001),)*count)))


def test_total_feed_budget_includes_snapshots_and_quotes():
    _, data, p = profile()
    with pytest.raises(ValueError, match='book-plus-quote forecast'):
        plan_liquid_vertices(data, ['A'], replace(p, max_vertices=65))
    with pytest.raises(ValueError, match='quote_size'):
        replace(p, quote_size=1.)


def test_future_volume_cannot_supply_native_liquidity_or_change_earlier_plan():
    _, data, p = profile()
    original = plan_liquid_vertices(data, ['A'], p)
    data['A']['volume'] = [0., 1e99, 1.]
    assert plan_liquid_vertices(data, ['A'], p)[1:] == original[1:]
    data['A'].iloc[-1, 1] = 130.
    changed = plan_liquid_vertices(data, ['A'], p)
    assert tuple(row for row in changed[1] if row[1] < 2) == tuple(row for row in original[1] if row[1] < 2)


def observer():
    index, data, p = profile()
    _, quotes, books = plan_liquid_vertices(data, ['A'], p)
    return quotes, books, NautilusLiquidityObserverV1(books, {'A': 'A.native'}, {'A': .001}, int(index.asi8[-1]))


def test_quote_pulses_cannot_replenish_one_vertex_and_next_snapshot_can():
    quotes, books, o = observer()
    at = quotes[1][0]
    o.consume(instrument_id='A.native', timestamp_ns=at, signed_quantity=.001)
    assert o.remaining('A', 1, at) == 0
    assert o.remaining('A', 1, quotes[2][0]) == 0
    assert o.remaining('A', -1, at) == 1, 'bid/ask capacities are distinct'
    assert o.remaining('A', 1, books[2][0]) == 1, 'only a new declared snapshot replenishes'
    with pytest.raises(ValueError, match='exceed declared'):
        o.consume(instrument_id='A.native', timestamp_ns=quotes[2][0], signed_quantity=.001)


def test_multiple_orders_share_actual_side_capacity():
    quotes, _, o = observer()
    o.consume(instrument_id='A.native', timestamp_ns=quotes[1][0], signed_quantity=.001)
    with pytest.raises(ValueError, match='exceed declared'):
        o.consume(instrument_id='A.native', timestamp_ns=quotes[2][0], signed_quantity=.001)
    assert o.used[1][1] == 2, 'overflow remains captured rather than clamped or rolled back'


@pytest.mark.parametrize('quantity', [.0001, 0., float('inf')])
def test_missing_or_fractional_native_fill_lots_refuse(quantity):
    quotes, _, o = observer()
    with pytest.raises((ValueError, ArithmeticError)):
        o.consume(instrument_id='A.native', timestamp_ns=quotes[1][0], signed_quantity=quantity)


def test_capacity_proof_reconciles_complete_actual_fill_population():
    quotes, books, o = observer()
    facts = (NS(instrument_id='A.native', timestamp_ns=quotes[1][0], signed_quantity=.001),
             NS(instrument_id='A.native', timestamp_ns=books[2][0], signed_quantity=-.001))
    for fact in facts:
        o.consume(**vars(fact))
    proof = o.proof()
    verify_native_liquidity(proof, facts)
    with pytest.raises(ValueError, match='fill count'):
        verify_native_liquidity(proof, facts[:1])
    changed = deepcopy(proof)
    changed['used'] = ((99, 99),) + changed['used'][1:]
    with pytest.raises(ValueError, match='identity'):
        verify_native_liquidity(changed, facts)


def test_settlement_accepts_exhausted_working_leaves_but_rejects_inflight_or_unused_supply():
    from quantbt.adapters.nautilus.owned_cycles import NautilusOwnedCycles
    from quantbt.core.orders import OrderCommand
    from quantbt.core.schema import OrderSide, OrderType
    quotes, _, o = observer()
    c = OrderCommand(timestamp='2026-01-01T01:00:00Z', symbol='A', side=OrderSide.BUY,
                     order_type=OrderType.LIMIT, qty=.002, price=120.)
    order = NS(is_closed=False, is_inflight=False, price=120.)
    controller = NS(states=[NS(command=c, order=order, status='ACTIVE')],
                    live=NautilusOwnedCycles.live, now_ns=quotes[1][0], cycles={})
    with pytest.raises(RuntimeError, match='eligible order'):
        NautilusOwnedCycles.assert_vertex_settled(controller, 'A', 110., o)
    o.consume(instrument_id='A.native', timestamp_ns=controller.now_ns, signed_quantity=.001)
    NautilusOwnedCycles.assert_vertex_settled(controller, 'A', 110., o)
    order.is_inflight = True
    with pytest.raises(RuntimeError, match='in-flight'):
        NautilusOwnedCycles.assert_vertex_settled(controller, 'A', 110., o)


def test_facade_rejects_ignored_contract_and_keeps_explicit_partial_profile():
    _, _, p = profile()
    with pytest.raises(TypeError, match='supported candle profile'):
        QuantBTEndpoint.orders(backend='nautilus', execution_contract=object())
    endpoint = QuantBTEndpoint.orders(backend='nautilus', execution_contract=p, use_funding=False)
    assert endpoint.config.execution_contract is p


def test_sequence_notice_names_the_declared_partial_book_model():
    from quantbt.core.ohlcv_sequence_notice import assumptions_from_result
    notice = assumptions_from_result(NS(metadata={'execution_contract_id': 'nautilus_candle_liquidity_v2',
        'nautilus_candle_execution_v2': {'profile': {'path': 'OLHC'}}}))
    assert notice['path'] == 'OLHC' and not notice['observed_intrabar_order']
    assert notice['sequence_basis'] == 'DECLARED_NATIVE_VERTEX_BOOKS_AND_SETTLEMENT_QUOTES'


@pytest.mark.parametrize('tif', ['IOC', 'FOK'])
def test_partial_market_tif_is_explicit_and_does_not_silently_change_gtc(tif):
    from quantbt.core.orders import OrderCommand
    from quantbt.core.schema import OrderSide, OrderType, TimeInForce
    from quantbt.core.nautilus_liquidity import validate_partial_command
    _, _, p = profile()
    command = OrderCommand(timestamp='2026-01-01T01:00:00Z', symbol='A', side=OrderSide.BUY,
                           order_type=OrderType.MARKET, qty=.3)
    with pytest.raises(NotImplementedError, match='explicit IOC/FOK') as error:
        validate_partial_command(command, p)
    assert error.value.quantbt_preflight_refusal_v1['native_owner_started'] is False
    validate_partial_command(replace(command, tif=getattr(TimeInForce, tif)), p)


def test_partial_native_stop_retains_unchanged_live_leaves_at_crossed_price():
    from quantbt.adapters.nautilus.owned_cycles import NautilusOwnedCycles
    from quantbt.core.schema import OrderSide
    def unwanted(*a, **k):
        raise AssertionError('unchanged native partial protection must retain its original order')
    instrument = NS(make_price=lambda value: value, make_qty=lambda value: value)
    inventory = NS(quantity=lambda *args: .1, fill_count=0,
                   lots={('alpha', 0): NS(basis=1000.)})
    strategy = NS(current_quote=lambda symbol: 950., modify_order=unwanted)
    controller = NautilusOwnedCycles(strategy, None, {'A': instrument}, {'A': 'A.native'}, inventory)
    key = ('A', 'alpha')
    controller.cycles[key] = NS(policy=NS(take_profit_pct=.03, stop_loss_pct=.05),
                               sign=1, entered=True, groups={'cycle'})
    for role, price_field, price in [('tp', 'price', 1030.), ('sl', 'trigger_price', 950.)]:
        order = NS(is_closed=False, leaves_qty=.1, filled_qty=.1, quantity=.2, **{price_field: price})
        controller.protection[(key, role)] = NS(order=order, command=NS(side=OrderSide.SELL), status='PARTIALLY_FILLED')
    controller.cancel = controller._place = unwanted
    controller.synchronize(key)


@pytest.mark.parametrize('fault', ['missing', 'rejected', 'undersized'])
def test_settlement_refuses_live_inventory_with_missing_or_incomplete_protection(fault):
    from quantbt.adapters.nautilus.owned_cycles import NautilusOwnedCycles
    from quantbt.core.schema import OrderSide
    inventory = NS(quantity=lambda *args: .1)
    key = ('A', 'alpha')
    state = NS(order=NS(is_closed=fault == 'rejected', leaves_qty=.05 if fault == 'undersized' else .1),
               command=NS(side=OrderSide.SELL), status='REJECTED' if fault == 'rejected' else 'ACTIVE')
    controller = NS(cycles={key: NS(policy=NS(take_profit_pct=None, stop_loss_pct=.05))},
                    columns={'A': 0}, inventory=inventory, protection={} if fault == 'missing' else {(key, 'sl'): state},
                    states=[], live=NautilusOwnedCycles.live)
    with pytest.raises(RuntimeError, match='no settled full-quantity protection'):
        NautilusOwnedCycles.assert_vertex_settled(controller, 'A', 950.)


@pytest.mark.parametrize('filled,price', [(True, 1000.), (False, 950.)])
def test_partial_stop_cannot_silently_rearm_after_recovery_or_empty_trigger(filled, price):
    from quantbt.adapters.nautilus.owned_cycles import NautilusOwnedCycles
    from quantbt.core.orders import OrderCommand
    from quantbt.core.schema import OrderSide, OrderType
    quotes, _, liquidity = observer()
    c = OrderCommand(timestamp='2026-01-01T01:00:00Z', symbol='A', side=OrderSide.SELL,
                     order_type=OrderType.STOP_MARKET, qty=.002, trigger_price=950.)
    order = NS(is_closed=False, is_inflight=False, trigger_price=950.)
    state = NS(command=c, order=order, facts=NS(ever_filled=filled), status='PARTIALLY_FILLED' if filled else 'ACTIVE')
    controller = NS(states=[state], live=NautilusOwnedCycles.live, now_ns=quotes[1][0], cycles={})
    if not filled:
        liquidity.consume(instrument_id='A.native', timestamp_ns=controller.now_ns, signed_quantity=-.001)
    with pytest.raises(RuntimeError, match='persistent trigger authority'):
        NautilusOwnedCycles.assert_vertex_settled(controller, 'A', price, liquidity)
