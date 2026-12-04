"""Zero-account prepared identity/ownership guards; not financial witnesses."""
from copy import deepcopy
from dataclasses import replace
import pickle

import numpy as np
import pandas as pd
import pytest

from quantbt.core.execution_contract import ExecutionContract, IntrabarSameBarPolicy
from quantbt.core.intrabar_kernel import NativeIntrabarKernelResult
from quantbt.core.intrabar_reference import IntrabarIntentTape
from quantbt.endpoint import QuantBTEndpoint
from quantbt.preparation.intrabar_profile import IntrabarPreparedProfileV2


def frame():
    return pd.DataFrame({name:[100.,100.,100.] for name in ("open","high","low","close")},
        index=pd.date_range("2024-01-01",periods=3,freq="1h",tz="UTC"))


def endpoint(contract=None):
    return QuantBTEndpoint.intrabar_bracket(initial_capital=1000.,fee_rate=0.,use_funding=False,
        execution_contract=contract or ExecutionContract.intrabar_bracket_chronological(
            same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH,close_on_last_bar=False))


def test_financial_profile_separates_full_clock_and_protection_contract():
    ep=endpoint();base=ep.prepare_intrabar(data=frame(),symbols=["SYNTH"])
    for contract in (replace(base.contract,same_bar_policy=IntrabarSameBarPolicy.OHLC_PATH),
                     replace(base.contract,close_on_last_bar=True),ExecutionContract.intrabar_bracket()):
        other=endpoint(contract).prepare_intrabar(data=frame(),symbols=["SYNTH"])
        assert other.profile_metadata["prepared_signature"] != base.profile_metadata["prepared_signature"]
        assert other.profile_metadata["execution_contract"] == contract.to_metadata()
    assert base.profile_metadata["schema"] == "quantbt.intrabar.prepared_financial.v2"


@pytest.mark.parametrize("change",["capital","fee","slippage","sizing","contract","session","mode"])
def test_endpoint_financial_drift_rejects_before_kernel(monkeypatch,change):
    import quantbt.endpoint as module
    ep=endpoint();runner=ep.prepare_intrabar(data=frame(),symbols=["SYNTH"])
    cfg=ep.config
    if change=="capital":cfg=replace(cfg,account=replace(cfg.account,initial_capital=2000.))
    elif change=="fee":cfg=replace(cfg,fee_rate=.001)
    elif change=="slippage":cfg=replace(cfg,execution=replace(cfg.execution,slippage_bps=10.))
    elif change=="sizing":cfg=replace(cfg,metadata={**cfg.metadata,"intrabar_sizing_mode":"fixed_notional"})
    elif change=="contract":
        contract=replace(runner.contract,same_bar_policy=IntrabarSameBarPolicy.OHLC_PATH)
        cfg=replace(cfg,metadata={**cfg.metadata,"execution_contract":contract.to_metadata()})
    elif change=="session":
        from quantbt.core.intrabar_session import SessionExecutionPolicy
        cfg=replace(cfg,metadata={**cfg.metadata,"session_policy":SessionExecutionPolicy().to_metadata()})
    else:cfg=replace(cfg,mode="intrabar_bracket_rust")
    ep.config=cfg
    def forbidden(**kwargs):raise AssertionError("financial drift reached kernel")
    monkeypatch.setattr(module,"run_intrabar_kernel",forbidden)
    monkeypatch.setattr(module,"run_rust_intrabar_kernel",forbidden)
    with pytest.raises(ValueError,match="financial configuration changed"):
        runner.run(IntrabarIntentTape.from_arrays(entry_side=[0,0,0],entry_size=[0.,0.,0.]))


def fake_kernel(**kwargs):
    index=pd.to_datetime(kwargs["tape"].timestamps_ns,utc=True)
    zeros=pd.Series(np.zeros(len(index)),index=index)
    return NativeIntrabarKernelResult(equity=zeros+1000.,position=zeros.copy(),average_entry=zeros.copy(),
        active_stop=zeros.copy(),active_take_profit=zeros.copy(),fees=zeros.copy(),funding=zeros.copy(),
        event_flags=zeros.astype(np.uint32),initial_margin=zeros.copy(),maintenance_margin=zeros.copy(),
        metadata={"projection_fixture_only":True})


