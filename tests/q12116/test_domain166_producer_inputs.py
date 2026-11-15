"""No-account input identity and public factory preparation guards."""
import inspect
from dataclasses import dataclass
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from tools.q121_runtime import domain166_producer_inputs as inputs


@dataclass(frozen=True)
class Package:
    package_id: str


def option_case():
    times = pd.date_range("2026-01-01",periods=32,freq="15min",tz="UTC").asi8
    symbols = [f"BTC-O{i:04d}.TEST" for i in range(4)]
    chain = pd.DataFrame([dict(timestamp_ns=int(t),instrument_id=s,bid_price=1.,ask_price=2.,mark_price=1.5)
                          for t in times for s in symbols])
    registry = SimpleNamespace(symbols=tuple(symbols),instruments=tuple(SimpleNamespace(symbol=s,multiplier=1.,
        contract_size=1.,premium_currency="USD",settlement_currency="USD") for s in symbols))
    packages = [Package(package_id=f"bench-{i:05d}") for i in range(16)]
    endpoint = SimpleNamespace(backtest=lambda **kw:(_ for _ in ()).throw(AssertionError("not authorized")))
    return SimpleNamespace(call=lambda:endpoint.backtest(chain=chain,instruments=registry,packages=packages),
                           contract={"snapshots":32,"seed":731},provenance=[{"source":"hand fixture"}])


def test_intrabar_literal_inputs_and_original_nan_manifest_semantics():
    frame,spec = inputs.intrabar_inputs()
    assert frame.index.equals(pd.date_range("2025-01-01",periods=3,freq="h",tz="UTC"))
    assert frame.high.tolist() == [100.,110.,100.] and frame.low.tolist() == [100.,94.,100.]
    assert frame.close.tolist() == frame.open.tolist() == [100.]*3
    assert spec["entry_size"] == [1.,0.,0.] and spec["entry_side"] == [1,0,0]
    assert spec["stop_value"] == [.05,None,None] and spec["take_profit_value"] == [.08,None,None]
    assert spec["case_contract"] == dict(sizing_mode="units",level_mode="percent_distance",
        same_bar_policy="conservative",ambiguous_touch_outcome="stop_first")
    from quantbt.core.execution_contract import ExecutionContract
    from quantbt.core.intrabar_reference import IntrabarIntentTape
    assert ExecutionContract.intrabar_bracket(close_on_last_bar=True).same_bar_policy.value == spec["case_contract"]["same_bar_policy"]
    tape = IntrabarIntentTape.from_arrays(entry_side=spec["entry_side"],entry_size=spec["entry_size"])
    assert tape.level_mode.value == spec["case_contract"]["level_mode"]


def test_option_closed_inputs_are_complete_without_invoking_the_closure():
    case = option_case()
    assert set(inspect.getclosurevars(case.call).nonlocals) == {"chain","registry","packages","endpoint"}
    spec = inputs.option_inputs(case)
    assert len(spec["quotes"]) == 128 and len(spec["times_ns"]) == 32 and len(spec["package_ids"]) == 16
    assert all(m == 1. for m in spec["multipliers"].values())
    assert spec["case_contract"] == case.contract and spec["factory_provenance"] == case.provenance
    assert spec["market_snapshot"]["type"] == "DataFrame"


@pytest.mark.parametrize("fault",("shape","multiplier","currency","closure","callable"))
def test_options_refuse_changed_factory_or_unit_contract(fault):
    case = option_case()
    closed = inspect.getclosurevars(case.call).nonlocals
    if fault == "shape": closed["chain"].drop(index=[0],inplace=True)
    elif fault == "multiplier": closed["registry"].instruments[0].multiplier = 10.
    elif fault == "currency": closed["registry"].instruments[0].premium_currency = "USDT"
    elif fault == "closure": case.call = lambda:None
    else: case.call = object()
    with pytest.raises(ValueError): inputs.option_inputs(case)


def test_unknown_producer_is_rejected_before_public_endpoint_import():
    with pytest.raises(ValueError,match="registered"): inputs.prepare_case("optimizer")


def test_primary_source_files_have_complete_nonempty_hashes():
    values = inputs.source_hashes()
    assert set(values) == set(inputs.SOURCES) and all(len(h) == 64 for h in values.values())
