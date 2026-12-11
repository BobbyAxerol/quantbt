"""Unsupported order/protection inputs must fail before financial dispatch."""
import pytest

FIELDS=('signal','signal_col','positions','orders','order_commands','strategy','intent','intent_cols','session_tape',
    'fill_replay','funding_replay','funding_event_timestamps','funding_event_rates','basket','hedge_ratios')
ROUTES={
    'portfolio':('_run_portfolio',{'positions'}),
    'single_signal':('_run_single',{'signal','signal_col'}),
    'pct_equity':('_run_single',{'signal','signal_col'}),
    'signal_notional':('_run_single',{'signal','signal_col'}),
    'dca_ladder':('_run_single',{'signal','signal_col'}),
    'nautilus_validation':('_run_single',{'signal','signal_col'}),
    'orders':('_run_orders',{'orders','order_commands'}),
    'native_event_strategy':('_run_native_event_strategy',{'strategy'}),
    'intrabar_bracket_reference':('_run_intrabar_bracket_reference',{'signal','signal_col','intent','intent_cols','session_tape','funding_event_timestamps','funding_event_rates'}),
    'intrabar_bracket':('_run_intrabar_bracket_fast',{'signal','signal_col','intent','intent_cols','session_tape','funding_event_timestamps','funding_event_rates'}),
    'intrabar_bracket_rust':('_run_intrabar_bracket_rust',{'signal','signal_col','intent','intent_cols','session_tape','funding_event_timestamps','funding_event_rates'}),
    'native_event_dca_grid':('_run_structured_orders',set()),
    'native_event_bracket_orders':('_run_structured_orders',set()),
    'nautilus_dca_grid':('_run_structured_orders',set()),
    'nautilus_bracket_orders':('_run_structured_orders',set()),
    'basket':('_run_basket',{'signal','signal_col','basket'}),
    'arbitrage':('_run_arbitrage',{'signal','signal_col','hedge_ratios'}),
    'walk_forward':('_run_walk_forward',{'signal','signal_col','positions','hedge_ratios'}),
    'fill_replay':('_run_fill_replay',{'fill_replay','funding_replay'}),
}


@pytest.mark.parametrize('mode,field',[(m,f) for m,(_,allowed) in ROUTES.items() for f in FIELDS if f not in allowed])
def test_unused_execution_input_rejected_before_route(monkeypatch,mode,field):
    from quantbt import QuantBTEndpoint
    from quantbt.endpoint import EndpointConfig
    endpoint=QuantBTEndpoint(EndpointConfig(mode=mode))
    calls=[]
    monkeypatch.setattr(QuantBTEndpoint,ROUTES[mode][0],lambda *a,**kw:calls.append(kw))
    with pytest.raises(ValueError,match='does not consume'):
        endpoint.simulate(**{field:object()})
    assert calls==[] and endpoint.engine is None and endpoint.result is None


@pytest.mark.parametrize('field,value',[('orders',[]),('order_commands',[]),('intent_cols',{})])
def test_even_empty_explicit_protection_argument_is_not_silently_ignored(monkeypatch,field,value):
    from quantbt import QuantBTEndpoint
    endpoint=QuantBTEndpoint.portfolio()
    monkeypatch.setattr(QuantBTEndpoint,'_run_portfolio',lambda *a,**kw:None)
    with pytest.raises(ValueError,match='does not consume'):
        endpoint.backtest(**{field:value})


@pytest.mark.parametrize('backend',['native_portfolio','legacy_portfolio','nautilus'])
def test_portfolio_does_not_accept_ignored_v4_configuration(backend):
    from quantbt import ChronologicalOHLCV1,QuantBTEndpoint
    with pytest.raises(ValueError,match='execution_contract'):
        QuantBTEndpoint.portfolio(backend=backend,execution_contract=ChronologicalOHLCV1((0,),'OHLC'))


