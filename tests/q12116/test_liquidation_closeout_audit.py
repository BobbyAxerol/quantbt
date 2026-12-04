"""Literal independent forced-fill ledgers; no financial execution."""
from dataclasses import replace

import pandas as pd
import pytest

from quantbt import LiquidationCloseoutV1
from quantbt.core.accounting_contracts import build_native_accounting_audit
from quantbt.core.orders import Fill
from quantbt.core.results import BacktestResultV2
from quantbt.core.schema import OrderSide


def fixture(capital=35.):
    idx=pd.date_range('2026-01-01',periods=4,freq='h',tz='UTC')
    raw=capital-41.96;credit=max(0.,-raw);residual=raw+credit
    policy=LiquidationCloseoutV1(additional_fee_rate=.01).to_metadata()
    equity=pd.Series([capital,capital-.2,residual,residual],index=idx)
    fills=(Fill(timestamp=idx[1],symbol='A',side=OrderSide.BUY,qty=2.,price=100.,fee=.2),
        Fill(timestamp=idx[2],symbol='A',side=OrderSide.SELL,qty=2.,price=80.,fee=1.76,
            metadata=dict(system_execution='liquidation_closeout_v1',ordinary_execution_fee=.16,additional_liquidation_fee=1.6)))
    return BacktestResultV2(equity=equity,returns=equity.pct_change().fillna(0),symbols=['A'],
        initial_capital=capital,liquidated=True,liquidation_bar=2,fills=fills,
        positions=pd.DataFrame({'Position_A':[0.,2.,0.,0.]},index=idx),
        closes=pd.DataFrame({'Close_A':[100.,100.,80.,300.]},index=idx),
        fees=pd.Series([0.,.2,1.76,0.],index=idx),funding=pd.Series(0.,index=idx),
        metadata=dict(liquidation_execution_v1=policy,chronological_liquidation_v1=dict(
            execution_policy=policy,prices=(80.,),positions=(2.,),close_timestamp_ns=idx[2].value,
            actual_closeout_fills=1,pre_liquidation_equity=capital-40.2,equity_after_fills=raw,
            insolvency_writeoff=credit,residual_equity=residual,reason=1)))


@pytest.mark.parametrize('capital,residual,credit',[(35.,0.,6.96),(80.,38.04,0.)])
def test_actual_forced_fill_equity_is_independent_of_terminal_allocation(capital,residual,credit):
    result=fixture(capital);audit=build_native_accounting_audit(result)
    assert audit.invariants['passed']
    assert audit.ledger['realized_pnl'].tolist()==[0.,0.,-40.,-40.]
    assert audit.ledger['liquidation_cost'].sum()==0.
    assert audit.ledger['insolvency_writeoff'].sum()==pytest.approx(credit)
    assert audit.ledger['equity_expected'].iloc[-1]==pytest.approx(residual)
    assert audit.liquidation_report.iloc[0]['actual_execution_fees']==1.76


@pytest.mark.parametrize('key,value',[('positions',(1.,)),('insolvency_writeoff',100.),
    ('residual_equity',10.),('pre_liquidation_equity',0.),('equity_after_fills',0.),
    ('close_timestamp_ns',1),('actual_closeout_fills',2)])
def test_closeout_witness_cannot_override_fill_accounting(key,value):
    result=fixture();result.metadata['chronological_liquidation_v1'][key]=value
    with pytest.raises(ValueError,match='executed liquidation'):
        build_native_accounting_audit(result)


def test_execution_fee_components_and_final_actual_equity_are_checked():
    result=fixture();result.fills=(*result.fills[:1],replace(result.fills[1],fee=2.))
    with pytest.raises(ValueError,match='fee components'):
        build_native_accounting_audit(result)
    result=fixture();result.equity.iloc[-1]=10.
    assert not build_native_accounting_audit(result).invariants['passed']


def test_trace_describes_settlement_after_actual_fills_and_not_old_allocation():
    from quantbt.core.execution_trace import build_canonical_execution_trace
    result=fixture();result.metadata.update(build_native_accounting_audit(result).to_metadata())
    trace=build_canonical_execution_trace(result).trace
    assert 'LIQUIDATION_ALLOCATION' not in trace['event_kind'].tolist()
    row=trace[trace['event_kind']=='LIQUIDATION_SETTLEMENT'].iloc[0]
    assert row['equity_before']==pytest.approx(-6.96) and row['equity_after']==0.


@pytest.mark.parametrize('capital,expected_net',[(35.,-41.96),(80.,-41.96)])
def test_closed_episode_uses_forced_fills_and_never_counts_writeoff_as_trade_profit(capital,expected_net):
    from quantbt.core.bar_outcome_journal import BarOutcomeJournalV1
    from quantbt.core.bar_outcome_source import bind_bar_outcome_source
    from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics
    result=fixture(capital);journal=BarOutcomeJournalV1(['A'],[1.])
    journal.fill(bar=1,symbol=0,before=0.,quantity=2.,price=100.,fee=.2)
    journal.fill(bar=2,symbol=0,before=2.,quantity=-2.,price=80.,fee=1.76,reason='liquidation')
    if capital==35.:journal.adjustment(bar=2,amount=6.96)
    result.metadata.update(backend='native_event',report_level='audit',native_account_currency='USD',
        native_event_backend_resolved='python',execution_contract_id='event_lifecycle_v4_chronological')
    bind_bar_outcome_source(result,journal=journal,family='event',backend='python',currency='USD',
        policy=dict(liquidation_execution_v1=result.metadata['liquidation_execution_v1']))
    group=completed_outcome_metrics(result)
    assert group['status']=='available',group
    metrics={v['metric_id'].split('.')[-1]:v['value'] for v in group['metrics']}
    assert metrics['net_pnl']==pytest.approx(expected_net) and metrics['closed_count']==1
    assert metrics['win_count']==0
