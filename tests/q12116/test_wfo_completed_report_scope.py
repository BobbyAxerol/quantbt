"""Completed account facts cannot silently become a partial WFO trade roster."""
from copy import deepcopy
import importlib.util
from pathlib import Path
import sys

import pandas as pd
import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.results import BacktestResultV2

_PATH=Path(__file__).with_name("test_intrabar_executed_outcomes.py")
_SPEC=importlib.util.spec_from_file_location("_wfo_scope_recorded_facts",_PATH)
_FIXTURE=importlib.util.module_from_spec(_SPEC);sys.modules[_SPEC.name]=_FIXTURE
_SPEC.loader.exec_module(_FIXTURE)


def recorded_wfo(*,whole=False):
    original,*_=_FIXTURE.recorded("flat")
    index=original.equity.index
    metadata=dict(original.metadata,walk_forward=dict(fold_table=pd.DataFrame([
        dict(test_start=index[0 if whole else 1],test_end=index[-1])]),report_scope="oos"))
    result=BacktestResultV2(equity=original.equity,returns=original.equity.pct_change().fillna(0.),
        positions=original.positions,closes=pd.DataFrame({"Close_ETH":[100.,100.,90.]},index=index),
        symbols=["ETH"],initial_capital=1000.,leverage=1.,fees=original.fees,
        funding=original.funding,metadata=metadata)
    endpoint=QuantBTEndpoint.walk_forward(lambda **_:None,optimization_mode="none")
    endpoint.result=result
    return endpoint,result


@pytest.mark.parametrize("scope",["full","auto","oos","test"])
@pytest.mark.parametrize("whole",[False,True])
def test_endpoint_result_scope_parity_and_exact_population(scope,whole):
    endpoint,result=recorded_wfo(whole=whole)
    source=result.metadata["executed_outcome_source_v1"]
    left=endpoint.full_report(scope=scope)["closed_outcomes_v1"]
    right=result.full_report(scope=scope)["closed_outcomes_v1"]
    assert left==right and left["source_identity"]==source.result_identity
    if scope=="full" or whole:
        assert left["status"]=="available" and left["contract"]["scope"]=="full"
        metrics={row["metric_id"].rsplit(".",1)[-1]:row for row in left["metrics"]}
        assert metrics["closed_count"]["value"]==1
        assert metrics["win_rate"]["value"]==0.
        assert metrics["net_pnl"]["value"]==pytest.approx(-60.776)
    else:
        assert left["status"]=="unavailable" and "exact full executed scope" in left["reason"]
        assert left["metrics"]==[]


@pytest.mark.parametrize("field",["equity","fees","positions"])
def test_full_wfo_report_rejects_changed_paths_without_new_native_source(field):
    _,result=recorded_wfo();before=result.metadata["executed_outcome_source_v1"]
    value=getattr(result,field).copy()
    if value.ndim==1:value.iloc[-1]+=1.
    else:value.iloc[-1,0]+=1.
    setattr(result,field,value)
    group=result.full_report(scope="full")["closed_outcomes_v1"]
    assert group["status"]=="invalid" and group["source_identity"]==before.result_identity


def test_report_does_not_mutate_original_paths_source_or_trade_population():
    endpoint,result=recorded_wfo();source=result.metadata["executed_outcome_source_v1"]
    before={name:getattr(result,name).copy(deep=True) for name in ("equity","positions","fees","funding")}
    descriptor=deepcopy(source.to_metadata());facts=(source.integer_data,source.financial_data)
    for scope in ("auto","full","oos","test"):endpoint.full_report(scope=scope)
    assert source.to_metadata()==descriptor and (source.integer_data,source.financial_data)==facts
    assert result.metadata["executed_outcome_source_v1"] is source
    for name,expected in before.items():
        assert getattr(result,name).equals(expected)