@pytest.mark.parametrize('mode,field',[(m,f) for m,(_,allowed) in ROUTES.items() for f in sorted(allowed)])
def test_consumed_inputs_are_forwarded_exactly_without_account_creation(monkeypatch,mode,field):
    from quantbt import QuantBTEndpoint
    from quantbt.endpoint import EndpointConfig
    endpoint=QuantBTEndpoint(EndpointConfig(mode=mode));value={'stop_value':'sl'} if field=='intent_cols' else object();sentinel=object()
    calls=[]
    def route(*a,**kw):calls.append(kw);return sentinel
    monkeypatch.setattr(QuantBTEndpoint,ROUTES[mode][0],route)
    assert endpoint.backtest(**{field:value}) is sentinel
    assert len(calls)==1 and calls[0][field] is value


def test_portfolio_conditional_columns_warn_before_any_account(monkeypatch):
    import warnings
    import pandas as pd
    from quantbt import QuantBTEndpoint,UnorderedOHLCVWarning
    endpoint=QuantBTEndpoint.portfolio();calls=[]
    monkeypatch.setattr('quantbt.endpoint.PortfolioBacktestEngine',lambda **kw:calls.append(kw))
    with warnings.catch_warnings():
        warnings.simplefilter('error',UnorderedOHLCVWarning)
        with pytest.raises(UnorderedOHLCVWarning,match='conditional columns'):
            endpoint.backtest(data={'A':pd.DataFrame({'close':[100.],'tp':[103.],'limit_price':[99.]})},positions={'A':[1.]})
    assert calls==[] and endpoint.engine is None


def test_dca_unordered_warning_can_refuse_configuration():
    import warnings
    from quantbt import QuantBTEndpoint,UnorderedOHLCVWarning
    with warnings.catch_warnings():
        warnings.simplefilter('error',UnorderedOHLCVWarning)
        with pytest.raises(UnorderedOHLCVWarning,match='Legacy DCA'):
            QuantBTEndpoint.dca_ladder()


@pytest.mark.parametrize('engine',['native_portfolio_v1','numba_portfolio','close_target_v2'])
def test_portfolio_report_exposes_conditional_and_joint_extrema_limits(engine):
    from types import SimpleNamespace
    from quantbt.core.ohlcv_sequence_notice import assumptions_from_result
    row=assumptions_from_result(SimpleNamespace(metadata={'execution_contract':{'engine_id':engine}}))
    assert not row['supports_limit_entry'] and not row['observed_intrabar_order']
    assert not row['joint_sequence_certified'] and 'simultaneous adverse' in row['summary']


def test_dca_result_authority_comes_from_actual_sizing_not_a_v4_claim():
    from types import SimpleNamespace
    from quantbt.core.ohlcv_sequence_notice import assumptions_from_result
    row=assumptions_from_result(SimpleNamespace(metadata={'hedge_type':'dca_ladder'}))
    assert row['sequence_basis']=='CLOSE_ENTRY_UNORDERED_LADDER_RANGE'
    assert not row['joint_sequence_certified']


@pytest.mark.parametrize('contract',['v3','v4'])
def test_legacy_order_intent_backend_refuses_ignored_clock_before_market_work(contract):
    from quantbt import ChronologicalOHLCV1
    from quantbt.backends.native_event import NativeEventBackend,NativeEventConfig
    from quantbt.core.schema import AccountConfig
    backend=NativeEventBackend.__new__(NativeEventBackend)
    clock=ChronologicalOHLCV1((0,),'OHLC') if contract=='v4' else 'event_lifecycle_v3_next_open'
    if contract=='v3':
        with pytest.raises(ValueError,match='EVENT_V3_RETIRED'):
            NativeEventConfig(account=AccountConfig(initial_capital=1000.),execution_contract=clock)
        return
    backend.config=NativeEventConfig(account=AccountConfig(initial_capital=1000.),execution_contract=clock)
    with pytest.raises(NotImplementedError,match='legacy OrderIntent.*clock'):
        backend.run_orders(datetime_index=object(),orders=[],closes={})


def test_two_static_order_sources_cannot_silently_shadow_each_other(monkeypatch):
    from quantbt import QuantBTEndpoint
    endpoint=QuantBTEndpoint.orders()
    monkeypatch.setattr(QuantBTEndpoint,'_run_orders',lambda *a,**kw:None)
    with pytest.raises(ValueError,match='either orders or order_commands'):
        endpoint.backtest(orders=[object()],order_commands=[])


