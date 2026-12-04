"""Synthetic definitions with explicit units and dated source attribution."""
from quantbt.adapters.venue_execution import VenueExecutionContextV1, VenueExecutionProfileV1
from quantbt.contracts.profiles import (InstrumentDefinitionV1, ProductUnitsV1,
    ProfileRefV1, RevisionWindowV1)
from quantbt.contracts.numeric import DecimalQuantumV1


def context(venue="binance_usdm", **overrides):
    window=RevisionWindowV1(effective_from_ns=0,known_at_ns=0)
    definition=InstrumentDefinitionV1(instrument_id="ETH",revision="synthetic-1",window=window,
        units=ProductUnitsV1(base_asset="ETH",quote_asset="USDT",settlement_asset="USDT",
            quantity_unit="base" if venue=="binance_usdm" else "contracts",
            multiplier="1" if venue=="binance_usdm" else "0.1"),
        price_tick=DecimalQuantumV1("0.1"),quantity_step=DecimalQuantumV1("0.001" if venue=="binance_usdm" else "1"),
        profiles=tuple(ProfileRefV1(kind,kind+"-synthetic","1") for kind in ("product","fee","carry","risk","settlement")))
    values=dict(profile=VenueExecutionProfileV1(venue,"synthetic-rules-1",window,
        ("https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/trade",)
        if venue=="binance_usdm" else ("https://www.okx.com/docs-v5/en/",)),
        definition=definition,venue_symbol="ETHUSDT" if venue=="binance_usdm" else "ETH-USDT-SWAP",
        account_id="research-account",decision_ns=1000*10**9,known_at_ns=999*10**9,minimum_lots=1,minimum_notional="0")
    values.update(overrides)
    return VenueExecutionContextV1(**values)


def execution_config(ctx):
    import pandas as pd
    from quantbt.endpoint import EndpointConfig
    from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
    from quantbt.core.schema import AccountConfig, InstrumentSpec
    definition=ctx.definition
    index=execution_index()
    instrument=InstrumentSpec(definition.instrument_id,contract_size=float(definition.units.multiplier),
        tick_size=float(definition.price_tick.amount(1)),lot_size=float(definition.quantity_step.amount(1)),
        min_qty=float(definition.quantity_step.amount(ctx.minimum_lots)),min_notional=float(ctx.minimum_notional))
    return EndpointConfig(mode="orders",backend="native_event",symbols=[definition.instrument_id],
        contract_size=float(definition.units.multiplier),instruments={definition.instrument_id:instrument},
        account=AccountConfig(1000.,base_currency=definition.units.settlement_asset),
        execution_contract=ChronologicalOHLCV1(tuple(int(value-pd.Timedelta("1h").value) for value in index.asi8),"OLHC"))


def execution_index():
    import pandas as pd
    return pd.date_range("2026-11-19",periods=3,freq="h",tz="UTC")
