"""Margin partition/preparation and cold observer controls; actual owners denied."""
from dataclasses import replace
from types import SimpleNamespace as NS

import numpy as np
import pandas as pd
import pytest

from quantbt import QuantBTEndpoint, StrategyCapitalV1, StrategyMarginPlanV1
from quantbt.api.strategy_margin import prepare_inputs, run_comparison, validate_request
from quantbt.core.orders import OrderCommand, OrderAction
from quantbt.core.schema import AccountConfig, OrderSide, OrderType


def inputs(mode='both'):
    from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
    idx = pd.date_range('2026-01-01 06:00', periods=4, freq='h', tz='UTC')
    frame = pd.DataFrame(dict(open=100., high=100., low=100., close=100., volume=10.), index=idx)
    plan = StrategyMarginPlanV1(mode=mode, allocations=(
        StrategyCapitalV1(strategy_id='alpha', initial_capital=250.),
        StrategyCapitalV1(strategy_id='beta', initial_capital=750.)))
    endpoint = QuantBTEndpoint(mode='orders', backend='native_event', native_backend='python',
        account=AccountConfig(1000., leverage=10.), report_level='audit', fee_rate=.001,
        funding_rate=.01, execution_contract=ChronologicalOHLCV1(tuple((idx-pd.Timedelta(hours=1)).asi8), 'OHLC'))
    commands = (OrderCommand(timestamp=idx[1], symbol='A', side=OrderSide.BUY,
        order_type=OrderType.MARKET, qty=1., order_id='alpha-entry', strategy_id='alpha'),)
    return endpoint, plan, frame, commands


@pytest.mark.parametrize('kind', ['capital', 'backend', 'retention', 'unknown-strategy', 'relationship', 'metadata', 'nonfinite', 'duplicate'])
def test_whole_request_refuses_invalid_partitions_before_account(kind):
    endpoint, plan, frame, commands = inputs()
    cfg = endpoint.config
    if kind == 'capital': cfg = replace(cfg, account=AccountConfig(999.))
    if kind == 'backend': cfg = replace(cfg, native_backend='auto')
    if kind == 'retention': cfg = replace(cfg, report_level='standard')
    if kind == 'unknown-strategy': commands = (replace(commands[0], strategy_id='foreign'),)
    if kind == 'relationship': commands = (replace(commands[0], parent_order_id='missing'),)
    if kind == 'metadata': commands = (replace(commands[0], metadata={'bad': float('nan')}),)
    if kind == 'nonfinite':
        object.__setattr__(commands[0], 'qty', float('inf'))
    if kind == 'duplicate': commands = commands*2
    with pytest.raises((ValueError, NotImplementedError)):
        validate_request(cfg, plan, commands)


def test_prepare_shared_market_preserves_actual_configured_funding_and_closes_handle():
    endpoint, plan, frame, _ = inputs()
    original = frame.copy(deep=True)
    market = prepare_inputs(endpoint, frame, ['A'], plan.physical_account_runs)
    # Legacy scalar rates are observations; only the separate settlement mask
    # authorizes payment. Do not manufacture zero raw rates between events.
    assert market.funding_rates[:,0].tolist() == [.01, .01, .01, .01]
    assert market.execution_view().funding_event_mask.tolist() == [False, False, True, False]
    assert not market.closes.flags.writeable
    pd.testing.assert_frame_equal(original, frame)
    market.close()
    with pytest.raises(RuntimeError): market.execution_view()


@pytest.mark.parametrize("source,expected", (("omitted", 0.), ("configured", 1.), ("market", 1.)))
def test_real_comparison_uses_one_exact_funding_source(source, expected):
    endpoint, plan, frame, commands = inputs("cross")
    if source != "configured":
        endpoint = QuantBTEndpoint(replace(endpoint.config, funding_rate=None))
    if source == "market":
        frame = frame.assign(funding_rate=.01, funding_event_mask=frame.index.hour == 8)
    comparison = endpoint.simulate(data=frame, symbols=["A"], order_commands=commands, strategy_margin_plan=plan)
    account, = comparison.accounts
    assert account.account_id == "cross"
    result = account.result
    assert [(fill.order_id, fill.price, fill.qty) for fill in result.fills] == [("alpha-entry", 100., 1.)]
    assert result.funding.sum() == pytest.approx(expected)
    assert result.fees.sum() == pytest.approx(.1)
    assert result.equity.iloc[-1] == pytest.approx(999.9 - expected)


