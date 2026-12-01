"""Modeled V6 actions settle FX through the native spot book and client receipts."""

from dataclasses import replace
from hashlib import sha256
from types import SimpleNamespace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_action_cash import validate_spot_fill_cash
from quantbt.core.order_execution import OrderExecutionFee, OrderExecutionInstrument
from quantbt.core.outcome_source import OutcomeInvalid

from .test_modeled_physical_action_receipts import (
    CALLER_BYTES, CALLER_SCHEMA, PLAN, _actions, _balances, _client_views, _metrics,
    _position_facts, _rows, _run, action_request,
)
from .test_modeled_immediate_match_frontier import _command, _quote


def conversion_request(horizon, cross, *, foreign_fee=False, shortage=0):
    request = action_request(horizon, cross, foreign=True)
    data = request.financial
    bundle = data.order_bundle
    fee = OrderExecutionFee(currency=int(foreign_fee), basis='quote_notional', rate='0', minimum_count=1)
    market = OrderExecutionInstrument(symbol=1, definition_revision=1, kind='spot', base=1, quote=0,
        price_quantum='1', quantity_quantum='1', minimum_lots=1, maximum_lots=256,
        minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=10,
        maker_fees=(fee,), taker_fees=(fee,))
    amount_a = 36-2*int(foreign_fee)
    amount_b = 95-int(foreign_fee)
    beta = _command(108, 17, 1, -1, amount_b, 2, reduce_only=True)
    alpha = _command(109, 20, 0, -1, amount_a, 4, reduce_only=True)
    commands = tuple(replace(row, command=replace(row.command, symbol=1)) for row in (beta, alpha))
    quotes = (_quote(100, 20, -1, amount_b, 2), _quote(101, 23, -1, 20, 4),
              _quote(102, 25, -1, amount_a-20-shortage, 5))
    opportunities = tuple(replace(row, symbol=1) for row in quotes if row.available_at <= horizon)
    orders = replace(bundle, instruments=(*bundle.instruments, market),
        scheduled_commands=(*bundle.scheduled_commands, *commands), opportunities=(*bundle.opportunities, *opportunities))
    return replace(request, financial=replace(data, order_bundle=orders))


def _spot_fills(result):
    return [(row['account'], row['economic_at'], row['base_count'], row['price'])
            for row in _rows(result, 'account.operations') if row['parent_row'] is None and row['kind'] == 'SpotFill']


def _cash(result):
    return {key: count for key, count in _balances(result).items() if any(count)}


def _assert_conversion(result, horizon, *, foreign_fee=False):
    assert _position_facts(result) == [(0, 0, -148), (1, 0, 40)]
    settled = horizon >= 25
    beta_available = 198 if foreign_fee else 199
    alpha_final = 150 if foreign_fee else 158
    expected_spot = [(1, 20, -94 if foreign_fee else -95, '2'), (0, 23, -20, '4')]
    expected = {(1, 0): (beta_available, 0, 0, 0),
                (0, 0): (alpha_final if settled else (80 if foreign_fee else 79), 0, 0, 0)}
    if settled:
        expected_spot.append((0, 25, -14 if foreign_fee else -16, '5'))
    else:
        expected[(0, 1)] = (1, 14, 0, 0) if foreign_fee else (0, 16, 0, 0)
    assert _spot_fills(result) == expected_spot and _cash(result) == expected
    actions = _actions(result)
    assert actions['beta']['completion']['terminal_at_ns'] == 23
    assert actions['beta']['reporting_net_count'] == (94 if foreign_fee else 95)
    assert actions['alpha']['completion']['terminal_at_ns'] == (28 if horizon >= 28 else None)
    assert actions['alpha']['fx_basis_counts']['funding_count'] == -90
    assert actions['beta']['fx_basis_counts']['funding_count'] == 30
    rows = result.native.financial_action_receipt_frontier_v1()['rows']
    receipts = {row[5]: row for row in rows if row[3] == 109 and row[5] in (26, 28)}
    for received, row in receipts.items():
        assert row[4] == 0 and (row[-1] is not None) == (horizon >= received)
        if horizon < received:
            assert f'client-receipt:{row[0]}' in actions['alpha']['completion']['pending_obligation_ids']
    metrics = _metrics(result)
    assert [metrics[name] for name in ('closed_count', 'net_pnl', 'allocated_fee', 'win_rate')] == (
        [2, -192 if foreign_fee else -183, 25 if foreign_fee else 19, .5] if horizon >= 28
        else [1, 94 if foreign_fee else 95, 8 if foreign_fee else 6, 1.])


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
@pytest.mark.parametrize('horizon', (24, 25, 27, 28))
def test_real_spot_conversion_and_actual_receipts_close_each_modeled_action(cross, horizon):
    request = conversion_request(horizon, cross)
    _, native = _run(request)
    assert native.closed_outcomes()['closed_action']['status'] == 'unavailable'
    _assert_conversion(native.with_action_fx_basis((request,)), horizon)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_native_base_currency_fees_reduce_the_conversion_cash(cross):
    request = conversion_request(30, cross, foreign_fee=True)
    _, native = _run(request)
    _assert_conversion(native.with_action_fx_basis((request,)), 30, foreign_fee=True)