def test_static_dca_exit_cannot_claim_pending_safety_cancel_policy():
    import warnings
    from quantbt import ConditionalProtectionWarning,QuantBTEndpoint,ChronologicalOHLCV1
    from quantbt.core.structured_orders import DcaGridSpec
    spec=DcaGridSpec(symbol='A',entry_timestamp='2026-01-01T00:15:00Z',side='buy',base_qty=1.,
        safety_order_count=1,safety_qty=1.,take_profit_price=103.)
    with warnings.catch_warnings():
        warnings.simplefilter('error',ConditionalProtectionWarning)
        with pytest.raises(ConditionalProtectionWarning,match='reopen'):
            QuantBTEndpoint.native_event_dca_grid(spec,execution_contract=ChronologicalOHLCV1((0,),'OHLC'))


def test_static_dca_diagnostic_distinguishes_path_order_from_campaign_policy():
    from quantbt.core.ohlcv_sequence_notice import structured_dca_protection_assumptions
    from quantbt.core.structured_orders import DcaGridSpec
    spec=DcaGridSpec(symbol='A',entry_timestamp='2026-01-01T00:15:00Z',side='buy',base_qty=1.,
        safety_order_count=1,safety_qty=1.,take_profit_price=103.)
    row=structured_dca_protection_assumptions(spec)
    assert row['pending_safety_cancelled_on_exit'] is False
    assert row['exit_quantity_policy']=='max_planned_ladder_qty'
    assert row['can_reopen_after_exit'] is True
    from types import SimpleNamespace
    import pandas as pd
    from quantbt.metrics.performance import full_report
    from quantbt.endpoint import format_metrics_report
    idx=pd.date_range('2026-01-01',periods=4,freq='h',tz='UTC')
    result=SimpleNamespace(metadata={'conditional_protection_assumptions_v1':row},equity=pd.Series([1000.]*4,index=idx),
        returns=pd.Series([0.]*4,index=idx),positions=pd.DataFrame({'Position_A':[0.]*4},index=idx),
        symbols=['A'],initial_capital=1000.,liquidated=False)
    report=full_report(result)
    assert report['conditional_protection_assumptions_v1']==row
    assert 'can reopen' in format_metrics_report(report)


@pytest.mark.parametrize('source',['frame','maps-none','maps-partial'])
def test_portfolio_missing_ranges_warns_before_account(monkeypatch,source):
    import warnings
    from types import SimpleNamespace
    import pandas as pd
    from quantbt import QuantBTEndpoint,UnorderedOHLCVWarning
    idx=pd.date_range('2026-01-01',periods=3,freq='h',tz='UTC');calls=[]
    def engine(**kw):calls.append(kw);return SimpleNamespace(result=SimpleNamespace(metadata={}))
    monkeypatch.setattr('quantbt.endpoint.PortfolioBacktestEngine',engine)
    endpoint=QuantBTEndpoint.portfolio()
    prices=pd.Series([100.]*3,index=idx)
    kwargs=dict(data={'A':pd.DataFrame({'close':[100.]*3},index=idx)},positions={'A':pd.Series([0.,1.,0.],index=idx)})
    if source!='frame':
        kwargs=dict(closes={'A':prices,'B':prices},positions={'A':prices*0,'B':prices*0},
            highs=None if source=='maps-none' else {'A':prices},lows={'A':prices,'B':prices})
    with warnings.catch_warnings():
        warnings.simplefilter('error',UnorderedOHLCVWarning)
        with pytest.raises(UnorderedOHLCVWarning,match='highs/lows'):
            endpoint.backtest(**kwargs)
    assert calls==[]


def test_target_marker_warning_precedes_account(monkeypatch):
    import warnings
    from types import SimpleNamespace
    import pandas as pd
    from quantbt import QuantBTEndpoint
    idx=pd.date_range('2026-01-01',periods=3,freq='h',tz='UTC');calls=[]
    def engine(**kw):calls.append(kw);return SimpleNamespace(result=SimpleNamespace(metadata={}))
    monkeypatch.setattr('quantbt.endpoint.BacktestEngineV2',engine)
    data=pd.DataFrame(dict(open=[100.]*3,high=[104.]*3,low=[99.]*3,close=[100.]*3,tp=[103.]*3,signal=[0.,1.,0.]),index=idx)
    endpoint=QuantBTEndpoint.signal_notional()
    with warnings.catch_warnings():
        warnings.simplefilter('error',RuntimeWarning)
        with pytest.raises(RuntimeWarning,match='does not certify intrabar'):
            endpoint.backtest(data=data,signal_col='signal')
    assert calls==[]


