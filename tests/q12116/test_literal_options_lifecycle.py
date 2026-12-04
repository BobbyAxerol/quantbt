"""Full public synthetic option lifecycle and unavailable-fixing witnesses."""
from dataclasses import replace
from decimal import Decimal, ROUND_CEILING

import numpy as np
import pytest

from quantbt import QuantBTEndpoint
from tests.families_q12112.receipt_options import option_request
from tests.families_q12112.support import family_spec

CASES = ('expired-unpublished', 'recognized', 'partial-payment', 'final-payment', 'future-fixing-mutation')
CUTOFFS = (20, 21, 25, 27, 20)


def plans():
    rows = []
    for name, at in zip(CASES, CUTOFFS, strict=True):
        original = option_request(as_of=at)
        instruments = tuple(replace(binding, upper_price_ticks=int((Decimal(str(mark.value)) *
            Decimal('1.25') / Decimal(binding.price_quantum)).to_integral_value(rounding=ROUND_CEILING)))
            for binding, mark in zip(original.order_bundle.instruments, original.marks, strict=True))
        value = replace(original, order_bundle=replace(original.order_bundle, instruments=instruments,
            decision_times=tuple(time for time in (0, 19, 20, 21, 25, 27) if time <= at)))
        if name == 'future-fixing-mutation':
            value = replace(value, product_bundle=replace(value.product_bundle,
                events=tuple(replace(event, value='180') if event.event_id == 31_020 else event
                    for event in value.product_bundle.events)))
        expected = dict(cash=9_898_000, claim=0, option_lots=1, hedge_lots=-50, nav=None)
        if at >= 21:
            expected.update(claim=250_000, option_lots=0, nav=1002.3)
        if at >= 25:
            expected.update(cash=9_998_000, claim=150_000)
        if at >= 27:
            expected.update(cash=10_148_000, claim=0)
        rows.append(dict(name=name, request=value, expected=expected,
            kwargs=dict(input_mode='strategy', backend='rust',
                accounting_backend='native_currency_v1', report_level='audit')))
    return tuple(rows)


class Observe:
    def __init__(self):
        self.rows = []

    def on_order_event(self, context):
        view = context.observations
        self.rows.append(dict(received_at=int(context.received_at),
            known_balances=[context.known_balance_count(0, 0, bucket) for bucket in range(7)],
            known_positions=[context.known_position_count(0, symbol) for symbol in (0, 1)],
            received_report_reasons=list(view.received_report_reasons),
            array_schema=[list(item[:3]) + [list(item[3])] for item in view.array_schema],
            arrays={name:np.array(getattr(view, name), copy=True) for name, *_ in view.array_schema}))
        return ()


def execute(row):
    actor = Observe()
    endpoint = QuantBTEndpoint.options(financial_family=family_spec(
        row['request'], family='european_options_hedge'), **row['kwargs'])
    try:
        result = endpoint.simulate(financial_request=row['request'], strategy=actor)
    except BaseException as error:
        error.quantbt_actor_trace = actor.rows
        raise
    return result, actor


def test_prospective_option_clocks_bands_quantities_and_payoff():
    rows = plans()
    assert tuple(row['name'] for row in rows) == CASES
    for row, at in zip(rows, CUTOFFS, strict=True):
        value = row['request']
        assert value.as_of == at and value.retention == 'audit'
        assert [binding.upper_price_ticks for binding in value.order_bundle.instruments] == [13,125]
        commands = [item.command for item in value.order_bundle.scheduled_commands]
        assert [(cmd.side,cmd.demand_unit,cmd.demand_count,cmd.price_ticks) for cmd in commands] == [
            (1,'lots',1,10), (-1,'lots',50,100)]
        fixing = next(event for event in value.product_bundle.events if event.kind == 'fixing')
        expiry = next(event for event in value.product_bundle.events if event.kind == 'expiry')
        assert (fixing.economic_at,fixing.available_at,fixing.received_at) == (20,21,21)
        assert (expiry.economic_at,expiry.available_at,expiry.received_at) == (20,21,21)
        assert [(event.economic_at,event.payload[1]) for event in value.product_bundle.events
            if event.kind == 'payment'] == [(25,100_000),(27,150_000)]
        assert value.opening_balances == ((0,0,(10_000_000,0,0,0,0,0,0)),)
        # Finite risk-envelope bound from opening marks; no future fixing enters it.
        worst_gross = Decimal(13) + Decimal('0.50') * Decimal(125)
        adverse_short_pnl = Decimal('0.50') * (Decimal(125)-Decimal(100))
        assert worst_gross * Decimal('0.1') + adverse_short_pnl + Decimal('0.20') < Decimal('989.80')
        assert max(Decimal(125)-Decimal(100), Decimal(0)) == Decimal(25)
    left,right = rows[0]['request'],rows[-1]['request']
    assert left.order_bundle == right.order_bundle and left.carry_bundle == right.carry_bundle
    assert left.product_bundle.events[:2] == right.product_bundle.events[:2]
    assert [(a.event_id,a.value,b.value) for a,b in zip(left.product_bundle.events,
        right.product_bundle.events,strict=True) if a != b] == [(31_020,'125','180')]


@pytest.mark.parametrize('name', CASES)
def test_actual_public_option_lifecycle(name):
    row = next(row for row in plans() if row['name'] == name)
    result,actor = execute(row)
    expected = row['expected']
    balances = dict(zip(map(tuple,result.native.balance_keys.reshape(-1,2)),
        result.native.balance_counts.reshape(-1,7),strict=True))
    positions = dict(zip(map(tuple,result.native.position_keys.reshape(-1,2)),
        result.native.position_lots,strict=True))
    assert balances[(0,0)].tolist() == [expected['cash'],0,0,0,0,expected['claim'],0]
    assert positions == {(0,0):expected['option_lots'],(0,1):expected['hedge_lots']}
    assert result.native.order_execution.original_fill_count == 2
    if expected['nav'] is None:
        assert result.nav is None
    else:
        assert result.nav == pytest.approx(expected['nav'],abs=1e-9)
    assert actor.rows and max(item['received_at'] for item in actor.rows) <= row['request'].as_of
    if row['request'].as_of == 20:
        assert all(item['known_balances'][5] == 0 for item in actor.rows)