@pytest.mark.parametrize('cross', (False, True), ids=('isolated', 'pooled-cross'))
def test_conversion_restore_keeps_booked_cash_and_waits_for_last_client_fill(cross):
    root, middle, end = (conversion_request(at, cross) for at in (25, 27, 30))
    with NativeFinancialStreamSessionV2(root, outcome_plan=PLAN) as owner:
        _client_views(owner)
        result = owner.result()
        assert _cash(result) == {(0, 0): (158, 0, 0, 0), (1, 0): (199, 0, 0, 0)}
        rows = result.native.financial_action_receipt_frontier_v1()['rows']
        assert sorted((row[4], row[5]) for row in rows if row[-1] is None) == [(0, 26), (0, 28)]
        packet = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)
    restored, caller = NativeFinancialStreamSessionV2.restore(root, packet, outcome_plan=PLAN,
        expected_sha256=sha256(packet).hexdigest(), caller_schema=CALLER_SCHEMA)
    with restored:
        assert caller == CALLER_BYTES
        restored.append(middle, expected_generation=0)
        _client_views(restored)
        old = restored.result()
        assert _cash(old) == _cash(result) and _spot_fills(old) == _spot_fills(result)
        restored.append(end, expected_generation=1)
        _client_views(restored)
        assert restored.continuation_work()['physical_suffix'].original_nonzero_fills == 0
        view = restored.result(finalize=True).with_action_fx_basis((root, middle, end))
    _assert_conversion(view, 30)


def test_fx_liquidity_shortage_leaves_native_foreign_cash_open():
    request = conversion_request(30, False, shortage=1)
    _, native = _run(request)
    view = native.with_action_fx_basis((request,))
    assert _spot_fills(view)[-1] == (0, 25, -15, '5')
    assert _cash(view)[(0, 1)] == (0, 1, 0, 0)
    completion = _actions(view)['alpha']['completion']
    assert completion['status'] == 'open' and 'balance:0:1:reserved' in completion['pending_obligation_ids']
    assert _metrics(view)['closed_count'] == 1 and _metrics(view)['win_rate'] == 1.


def test_public_finite_backtest_settles_currency_with_its_original_order_receipts():
    endpoint = QuantBTEndpoint.event_driven(input_mode='orders', backend='rust', profile='audit',
                                          accounting_backend='native_currency_v1')
    request = conversion_request(30, True)
    result = endpoint.simulate(financial_request=request, outcome_plan=PLAN).with_action_fx_basis(request)
    _assert_conversion(result, 30)


@pytest.mark.parametrize('fault, reason', (
    ('quote', 'disagrees with native base, quote or fee postings'),
    ('fee', 'disagrees with native base, quote or fee postings'),
    ('owner', 'unsupported cash ownership or bucket'),
))
def test_spot_cash_and_fee_proof_rejects_a_mismatched_native_fact(fault, reason):
    _, result = _run(conversion_request(30, False))
    fills = {row['operation_id']: dict(row) for row in _rows(result, 'account.operations')
             if row['parent_row'] is None and row['kind'] == 'SpotFill'}
    rows = {name: [dict(row) for row in _rows(result, name)]
            for name in ('account.plan_currencies', 'account.cash_postings', 'account.fees')}
    first = next(iter(fills.values()))
    if fault == 'quote':
        first['price'] = '3'
    elif fault == 'fee':
        next(row for row in rows['account.fees'] if row['operation_row'] == first['row'])['count'] += 1
    else:
        posting = next(row for row in rows['account.cash_postings'] if row['operation_id'] == first['operation_id'])
        posting['account'] = 0
    with pytest.raises(OutcomeInvalid, match=reason):
        validate_spot_fill_cash(SimpleNamespace(rows=rows.__getitem__), fills)