@pytest.mark.parametrize('sizing,expected',[('unit',1000.),('target_units',1.)])
def test_unit_allocation_is_not_literal_target_units(sizing,expected):
    import numpy as np
    from quantbt.backends.native_portfolio import NativePortfolioBackend
    result=NativePortfolioBackend._scale_target_units(sizing_mode=sizing,raw_signals=np.array([[0.],[1.],[-1.]]),
        closes=np.array([[100.],[110.],[90.]]),alloc_arr=np.array([100000.]),contract_sizes=np.array([1.]),use_pyramiding=True)
    assert np.array_equal(result,np.array([[0.],[expected],[-expected]]))


@pytest.mark.parametrize('mode',['intrabar_bracket_reference','intrabar_bracket','intrabar_bracket_rust'])
@pytest.mark.parametrize('role',['limit_price','entry_limit','stop_loss','take_profit','trailing_stop'])
def test_intrabar_unknown_conditional_role_cannot_be_ignored(monkeypatch,mode,role):
    from quantbt import QuantBTEndpoint
    from quantbt.endpoint import EndpointConfig
    calls=[];endpoint=QuantBTEndpoint(EndpointConfig(mode=mode))
    monkeypatch.setattr(QuantBTEndpoint,ROUTES[mode][0],lambda *a,**kw:calls.append(kw))
    with pytest.raises(ValueError,match='unsupported intrabar intent roles'):
        endpoint.backtest(intent_cols={role:'column'})
    assert calls==[]


@pytest.mark.parametrize('mode',['intrabar_bracket_reference','intrabar_bracket','intrabar_bracket_rust'])
@pytest.mark.parametrize('field',['signal','signal_col','intent_cols'])
def test_explicit_intrabar_intent_does_not_shadow_another_execution_source(monkeypatch,mode,field):
    from quantbt import QuantBTEndpoint
    from quantbt.endpoint import EndpointConfig
    endpoint=QuantBTEndpoint(EndpointConfig(mode=mode));calls=[]
    monkeypatch.setattr(QuantBTEndpoint,ROUTES[mode][0],lambda *a,**kw:calls.append(kw))
    with pytest.raises(ValueError,match='explicit intent owns'):
        endpoint.backtest(intent=object(),**{field:{} if field=='intent_cols' else object()})
    assert calls==[]


def test_intrabar_column_mapper_also_rejects_unknown_limit_role():
    import pandas as pd
    from quantbt.endpoint import _intrabar_intent_from_endpoint_input
    from quantbt.core.intrabar_reference import IntrabarLevelMode
    idx=pd.date_range('2026-01-01',periods=2,freq='h',tz='UTC')
    with pytest.raises(ValueError,match='unsupported intrabar intent roles'):
        _intrabar_intent_from_endpoint_input(frame=pd.DataFrame({'entry':[1.,0.],'limit':[99.,99.]},index=idx),index=idx,
            signal=None,signal_col='entry',intent_cols={'limit_price':'limit'},level_mode=IntrabarLevelMode.ABSOLUTE_PRICE)


@pytest.mark.parametrize('mode',['market_neutral','directional','equal_weight','risk_parity','beta_neutral','marketneutral'])
def test_vectorized_portfolio_does_not_ignore_allocation_mode(mode):
    from quantbt import QuantBTEndpoint
    with pytest.raises(NotImplementedError,match='longshort only'):
        QuantBTEndpoint.portfolio(backend='native_vectorized',portfolio_mode=mode)


@pytest.mark.parametrize('mode',['market_neutral','directional','equal_weight','risk_parity','beta_neutral','marketneutral'])
def test_direct_vectorized_portfolio_facade_refuses_mode_before_engine(monkeypatch,mode):
    from types import SimpleNamespace
    from quantbt.engines import PortfolioBacktestEngine
    calls=[]
    monkeypatch.setattr('quantbt.engines.BacktestEngineV2',lambda **kw:(calls.append(kw) or SimpleNamespace(result=object())))
    engine=PortfolioBacktestEngine(positions={},closes={},datetime_index=None,mode=mode,backend='native_vectorized',auto_run=False)
    with pytest.raises(NotImplementedError,match='longshort only'):
        engine.run()
    assert calls==[]


