"""Native outcome setup is opt-in retention, not financial execution."""
from types import SimpleNamespace as NS

import numpy as np
import pandas as pd
import pytest

from quantbt.backends.native_event_outcomes import CAPABILITY, initialize_capture, validate_capture_binding
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1


def owner():
    index=pd.date_range("2026-01-01",periods=3,freq="h",tz="UTC")
    calls=[]
    prices=np.asarray([[100.],[100.],[110.]])
    obj=NS(chronology=ChronologicalOHLCV1(tuple(int(x)-3600*10**9 for x in index.asi8),"OLHC"),
        window=NS(is_full=True),_core=NS(set_executed_outcome_capture_v1=calls.append,
            executed_outcome_snapshot_v1=lambda:None, executed_outcome_scope_identity_v1=lambda:"a"*64),symbols=["A"],idx=index,opens_arr=prices,
        volumes_arr=np.zeros_like(prices),
        market_arrays=NS(highs=prices,lows=prices,closes=prices,funding=np.zeros((3,1)),is_funding_bar=np.zeros(3,dtype=bool)),
        initial_capital=1000.,maintenance_ratio=.005,slippage=0.,use_funding=False,
        contract_sizes=np.asarray([1.]),leverages=np.asarray([1.]),fee_rates=np.asarray([.0004]),
        constraints=NS(as_dict=lambda:dict(A=dict(qty_step=1.,min_qty=1.,min_notional=0.))))
    return obj,calls


def test_disabled_capture_needs_no_market_or_native_owner():
    obj=NS()
    initialize_capture(obj,requested=False,capabilities={},currency=None)
    assert obj._executed_outcome_capture is False


@pytest.mark.parametrize("value",[None,1,"true"])
def test_capture_request_is_exact_bool(value):
    with pytest.raises(TypeError):initialize_capture(NS(),requested=value,capabilities={},currency=None)


def test_old_wheel_reports_missing_authority_without_financial_fallback():
    obj,calls=owner();initialize_capture(obj,requested=True,capabilities={},currency="USDT")
    assert not calls and obj._executed_outcome_capture is False
    assert CAPABILITY in obj._executed_outcome_reason


@pytest.mark.parametrize("field",["set_executed_outcome_capture_v1","executed_outcome_snapshot_v1",
                                  "executed_outcome_scope_identity_v1"])
def test_claimed_capability_without_methods_fails_before_setup(field):
    obj,calls=owner();delattr(obj._core,field)
    with pytest.raises(RuntimeError,match="class methods"):
        initialize_capture(obj,requested=True,capabilities={CAPABILITY:True},currency="USDT")
    assert not calls


@pytest.mark.parametrize("partial",["window","chronology"])
def test_non_full_or_non_chronological_scope_is_not_silently_bound(partial):
    obj,calls=owner()
    if partial=="window":obj.window.is_full=False
    else:obj.chronology=None
    initialize_capture(obj,requested=True,capabilities={CAPABILITY:True},currency="USDT")
    assert not calls and "full chronological" in obj._executed_outcome_reason


def test_setup_binds_full_market_policy_and_currency_once_without_account_step():
    obj,calls=owner();initialize_capture(obj,requested=True,capabilities={CAPABILITY:True},currency="USDT")
    assert calls==[16384] and obj._executed_outcome_capture is True
    assert len(obj._executed_outcome_market_identity)==len(obj._executed_outcome_policy_identity)==64
    assert obj._executed_outcome_currency=="USDT"
    validate_capture_binding(obj)


@pytest.mark.parametrize("change",["price","currency","multiplier","fee","opening"])
def test_source_identities_bind_material_inputs_not_just_timestamps(change):
    left,_=owner();right,_=owner()
    currency="USDT"
    if change=="price":right.opens_arr=right.opens_arr.copy();right.opens_arr[1,0]=101.
    elif change=="currency":currency="USD"
    elif change=="multiplier":right.contract_sizes=np.asarray([10.])
    elif change=="fee":right.fee_rates=np.asarray([.001])
    else:
        right.chronology=ChronologicalOHLCV1((right.chronology.opening_ns[0],right.chronology.opening_ns[1]+1,right.chronology.opening_ns[2]),"OLHC")
    initialize_capture(left,requested=True,capabilities={CAPABILITY:True},currency="USDT")
    initialize_capture(right,requested=True,capabilities={CAPABILITY:True},currency=currency)
    assert left._executed_outcome_market_identity!=right._executed_outcome_market_identity
    assert (left._executed_outcome_policy_identity!=right._executed_outcome_policy_identity)==(change!="price")


@pytest.mark.parametrize("change",["price","volume","funding","currency","multiplier","fee"])
def test_post_prepare_input_or_policy_mutation_is_invalid_not_new_authority(change):
    from quantbt.core.outcome_source import OutcomeInvalid
    obj,_=owner();initialize_capture(obj,requested=True,capabilities={CAPABILITY:True},currency="USDT")
    if change=="price":obj.opens_arr[1,0]=101.
    elif change=="volume":obj.volumes_arr[1,0]=1.
    elif change=="funding":obj.market_arrays.funding[1,0]=.01
    elif change=="currency":obj._executed_outcome_currency="USD"
    elif change=="multiplier":obj.contract_sizes[0]=10.
    else:obj.fee_rates[0]=.001
    with pytest.raises(OutcomeInvalid,match="changed after preparation"):validate_capture_binding(obj)