def test_comparison_rejects_conflicting_funding_before_dispatch(monkeypatch):
    endpoint, plan, frame, commands = inputs("cross")
    frame = frame.assign(funding_rate=.02, funding_event_mask=frame.index.hour == 8)
    monkeypatch.setattr(QuantBTEndpoint, "backtest", lambda *args, **kwargs: pytest.fail("created child owner"))
    with pytest.raises(ValueError, match="conflicts with prepared funding"):
        run_comparison(endpoint, plan=plan, data=frame, commands=commands, symbols=["A"])


@pytest.mark.parametrize('mode,expected', [('both', ['isolated:alpha','isolated:beta','cross']),
    ('isolated',['isolated:alpha','isolated:beta']), ('cross',['cross'])])
def test_coordinator_shares_only_immutable_inputs_and_runs_idle_real_dispatch(monkeypatch, mode, expected):
    endpoint, plan, frame, commands = inputs(mode)
    observed = []
    def fake(child, **kwargs):
        observed.append((child, kwargs))
        return NS(metadata={})
    monkeypatch.setattr(QuantBTEndpoint, 'backtest', fake)
    result = run_comparison(endpoint, plan=plan, data=frame, commands=commands, symbols=['A'])
    assert [a.account_id for a in result.accounts] == expected
    assert result.metadata['actual_physical_account_runs'] == len(expected)
    assert result.metadata['financial_oracle_replays'] == 0
    assert len({id(row[0].config.account) for row in observed}) == len(expected)
    assert len({id(row[1]['prepared_market']) for row in observed}) == 1
    assert len({id(row[1]['prepared_instruments']) for row in observed}) == 1
    if mode != 'cross': assert observed[1][1]['order_commands'] == ()
    market = observed[0][1]['prepared_market']
    assert market._closed
    for child, kwargs in observed:
        assert child.config.account.liquidation_execution == plan.liquidation
        assert all(c is not commands[0] for c in kwargs['order_commands'])


def test_error_preserves_completed_actual_returns_and_stopped_owner_without_reexecution(monkeypatch):
    endpoint, plan, frame, commands = inputs()
    actual = NS(metadata={}); prefix = object(); calls = []
    def fake(child, **kwargs):
        calls.append(child)
        if len(calls) == 2:
            error = RuntimeError('authored stopped account')
            error.quantbt_partial_owner = prefix
            raise error
        return actual
    monkeypatch.setattr(QuantBTEndpoint, 'backtest', fake)
    with pytest.raises(RuntimeError) as caught:
        run_comparison(endpoint, plan=plan, data=frame, commands=commands, symbols=['A'])
    partial = caught.value.quantbt_strategy_margin_partial_v1
    assert len(calls) == 2 and partial['actual_stopped_owner'] is prefix
    assert partial['completed_accounts'][0].result is actual
    assert partial['failed_account_id'] == 'isolated:beta'


def test_cold_comparison_sums_only_isolated_accounts_and_reuses_typed_outcomes():
    from quantbt.core.strategy_margin_result import StrategyMarginAccountV1, StrategyMarginResultV1
    from .test_bar_outcome_authority import fixture
    actual, _ = fixture('partial')
    result = StrategyMarginResultV1(accounts=tuple(StrategyMarginAccountV1(
        account_id=identity, mode=mode, strategy_ids=(identity,), initial_capital=1000., result=actual)
        for identity,mode in [('isolated:a','isolated'), ('isolated:b','isolated'), ('cross','cross')]), metadata={})
    panel = result.equity_comparison()
    np.testing.assert_allclose(panel['isolated_total'], actual.equity*2)
    np.testing.assert_allclose(panel['cross'], actual.equity)
    assert all(r['outcomes']['status']=='available' for r in result.summary()['physical_accounts'])


def test_public_route_refuses_mixed_inputs_before_dispatch():
    endpoint, plan, frame, commands = inputs()
    with pytest.raises(ValueError, match='accepts only'):
        endpoint.simulate(data=frame, order_commands=commands, strategy_margin_plan=plan, positions=object())


@pytest.mark.parametrize('field',['group_id','oco_group_id'])
def test_shared_group_alias_cannot_cancel_another_strategy_protection(field):
    endpoint,plan,_,commands=inputs()
    alpha=replace(commands[0],**{field:'shared'})
    beta=replace(commands[0],order_id='beta-entry',strategy_id='beta',**{field:'shared'})
    with pytest.raises(ValueError,match='globally unique across strategies'):
        validate_request(endpoint.config,plan,(alpha,beta))
