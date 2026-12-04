"""No-account WFO plan permissions and strict existing intent normalization."""
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from quantbt import ExecutionContract, IntrabarSameBarPolicy, QuantBTEndpoint
from quantbt.contracts.contingent import LevelSpecV1, QuantitySpecV1
from quantbt.contracts.intrabar_multi_tp import IntrabarMultiTpPlanV1, MultiTpTargetV1
from quantbt.contracts.numeric import RoundingMode
from quantbt.core.wfo_intrabar_plan import MULTI_TP_WINDOW_SCHEMA
from quantbt.core.wfo_intrabar_policy import (MULTI_TP_POLICY_KEY, MULTI_TP_POLICY,
    multi_tp_intent, validate_multi_tp_endpoint)
from quantbt.wfo_execution import WfoExecutionWindow, execute_window, validate_execution_route, stitch_execution_windows


def config(marker=MULTI_TP_POLICY):
    metadata={} if marker is None else {MULTI_TP_POLICY_KEY:marker}
    return QuantBTEndpoint.intrabar_bracket_rust(initial_capital=1000.,leverage=2.,
        fee_rate=.0004,use_funding=False,symbols=["X"],qty_step=1.,tick_size=1.,
        level_mode="absolute_price",metadata=metadata,execution_contract=ExecutionContract.intrabar_bracket_chronological(
            same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH,close_on_last_bar=False)).config


def window(*,plan=True,**columns):
    index=pd.date_range("2024-01-01",periods=3,freq="1h",tz="UTC")
    intent=pd.DataFrame(dict(entry_signal=[4.,0.,0.],stop_value=[90.]*3,**columns),index=index)
    targets=IntrabarMultiTpPlanV1.for_bars((MultiTpTargetV1(LevelSpecV1("distance_ticks",5),
        QuantitySpecV1("share",1,4),RoundingMode.EXACT),),len(index)) if plan else None
    return WfoExecutionWindow("intrabar",index,intent=intent,multi_tp=targets,
        schema=MULTI_TP_WINDOW_SCHEMA if plan else "wfo-execution-window-v1")


def frame(output):
    data=pd.DataFrame({name:100. for name in ("open","high","low","close")},index=output.index)
    return data.join(output.intent)


@pytest.mark.parametrize("columns,side,size",[
    ({},1,4.),({"entry_side":[-1,0,0]},-1,4.),
    ({"entry_size":[3.,0.,0.]},1,3.),({"entry_side":[-1,0,0],"entry_size":[2.,0.,0.]},-1,2.),
])
def test_typed_plan_reuses_strict_signed_magnitude_and_explicit_sizes(columns,side,size):
    output=window(**columns);intent=multi_tp_intent(config(),frame(output),output)
    assert intent.multi_tp is output.multi_tp
    assert intent.entry_side[0]==side and intent.entry_size[0]==size
    np.testing.assert_array_equal(intent.stop_value,[90.]*3)


def test_strict_window_input_is_not_filled_or_reindexed():
    output=window();data=frame(output).iloc[::-1]
    with pytest.raises(ValueError,match="exactly match"):
        multi_tp_intent(config(),data,output)


@pytest.mark.parametrize("marker",[True,1,"", "intrabar_multi_tp_v2"])
def test_unknown_policy_rejects(marker):
    with pytest.raises(ValueError,match="unsupported WFO"):
        validate_multi_tp_endpoint(config(marker))


@pytest.mark.parametrize("mode",["intrabar_bracket","intrabar_bracket_reference"])
def test_unsupported_backend_rejects_before_any_data_or_account(mode):
    class Untouched:
        def __getattribute__(self,name):raise AssertionError("execution input accessed: "+name)
    with pytest.raises(NotImplementedError,match="explicit Rust"):
        execute_window(replace(config(),mode=mode),Untouched(),window())


@pytest.mark.parametrize("cfg,plan",[(config(None),True),(config(),False)])
def test_marker_and_payload_must_agree_before_data_access(cfg,plan):
    class Untouched:
        def __getattribute__(self,name):raise AssertionError("execution input accessed: "+name)
    with pytest.raises(ValueError,match="requires"):
        execute_window(cfg,Untouched(),window(plan=plan))


