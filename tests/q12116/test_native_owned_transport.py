"""Nonfinancial sidecar encoding and exact additive clock handshake."""
import pytest
from quantbt.backends.native_owned_execution import encode,require_support
from quantbt.backends.native_event_chronology_wire import wire_binding,validate_chronology_descriptor
from quantbt.core import generated_owned_execution_contracts as w
from quantbt.core.orders import OrderCommand
from quantbt.core.schema import OrderSide,OrderType
from quantbt.core.owned_protection import OwnedProtectionV2,expand_owned_brackets
from quantbt.core.portfolio_conditional import PortfolioTargetV1
from quantbt.core.close_ingress import CloseIngressOHLCV1

def test_typed_sidecar_keeps_legacy_boolean_distinct_and_interns_owner_once():
    c=OrderCommand(timestamp=0,symbol='A',side=OrderSide.BUY,order_type=OrderType.MARKET,qty=1.,
        order_id='a',strategy_id='alpha',group_id='cycle',owned_protection=OwnedProtectionV2(.03,.05,True,True),
        portfolio_target=PortfolioTargetV1(.25,'weight'))
    rows=expand_owned_brackets((c,));owners={'__account__':0};codes,values=encode(rows,[7,8,9],owners)
    assert owners=={'__account__':0,'alpha':1}
    assert list(codes[:,0])==[7,8,9] and list(codes[:,1])==[1,1,1]
    assert list(codes[:,2])==[w.ROLE_TARGET,w.ROLE_TAKE_PROFIT,w.ROLE_STOP_LOSS]
    assert list(values[0])==[.03,.05,.25,0.]
    assert [row.reduce_only for row in rows]==[False,True,True]
    assert codes[1,3]&w.FLAG_CLOSE_GROUP_ON_FLAT and codes[0,4]==w.TARGET_WEIGHT

def test_close_descriptor_cannot_be_validated_as_historical_open_clock():
    profile=CloseIngressOHLCV1((0,10),'OHLC');contract,code,bundle=wire_binding(profile)
    value=dict(schema='quantbt.native_event.chronology_descriptor.v1',contract_id=contract,
        contract_code=code,bundle_fingerprint=bundle,routes=('full_session_typed_step',),
        snapshot_schema='quantbt.native_event.chronology_step.v1',legacy_registry_unchanged=True)
    assert validate_chronology_descriptor(value,profile=profile)
    with pytest.raises(ValueError):validate_chronology_descriptor(value)

def test_missing_native_transport_refuses_without_financial_execution():
    with pytest.raises(NotImplementedError):require_support(object())

def test_ordinary_default_account_tape_does_not_consume_policy_registry_rows():
    c=OrderCommand(timestamp=0,symbol='A',side=OrderSide.BUY,order_type=OrderType.MARKET,qty=1.)
    owners={'__account__':0};codes,values=encode([c]*20_000,range(20_000),owners)
    assert codes.shape==(0,w.CODE_WIDTH) and values.shape==(0,w.VALUE_WIDTH)
    assert owners=={'__account__':0}
