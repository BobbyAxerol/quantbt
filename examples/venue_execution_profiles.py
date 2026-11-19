"""Illustrative current-rules mappings; no download, signing or account run."""
import json

import pandas as pd

from quantbt import QuantBTEndpoint, AccountConfig, InstrumentSpec
from quantbt.adapters.binance_usdm_execution import BinanceUsdMExecutionAdapter
from quantbt.adapters.okx_swap_execution import OKXSwapExecutionAdapter
from quantbt.adapters.venue_execution import (
    VenueExecutionProfileV1, VenueExecutionContextV1, VenueOrderSpecV1,
)
from quantbt.contracts.numeric import DecimalQuantumV1
from quantbt.contracts.profiles import (
    InstrumentDefinitionV1, ProductUnitsV1, ProfileRefV1, RevisionWindowV1,
)
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1


def build_example(venue="binance_usdm"):
    if venue not in {"binance_usdm", "okx_swap"}:
        raise ValueError("choose an explicit venue profile")
    # The grids/multiplier are illustrative inputs, not downloaded venue facts.
    window=RevisionWindowV1(0,pd.Timestamp("2026-11-19T17:18:43Z").value,
        basis="current_rules_counterfactual")
    base=venue=="binance_usdm"
    quantum=DecimalQuantumV1("0.001" if base else "1")
    units=ProductUnitsV1("ETH","USDT","USDT","base" if base else "contracts","1" if base else "0.1")
    definition=InstrumentDefinitionV1("ETH","illustrative-1",window,units,
        DecimalQuantumV1("0.1"),quantum,
        tuple(ProfileRefV1(kind,"modeled-"+kind,"1") for kind in ("product","fee","carry","risk","settlement")))
    profile=VenueExecutionProfileV1(venue,"reviewed-20261119-example",window,
        ("https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/trade",)
        if base else ("https://www.okx.com/docs-v5/en/",))
    decision=pd.Timestamp("2024-01-01T01:00Z")
    context=VenueExecutionContextV1(profile,definition,"ETHUSDT" if base else "ETH-USDT-SWAP",
        "illustrative-account",decision.value,window.known_at_ns,minimum_lots=1,
        minimum_notional="5",allow_counterfactual=True)
    adapter=(BinanceUsdMExecutionAdapter if base else OKXSwapExecutionAdapter)(context)
    mapped=adapter.translate(VenueOrderSpecV1(1,"limit",1000 if base else 10,
        limit_ticks=20000,client_id="ExampleEntry1"))
    index=pd.date_range("2024-01-01",periods=4,freq="h",tz="UTC")
    clock=ChronologicalOHLCV1(tuple(int(value-pd.Timedelta("1h").value) for value in index.asi8),"OLHC")
    instrument=InstrumentSpec("ETH",contract_size=float(units.multiplier),tick_size=.1,
        lot_size=float(quantum.amount(1)),min_qty=float(quantum.amount(1)),min_notional=5.)
    endpoint=QuantBTEndpoint.event_driven(input_mode="orders",profile="audit",backend="python",
        symbols=["ETH"],account=AccountConfig(20000.,base_currency="USDT"),
        contract_size=float(units.multiplier),instruments={"ETH":instrument},
        fee_rate=.0004,slippage=0.,use_funding=False,execution_contract=clock)
    command=mapped.to_order_command(index[2],execution_config=endpoint.config,execution_index=index,allow_modeled_execution=True)
    return mapped,endpoint,command


if __name__=="__main__":
    for venue in ("binance_usdm","okx_swap"):
        mapped,_,command=build_example(venue)
        print(json.dumps(dict(mapping=mapped.to_metadata(),command=dict(symbol=command.symbol,
            qty=command.qty,price=command.price,metadata=command.metadata)),sort_keys=True))