def test_multi_tp_policy_requires_chronological_contract():
    cfg=config();metadata={**cfg.metadata,"execution_contract":ExecutionContract.intrabar_bracket().to_metadata()}
    with pytest.raises(ValueError,match="chronological post-fee"):
        validate_multi_tp_endpoint(replace(cfg,metadata=metadata))


def test_route_admission_keeps_marker_out_of_other_routes():
    outer=SimpleNamespace(wfo_execution_config=config(),wfo_financial_provider=None)
    wf=SimpleNamespace(target_mode="order_commands",fold_account_policy="carry_position",scoring_backend="endpoint",
        optimization_mode="mode_4_is_only_robust",metadata={})
    with pytest.raises(ValueError,match="incompatible"):
        validate_execution_route(outer,wf)


def test_existing_execution_adapter_dispatches_one_typed_intent_without_account(monkeypatch):
    import quantbt.endpoint as module
    output=window();cfg=config();calls=[]
    class FakeEndpoint:
        def __init__(self,c):self.config=c
        def backtest(self,**kwargs):
            calls.append(kwargs)
            return SimpleNamespace(symbols=["X"],metadata={"execution_contract":cfg.metadata["execution_contract"]})
    monkeypatch.setattr(module,"QuantBTEndpoint",FakeEndpoint)
    result=execute_window(cfg,frame(output),output,symbols=["X"])
    assert len(calls)==1 and calls[0]["intent"].multi_tp is output.multi_tp
    assert calls[0]["intent"].entry_size[0]==4.
    assert result.metadata["wfo_execution_window"]["schema"]==MULTI_TP_WINDOW_SCHEMA
    assert result.metadata["wfo_execution_window"]["multi_tp_policy"]==MULTI_TP_POLICY


def test_opt_in_marker_changes_existing_meta_compatibility_not_scalar_default():
    from quantbt.optimization.meta_selection.domains.execution import ExecutionDomainAdapter
    def compatibility(cfg):
        scorer=SimpleNamespace(score_config=cfg,symbols=["X"],_meta_economics_id="e",
            _meta_adapter=SimpleNamespace(contract=SimpleNamespace(metric_id="m")))
        runtime=SimpleNamespace(engine=SimpleNamespace(scorer=scorer,config=SimpleNamespace(target_mode="intrabar",
            calendar_contract="utc",fold_account_policy="carry_position")),context=SimpleNamespace(instrument_id="X"))
        return ExecutionDomainAdapter(runtime).compatibility()
    baseline=compatibility(config(None));opt_in=compatibility(config())
    assert baseline!=opt_in
    assert config(None).metadata.get(MULTI_TP_POLICY_KEY) is None


def test_window_slice_and_stitch_preserve_plan_rows_and_nan_padding():
    first=window(take_profit_value=[np.nan]*3)
    index=pd.date_range(first.index[0]-pd.Timedelta("1h"),periods=5,freq="1h",tz="UTC")
    sliced=first.slice(first.index[1:])
    assert sliced.multi_tp.rows==first.multi_tp.rows[1:]
    combined=stitch_execution_windows((first,),index)
    assert combined.schema==MULTI_TP_WINDOW_SCHEMA and combined.multi_tp.bars==5
    assert combined.intent.take_profit_value.isna().all()
    np.testing.assert_array_equal(combined.intent.entry_signal,[0.,4.,0.,0.,0.])
    assert combined.multi_tp.rows[0] is first.multi_tp.rows[0]
    assert combined.multi_tp.rows[-1] is first.multi_tp.rows[0]


def test_mixed_window_schema_cannot_silently_drop_targets():
    first=window();second=window(plan=False)
    shifted=second.index+pd.Timedelta("3h")
    second=replace(second,index=shifted,intent=second.intent.set_axis(shifted))
    with pytest.raises(ValueError,match="cannot mix"):
        stitch_execution_windows((first,second),first.index.append(shifted))


def test_legacy_window_positional_fields_are_preserved_and_plan_appended():
    from dataclasses import fields
    assert [item.name for item in fields(WfoExecutionWindow)]==[
        "route","index","intent","session","commands","strategy_factory","parts","schema","multi_tp","callback_activation"]
    old=window(plan=False)
    assert old.schema=="wfo-execution-window-v1" and old.multi_tp is None
    assert old.callback_activation is None
    assert old.slice(old.index[:2]).multi_tp is None
