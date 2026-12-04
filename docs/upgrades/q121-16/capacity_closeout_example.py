"""Prepare a small explicit V4 request. Importing this file executes no account."""

def prepare_request(native_backend='python'):
    import pandas as pd
    from quantbt import QuantBTEndpoint,LiquidationCloseoutV2
    from quantbt.core.schema import AccountConfig,OrderSide,OrderType
    from quantbt.core.orders import OrderCommand
    from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
    from quantbt.core.candle_capacity import CandleFillCapacityV1

    index=pd.date_range('2026-02-01 06:00',periods=4,freq='h',tz='UTC').as_unit('ns')
    data=pd.DataFrame([[100.]*4,[100.,100.,80.,80.],[85.,85.,70.,75.],[75.,80.,70.,75.]],
        index=index,columns=['open','high','low','close']).assign(volume=1000.)
    chronology=ChronologicalOHLCV1(tuple((index-pd.Timedelta(hours=1)).asi8),'OHLC',
        fill_capacity=CandleFillCapacityV1(((0.,),(2.,),(1.,),(1.,))))
    endpoint=QuantBTEndpoint.orders(native_backend=native_backend,
        account=AccountConfig(30.,leverage=10.,maintenance_ratio=.1,
            liquidation_execution=LiquidationCloseoutV2(additional_fee_rate=.01)),
        execution_contract=chronology,fee_rate=0.,use_funding=True,funding_rate=.01,
        qty_step=1.,report_level='audit',audit_sink='memory')
    order=OrderCommand(timestamp=index[1],symbol='A',side=OrderSide.BUY,order_type=OrderType.MARKET,
        qty=2.,order_id='entry',strategy_id='alpha')
    return endpoint,dict(data={'A':data},symbols=['A'],order_commands=(order,))