def test_vectorized_portfolio_admission_is_visible_before_account(monkeypatch):
    import warnings
    from quantbt.engines import PortfolioBacktestEngine
    calls=[]
    monkeypatch.setattr('quantbt.engines.BacktestEngineV2',lambda **kw:calls.append(kw))
    engine=PortfolioBacktestEngine(positions={},closes={},datetime_index=None,backend='native_vectorized',auto_run=False)
    with warnings.catch_warnings():
        warnings.simplefilter('error',RuntimeWarning)
        with pytest.raises(RuntimeWarning,match='sequential symbol-order admission'):
            engine.run()
    assert calls==[]


def test_close_target_report_discloses_sequential_admission():
    from quantbt.core.ohlcv_sequence_notice import sequence_assumptions
    row=sequence_assumptions('close_target_v2')
    assert row['target_admission']=='sequential_symbol_order'
    assert 'sequential symbol-order admission' in row['summary']


@pytest.mark.parametrize('mode',['single_signal','pct_equity'])
@pytest.mark.parametrize('sizing',['dca_ladder','dca'])
def test_legacy_dca_sizing_alias_warns_before_configuration(mode,sizing):
    import warnings
    from quantbt import UnorderedOHLCVWarning
    from quantbt.endpoint import EndpointConfig
    with warnings.catch_warnings():
        warnings.simplefilter('error',UnorderedOHLCVWarning)
        with pytest.raises(UnorderedOHLCVWarning,match='Legacy DCA'):
            EndpointConfig(mode=mode,sizing=sizing)


@pytest.mark.parametrize("field", ["signal", "positions", "order_commands", "prepared_market", "datetime_index"])
def test_options_rejects_bar_inputs_before_choosing_quote_source(monkeypatch, field):
    from quantbt import QuantBTEndpoint

    endpoint = QuantBTEndpoint.options()
    monkeypatch.setattr(QuantBTEndpoint, "_run_options", lambda *args, **kwargs: pytest.fail("options dispatch reached"))
    with pytest.raises(ValueError, match=f"does not consume execution inputs.*{field}"):
        endpoint.backtest(chain=object(), **{field: object()})


def test_options_quote_source_alias_accepts_one_input(monkeypatch):
    from quantbt import QuantBTEndpoint

    endpoint = QuantBTEndpoint.options()
    data, chain = object(), object()
    monkeypatch.setattr(QuantBTEndpoint, "_run_options", lambda _, **kwargs: kwargs["chain"])
    assert endpoint.backtest(data=data) is data
    assert endpoint.backtest(chain=chain) is chain
    with pytest.raises(ValueError, match="requires one quote chain"):
        endpoint.backtest(data=data, chain=chain)


@pytest.mark.parametrize("field", ["prepared_market", "prepared_instruments", "packages", "prepared_cache",
                                   "conversion_rates", "calendar_contract"])
def test_signal_refuses_options_and_unused_preparation_inputs(monkeypatch, field):
    from quantbt import QuantBTEndpoint

    endpoint = QuantBTEndpoint.signal_notional()
    monkeypatch.setattr(QuantBTEndpoint, "_run_single", lambda *args, **kwargs: pytest.fail("signal dispatch reached"))
    with pytest.raises(ValueError, match=f"does not consume.*{field}"):
        endpoint.simulate(**{field: object()})


def test_signal_notional_requires_one_symbol():
    import pandas as pd

    from quantbt import QuantBTEndpoint

    idx = pd.date_range("2026-01-01", periods=3, freq="h")
    prices = pd.DataFrame({key: 100. for key in ("open", "high", "low", "close")}, index=idx)
    signal = pd.Series([0., 1., 0.], index=idx)
    endpoint = QuantBTEndpoint.signal_notional(use_funding=False)
    with pytest.raises(ValueError, match="requires exactly one symbol"):
        endpoint.simulate(data=prices, signal=signal, symbols=["A", "B"])
    assert endpoint.result is None
    assert endpoint.simulate(data=prices, signal=signal, symbols=["A"]).symbols == ["A"]
