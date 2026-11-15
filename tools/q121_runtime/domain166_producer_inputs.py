"""Exact two public fixture inputs, never a study or a financial replay loop."""
from dataclasses import dataclass
import hashlib
import inspect
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CASES = ("intrabar","options")
SOURCES = ("tests/q12115/test_actual_route_rendering.py","tests/test_phase69_rust_intrabar_authority.py",
           "tools/q121_runtime/public15_cases.py","benchmarks/run_options_engine.py")


@dataclass(frozen=True)
class ProducerCase:
    call: object
    inputs: dict


def source_hashes():
    return {name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in SOURCES}


def intrabar_inputs():
    index = pd.date_range("2025-01-01",periods=3,freq="1h",tz="UTC")
    frame = pd.DataFrame(dict(open=[100.]*3,high=[100.,110.,100.],low=[100.,94.,100.],
                              close=[100.]*3,volume=[1.]*3),index=index)
    spec = dict(name="intrabar",api="QuantBTEndpoint.intrabar_bracket_rust.backtest",initial_capital=10000.,
        leverage=3.,fee_rate=.0004,use_funding=False,report_level="audit",close_on_last_bar=True,
        times_ns=list(map(int,index.asi8)),symbols=["BTC"],entry_side=[1,0,0],entry_size=[1.,0.,0.],
        stop_value=[.05,None,None],take_profit_value=[.08,None,None],
        missing_level_semantics="None_in_manifest_is_original_nan_not_zero",
        case_contract=dict(sizing_mode="units",level_mode="percent_distance",same_bar_policy="conservative",
                           ambiguous_touch_outcome="stop_first"))
    return frame,spec


def option_inputs(case):
    if not inspect.isfunction(case.call): raise ValueError("exact source-owned option closure required")
    closed = inspect.getclosurevars(case.call).nonlocals
    if set(closed) != {"chain","endpoint","packages","registry"}:
        raise ValueError("option factory closure schema changed")
    frame,registry,packages = closed["chain"],closed["registry"],closed["packages"]
    if (type(frame) is not pd.DataFrame or len(frame) != 128 or len(registry.instruments) != 4
            or len(packages) != 16 or frame["timestamp_ns"].nunique() != 32):
        raise ValueError("registered32x4quote/16package option fixture required")
    for instrument in registry.instruments:
        if (instrument.multiplier != 1. or instrument.contract_size != 1.
                or instrument.premium_currency != "USD" or instrument.settlement_currency != "USD"):
            raise ValueError("registered unit-multiplier linear USD option fixture required")
    from .night168_consumer import full_value
    quotes = [dict(timestamp_ns=int(row.timestamp_ns),instrument_id=str(row.instrument_id),
                   bid_price=float(row.bid_price),ask_price=float(row.ask_price),mark_price=float(row.mark_price))
              for row in frame.itertuples(index=False)]
    return dict(name="options",api="QuantBTEndpoint.options.backtest",initial_capital=100000.,
        times_ns=sorted(map(int,frame["timestamp_ns"].unique())),symbols=list(registry.symbols),
        multipliers={str(s.symbol):float(s.multiplier*s.contract_size) for s in registry.instruments},
        package_ids=[str(p.package_id) for p in packages],quotes=quotes,
        market_snapshot=full_value(frame),package_snapshot=full_value(packages),
        case_contract=full_value(case.contract),factory_provenance=case.provenance)


def prepare_case(name):
    if name not in CASES: raise ValueError("only the two registered public producers are admitted")
    from quantbt import QuantBTEndpoint
    if name == "intrabar":
        from quantbt import ExecutionContract,IntrabarIntentTape
        frame,inputs = intrabar_inputs()
        intent = IntrabarIntentTape.from_arrays(entry_side=inputs["entry_side"],entry_size=inputs["entry_size"],
            stop_value=[.05,np.nan,np.nan],take_profit_value=[.08,np.nan,np.nan])
        endpoint = QuantBTEndpoint.intrabar_bracket_rust(initial_capital=10000.,leverage=3.,fee_rate=.0004,
            use_funding=False,report_level="audit",execution_contract=ExecutionContract.intrabar_bracket(close_on_last_bar=True))
        call = lambda:endpoint.backtest(data=frame,intent=intent,symbols=["BTC"])
    else:
        from . import public15_cases as cases
        previous = cases.ROSTER["options"]
        try:
            cases.ROSTER["options"] = (32,"registered tiny public options result")
            case = cases.make_case("options")
        finally:
            cases.ROSTER["options"] = previous
        inputs,call = option_inputs(case),case.call
    inputs.update(source_hashes=source_hashes(),fidelity="SYNTHETIC_SOFTWARE_CONTROL_NOT_ECONOMIC_OR_OBSERVED_VENUE_EVIDENCE")
    return ProducerCase(call=call,inputs=inputs)
