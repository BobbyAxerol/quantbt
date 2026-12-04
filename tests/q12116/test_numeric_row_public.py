"""Public closed-bar numeric callback owns visible rows, never a market tape."""
import base64
from hashlib import sha256

import numpy as np
import pandas as pd

from quantbt import QuantBTEndpoint, StrategyContextRequirements

FIELDS = ('open', 'high', 'low', 'close', 'volume')


def plan():
    index = pd.date_range('2026-01-01', periods=3, freq='h', tz='UTC')
    data = pd.DataFrame(dict(open=[100.,110.,120.], high=[105.,125.,135.],
        low=[95.,105.,115.], close=[100.,120.,130.], volume=[10.,20.,30.]), index=index)
    return dict(name='numeric-visible-row', factory='native_event_strategy',
        kwargs=dict(initial_capital=10000., leverage=1., fee_rate=0., use_funding=False,
            native_backend='rust', execution_contract='event_lifecycle_v3_next_open',
            report_level='audit', reactive_runtime='legacy_python_loop', reactive_kernel_mode='single_pass'),
        data=data, symbols=('X',))


def packet(value):
    raw = value.tobytes()
    return dict(dtype=value.dtype.str, shape=list(value.shape), readonly=not value.flags.writeable,
        sha256=sha256(raw).hexdigest(), bytes_base64=base64.b64encode(raw).decode())


class VisibleRows:
    quantbt_requirements = StrategyContextRequirements(market=FIELDS, account=(), positions=(),
        fills='none', events='none', active_orders='none', context_mode='numeric')

    def __init__(self):
        self.rows = []
        self.open_calls = 0

    def on_bar_open(self, context, writer):
        self.open_calls += 1
        raise AssertionError('this declared public profile is CLOSED-bar only')

    def on_bar_close(self, context, writer):
        row = dict(bar=context.bar_index, timestamp_ns=context.timestamp_ns, fields={}, commands=[])
        for name in FIELDS:
            value = getattr(context, name + '_values')
            owner, chain = value, []
            while isinstance(owner, np.ndarray):
                chain.append(packet(owner))
                if owner.base is None:
                    break
                owner = owner.base
            row['fields'][name] = dict(visible=packet(value), chain=chain,
                terminal_type=type(owner).__name__, terminal_bytes=len(owner) if isinstance(owner, bytes) else None,
                scalar=getattr(context, name)(0))
        if context.bar_index == 0:
            handle = writer.market(0, 1, 1.)
            row['commands'].append(dict(order_handle=handle, symbol_id=0, side=1, qty=1., style='market'))
        self.rows.append(row)


def execute(inputs):
    strategy = VisibleRows()
    endpoint = getattr(QuantBTEndpoint, inputs['factory'])(**inputs['kwargs'])
    try:
        result = endpoint.simulate(data=inputs['data'], symbols=inputs['symbols'], strategy=strategy)
    except BaseException as error:
        error.quantbt_actor_trace = strategy.rows
        raise
    return result, strategy


def test_public_numeric_visible_rows_and_earliest_next_open():
    inputs = plan()
    result, actor = execute(inputs)
    assert actor.open_calls == 0
    assert [row['bar'] for row in actor.rows] == [0,1,2]
    assert [row['timestamp_ns'] for row in actor.rows] == inputs['data'].index.asi8.tolist()
    for row in actor.rows:
        for name, field in row['fields'].items():
            assert field['scalar'] == inputs['data'].iloc[row['bar']][name]
            assert field['visible']['shape'] == [1] and field['visible']['readonly']
            assert field['terminal_type'] == 'bytes' and field['terminal_bytes'] == 8
            assert all(item['shape'] == [1] for item in field['chain'])
    assert len(result.fills) == 1
    fill = result.fills[0]
    assert fill.timestamp == inputs['data'].index[1] and fill.price == 110. and fill.qty == 1.
    assert result.equity.iloc[-1] == 10020.
    assert result.positions.iloc[-1,0] == 1.
    assert result.metadata['execution_contract_id'] == 'event_lifecycle_v3_next_open'