def test_result_and_inspection_metadata_do_not_alias_authoritative_binding(monkeypatch):
    import quantbt.endpoint as module
    ep=endpoint();runner=ep.prepare_intrabar(data=frame(),symbols=["SYNTH"])
    original=runner._bound_profile.to_metadata()
    runner.profile_metadata["account"]["initial_capital"]=9.
    monkeypatch.setattr(module,"run_intrabar_kernel",fake_kernel)
    intent=IntrabarIntentTape.from_arrays(entry_side=[0,0,0],entry_size=[0.,0.,0.])
    first=runner.run(intent)
    assert first.metadata["profile_metadata"]==original
    first.metadata["profile_metadata"]["account"]["initial_capital"]=1.
    second=runner.run(intent)
    assert second.metadata["profile_metadata"]==original


def test_output_profile_override_keeps_the_financial_identity(monkeypatch):
    import quantbt.endpoint as module
    ep=endpoint();runner=ep.prepare_intrabar(data=frame(),symbols=["SYNTH"])
    ep.config=replace(ep.config,report_level="audit")
    monkeypatch.setattr(module,"run_intrabar_kernel",fake_kernel)
    output=runner.run(IntrabarIntentTape.from_arrays(entry_side=[0,0,0],entry_size=[0.,0.,0.]))
    assert output.metadata["profile_metadata"]==runner._bound_profile.to_metadata()


def test_unbound_old_runner_requires_fresh_preparation_before_execute(monkeypatch):
    import quantbt.endpoint as module
    runner=endpoint().prepare_intrabar(data=frame(),symbols=["SYNTH"])
    runner=replace(runner,_bound_profile=None)
    monkeypatch.setattr(module,"run_intrabar_kernel",lambda **kw:pytest.fail("old runner executed"))
    with pytest.raises(ValueError,match="fresh V2"):
        runner.run(IntrabarIntentTape.from_arrays(entry_side=[0,0,0],entry_size=[0.,0.,0.]))


def test_financial_binding_copy_pickle_retains_immutable_bytes_and_identity():
    bound=endpoint().prepare_intrabar(data=frame(),symbols=["SYNTH"])._bound_profile
    for copy in (deepcopy(bound),pickle.loads(pickle.dumps(bound))):
        assert type(copy) is IntrabarPreparedProfileV2 and type(copy.encoded) is bytes
        assert copy.signature==bound.signature and copy.to_metadata()==bound.to_metadata()
        copy.to_metadata()["account"]["initial_capital"]=1.
        assert bound.to_metadata()["account"]["initial_capital"]==1000.


@pytest.mark.parametrize("change",["funding-value","funding-index","clock","source-timezone","missing-policy"])
def test_preparation_config_drift_rejects_without_financial_execution(monkeypatch,change):
    import quantbt.endpoint as module
    ep=endpoint()
    ep.config=replace(ep.config,use_funding=True,funding_rate=pd.Series([0.,0.,0.],index=frame().index))
    runner=ep.prepare_intrabar(data=frame(),symbols=["SYNTH"])
    if change=="funding-value":ep.config.funding_rate.iloc[1]=.01
    elif change=="funding-index":ep.config.funding_rate.index=ep.config.funding_rate.index+pd.Timedelta("1h")
    else:
        key,value={"clock":("bar_timestamp_semantics","open"),"source-timezone":("source_timezone","UTC"),
            "missing-policy":("missing_funding_policy","zero")}[change]
        ep.config.metadata[key]=value
    monkeypatch.setattr(module,"run_intrabar_kernel",lambda **kw:pytest.fail("drift reached account"))
    with pytest.raises(ValueError,match="financial configuration changed"):
        runner.run(IntrabarIntentTape.from_arrays(entry_side=[0,0,0],entry_size=[0.,0.,0.]))


@pytest.mark.parametrize("change",["contract","session-policy"])
def test_runner_replacement_cannot_keep_original_financial_binding(monkeypatch,change):
    import quantbt.endpoint as module
    from quantbt.core.intrabar_session import SessionExecutionPolicy
    runner=endpoint().prepare_intrabar(data=frame(),symbols=["SYNTH"])
    if change=="contract":runner=replace(runner,contract=replace(runner.contract,close_on_last_bar=True))
    else:runner=replace(runner,session_policy=SessionExecutionPolicy())
    monkeypatch.setattr(module,"run_intrabar_kernel",lambda **kw:pytest.fail("replacement reached account"))
    with pytest.raises(ValueError,match="financial configuration changed"):
        runner.run(IntrabarIntentTape.from_arrays(entry_side=[0,0,0],entry_size=[0.,0.,0.]))
