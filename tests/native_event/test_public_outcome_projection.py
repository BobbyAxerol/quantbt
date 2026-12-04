"""Common public outcomes must preserve supplied execution authority."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from quantbt.backends._native_event_rust import RustFullAuditResult


def audit_projection(*, offset=0, external=False, metadata=True, audit=True):
    index = pd.date_range('2026-01-01', periods=3, freq='h', tz='UTC')
    empty = np.empty(0, dtype=np.int64)
    payload = dict(
        equity=np.array([1000., 999.96, 1000.9196]), positions=np.array([[0.], [1.], [0.]]),
        fees=np.array([0., .04, .0404]), turnover=np.array([0., 100., 101.]),
        funding=np.zeros(3), initial_margin=np.array([0., 100., 0.]),
        maintenance_margin=np.array([0., .5, 0.]),
        fill_bar=np.array([offset + 1, offset + 2]), fill_order_id=np.array([10, 20] if external else [0, 1]),
        fill_symbol=np.zeros(2, dtype=np.int64), fill_side=np.array([1, -1]),
        fill_qty=np.ones(2), fill_price=np.array([100., 101.]), fill_fee=np.array([.04, .0404]),
        fill_reason=np.ones(2, dtype=np.int64), fill_ambiguity=np.zeros(2, dtype=np.int64),
        fill_order_type=np.zeros(2, dtype=np.int64),
        **{name: empty.copy() for name in ('event_bar', 'event_kind', 'event_status', 'event_order_id',
            'event_target_id', 'event_symbol', 'event_reject_code')},
        total_fee=.0804, total_turnover=201., total_funding=0., fill_count=2, event_count=0,
        rejected_count=0, canceled_count=0, max_initial_margin=100., max_maintenance_margin=.5,
        liquidated=False, liquidation_bar=-1, liquidation_reason=0,
    )
    command_metadata = ({
        'entry': dict(campaign_id='campaign-a', cycle_id=7, level_id='entry', tag='caller',
                      backend='caller-spoof', bar=-99, liquidity_provenance='caller-spoof',
                      liquidity_contract='caller-spoof', custom='preserve-me'),
        'exit': dict(campaign_id='campaign-a', cycle_id=7, level_id='tp-1'),
    } if metadata else {})
    value = RustFullAuditResult.from_audit_payload(payload, n_bars=3, n_symbols=1,
        id_values=() if external else ('entry', 'exit'),
        external_id_values={10: 'entry', 20: 'exit'} if external else {},
        command_metadata=command_metadata)
    result = value.to_backtest_result(datetime_index=index, closes=np.array([[100.], [100.], [101.]]),
        symbols=['BTC'], initial_capital=1000., leverage=1., include_audit_reports=audit, bar_offset=offset)
    return value, result


def public_reference_case(case, side):
    from quantbt import IntrabarIntentTape, QuantBTEndpoint

    index = pd.date_range('2026-01-01', periods=3, freq='h', tz='UTC')
    frame = pd.DataFrame(dict(open=100., high=100., low=100., close=100.), index=index)
    if case == 'intrabar':
        frame.loc[index[1], 'low' if side > 0 else 'high'] = 40. if side > 0 else 160.
    elif case == 'gap':
        frame.loc[index[2], ['open', 'high', 'low', 'close']] = 40. if side > 0 else 160.
    elif case != 'calm':
        raise ValueError('closed liquidation projection case roster')
    endpoint = QuantBTEndpoint.intrabar_bracket_reference(initial_capital=1000., leverage=2.,
        fee_rate=0., slippage_bps=0., use_funding=False, close_on_last_bar=False)
    intent = IntrabarIntentTape.from_arrays(entry_side=[side, 0, 0], entry_size=[19., 0., 0.])
    result = endpoint.backtest(data=frame, symbols=['BTC'], intent=intent)
    return endpoint.engine, result


@pytest.mark.parametrize('offset', [0, 11])
@pytest.mark.parametrize('external', [False, True])
def test_rust_fill_projection_preserves_supplied_lineage(offset, external):
    source, result = audit_projection(offset=offset, external=external)
    for index, fill in enumerate(result.fills):
        original = source.command_metadata[fill.order_id]
        for name in ('campaign_id', 'cycle_id', 'level_id'):
            assert fill.metadata[name] == original[name]
            assert fill.metadata[name] == result.metadata['fills_report'].iloc[index][name]
        assert fill.timestamp == result.equity.index[index + 1]
    assert result.fills[0].metadata['custom'] == 'preserve-me'
    assert result.fills[0].metadata['tag'] == 'caller'
    assert result.fills[0].metadata['backend'] == 'rust_full_contract'
    assert result.fills[0].metadata['bar'] == offset + 1
    assert result.fills[0].metadata['liquidity_provenance'] != 'caller-spoof'
    assert result.fills[0].metadata['liquidity_contract'] == 'legacy_order_type_label_v1'
    np.testing.assert_array_equal(result.equity.to_numpy(), source.equity)
    np.testing.assert_array_equal(result.positions.to_numpy(), source.positions)
    np.testing.assert_array_equal(result.fees.to_numpy(), source.fees)
    assert [(fill.qty, fill.price, fill.fee) for fill in result.fills] == [(1., 100., .04), (1., 101., .0404)]


def test_projected_fill_metadata_has_independent_outer_mapping():
    source, result = audit_projection()
    result.fills[0].metadata['campaign_id'] = 'changed-locally'
    assert source.command_metadata['entry']['campaign_id'] == 'campaign-a'
    assert result.fills[1].metadata['campaign_id'] == 'campaign-a'
    assert result.metadata['fills_report'].iloc[0]['campaign_id'] == 'campaign-a'


def test_missing_lineage_does_not_invent_a_campaign():
    _, result = audit_projection(metadata=False)
    assert all('campaign_id' not in fill.metadata for fill in result.fills)
    assert result.metadata['fills_report']['campaign_id'].isna().all()


def test_no_audit_projection_does_not_materialize_fills_or_invent_a_ledger():
    source, result = audit_projection(audit=False)
    assert not result.fills
    assert result.metadata['fills_report'].empty
    np.testing.assert_array_equal(result.equity.to_numpy(), source.equity)
    assert source.fill_count == 2


@pytest.mark.parametrize('case', ['intrabar', 'gap', 'calm'])
@pytest.mark.parametrize('side', [1, -1], ids=['long', 'short'])
def test_reference_endpoint_preserves_actual_liquidation_disposition(case, side):
    source, result = public_reference_case(case, side)
    expected_bar = {'intrabar': 1, 'gap': 2, 'calm': -1}[case]
    assert source.liquidation_bar == expected_bar
    assert source.liquidated is (case != 'calm')
    assert result.liquidated is source.liquidated
    assert result.liquidation_bar == source.liquidation_bar
    assert result.metadata['liquidated'] is source.liquidated
    assert result.metadata['liquidation_bar'] == source.liquidation_bar
    np.testing.assert_array_equal(result.equity.to_numpy(), source.equity.to_numpy())
    assert result.fills == source.fills
    assert result.equity.iloc[-1] == (1000. if case == 'calm' else 0.)
