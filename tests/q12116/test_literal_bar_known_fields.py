"""Visible market rows cannot carry a public ndarray owner for unseen bars."""
import base64
from hashlib import sha256
import json
import os
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from quantbt.strategies.context import StaleStrategyContextError, StrategyContextView
from quantbt.strategies.requirements import StrategyContextRequirements

FIELDS = ('open', 'high', 'low', 'close', 'volume')


def pack(value):
    raw = value.tobytes()
    return dict(dtype=value.dtype.str, shape=list(value.shape), readonly=not value.flags.writeable,
        sha256=sha256(raw).hexdigest(), bytes_base64=base64.b64encode(raw).decode('ascii'))


def test_numeric_market_rows_hide_unseen_owner_buffers(tmp_path):
    arrays = {name:np.array([[100. + offset], [200. + offset], [300. + offset]])
        for offset, name in enumerate(FIELDS)}
    for value in arrays.values():
        value.setflags(write=False)
    session = SimpleNamespace(generation=1, symbols=('X',), opens_arr=arrays['open'],
        volumes_arr=arrays['volume'], market_arrays=SimpleNamespace(**{name+'s':value for name,value in arrays.items()}))
    requirements = StrategyContextRequirements(market=FIELDS, account=(), positions=(),
        fills='none', events='none', active_orders='none', context_mode='numeric')
    context = StrategyContextView(session, 0, requirements, 1)
    captured = {}
    for name in FIELDS:
        value = getattr(context, name + '_values')
        owner, chain = value, []
        while isinstance(owner, np.ndarray):
            chain.append(pack(owner))
            if owner.base is None:
                break
            owner = owner.base
        captured[name] = dict(value=pack(value), owner_chain=chain,
            terminal_type=type(owner).__name__, terminal_bytes=len(owner) if isinstance(owner, bytes) else None)
    root = Path(os.environ.get('Q121_EVIDENCE_DIR', tmp_path))
    root.mkdir(parents=True, exist_ok=True)
    with (root / 'bar-visible-row.json').open('x') as stream:
        json.dump(dict(input={k:pack(v) for k,v in arrays.items()}, observed=captured,
            financial_invocations=0, actual_native_constructors=0), stream, sort_keys=True, allow_nan=False)
    for row in captured.values():
        assert row['value']['shape'] == [1] and row['value']['readonly']
        assert row['terminal_type'] == 'bytes' and row['terminal_bytes'] == 8
        assert all(item['shape'] == [1] for item in row['owner_chain'])


def context_for(values, market=FIELDS):
    session = SimpleNamespace(generation=1, symbols=('X',), opens_arr=values,
        volumes_arr=values, market_arrays=SimpleNamespace(highs=values, lows=values, closes=values))
    requirements = StrategyContextRequirements(market=market, account=(), positions=(),
        fills='none', events='none', active_orders='none', context_mode='numeric')
    return session, StrategyContextView(session, 0, requirements, 1)


@pytest.mark.parametrize('dtype', (np.float64, np.float32, np.int64, np.bool_))
def test_market_snapshot_preserves_shape_dtype_without_full_owner(dtype):
    source = np.asarray([[[0,1],[1,0]], [[1,1],[0,0]]], dtype=dtype)
    _, context = context_for(source)
    for name in FIELDS:
        value = getattr(context, name + '_values')
        assert value.shape == (2,2) and value.dtype == source.dtype
        np.testing.assert_array_equal(value, source[0])
        assert not value.flags.writeable
        with pytest.raises(ValueError):
            value.setflags(write=True)
        owner = value
        while isinstance(owner, np.ndarray) and owner.base is not None:
            assert owner.nbytes == source[0].nbytes
            owner = owner.base
        assert isinstance(owner, bytes) and len(owner) == source[0].nbytes


def test_market_snapshot_cache_is_context_local_and_keeps_lease_guard():
    source = np.array([[10.], [20.]])
    session, context = context_for(source)
    original = context.close_values
    assert context.close_values is original
    source[0] = 99.
    assert context.close(0) == 10.
    session.generation = 2
    with pytest.raises(StaleStrategyContextError):
        context.close_values
    fresh = StrategyContextView(session, 0, context._requirements, 2)
    assert fresh.close(0) == 99. and fresh.close_values is not original
    fresh.invalidate()
    with pytest.raises(StaleStrategyContextError):
        fresh.close_values


def test_market_requirements_and_object_dtype_remain_fail_closed():
    _, context = context_for(np.array([[10.], [20.]]), market=('close',))
    with pytest.raises(AttributeError, match='did not declare'):
        context.high_values
    assert context._market_snapshots == {}
    _, invalid = context_for(np.array([['x'], ['y']], dtype=object))
    with pytest.raises(TypeError, match='numeric dtype'):
        invalid.close_values
    assert invalid._market_snapshots == {}
