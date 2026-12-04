"""Declared-path risk ordering; synthetic arithmetic, not venue calibration."""
from dataclasses import replace
import gzip
import os
from pathlib import Path
import pickle
from threading import RLock
from types import SimpleNamespace
import uuid

import numpy as np
import pandas as pd
import pytest

from quantbt.core.execution_contract import EntryMarginPolicy, ExecutionContract, IntrabarSameBarPolicy
from quantbt.core.intrabar_ordered_path import ordered_intrabar_boundary
from quantbt.core.intrabar_reference import IntrabarEventFlag, IntrabarIntentTape, IntrabarLevelMode, run_intrabar_reference
from quantbt.core.market_tape import prepare_market_tape
from quantbt.core.schema import AccountConfig
from quantbt.preparation.native_intrabar_requests import prepare_intrabar_request


def boundary(**overrides):
    values = dict(equity=1000., position=190., last_reference=100., open_price=100.,
        high=115., low=85., close=100., stop=90., target=float("nan"), contract_size=1.,
        maintenance_ratio=.05, high_first=False)
    return ordered_intrabar_boundary(**(values | overrides))


@pytest.mark.parametrize("side", [1, -1])
def test_risk_before_stop_has_literal_first_passage(side):
    result = boundary(position=side*190., stop=90. if side == 1 else 110., high_first=side < 0)
    assert result.reason == "liquidation"
    assert result.reference == pytest.approx(18000/180.5 if side == 1 else 20000/199.5)
    assert result.equity == pytest.approx(abs(side*190.)*result.reference*.05)


@pytest.mark.parametrize("side", [1, -1])
def test_stop_before_distant_risk_is_not_liquidation(side):
    result = boundary(position=side*19., maintenance_ratio=.005,
        stop=90. if side == 1 else 110., high_first=side < 0)
    assert (result.reason, result.equity) == ("stop_loss", 810.)


def test_risk_stop_tp_tie_is_risk_first():
    result = boundary(position=100., maintenance_ratio=.1, stop=100., target=100.)
    assert (result.reason, result.reference, result.equity) == ("liquidation", 100., 1000.)


def test_named_path_changes_first_event_not_future_risk_priority():
    result = boundary(high_first=True, target=110.)
    assert (result.reason, result.equity, result.reference) == ("take_profit", 2900., 110.)
    assert result.ambiguous
    assert boundary(target=110.).reason == "liquidation"


def test_actual_entry_slippage_is_marked_back_before_risk():
    result = boundary(equity=960., last_reference=101., position=190.)
    assert result.reason == "liquidation"
    assert (result.reference, result.equity) == (100., 770.)


@pytest.mark.parametrize("rate", [0., .03, -.03])
def test_close_settlement_has_explicit_applied_flag_even_zero(rate):
    result = boundary(position=19., maintenance_ratio=.5, high=100., low=100., stop=float("nan"),
        close_funding_rate=rate)
    assert result.funding_applied
    assert result.funding == pytest.approx(1900.*rate)
    assert result.reason == ("liquidation" if rate > 0 else None)


def test_no_closing_funding_for_earlier_stop_even_if_open_equals_close():
    result = boundary(position=19., maintenance_ratio=.005, close_funding_rate=.1)
    assert result.reason == "stop_loss"
    assert not result.funding_applied and result.funding == 0.


def test_contract_is_explicit_versioned_and_roundtrips_without_changing_legacy():
    old = ExecutionContract.intrabar_bracket()
    assert old.engine_id == "intrabar_bracket_v1" and "entry_margin_policy" not in old.to_metadata()
    new = ExecutionContract.intrabar_bracket_chronological(same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH)
    assert new.engine_id == "intrabar_bracket_chronological_v1"
    assert ExecutionContract.from_metadata(new.to_metadata()) == new
    with pytest.raises(ValueError, match="explicit OHLC/OLHC"):
        replace(new, same_bar_policy=IntrabarSameBarPolicy.CONSERVATIVE)
    with pytest.raises(ValueError, match="post_entry_fee"):
        replace(new, entry_margin_policy=EntryMarginPolicy.LEGACY_PRE_FEE_V1)


def test_public_factories_bind_the_actual_contract_without_account_execution():
    from quantbt.endpoint import QuantBTEndpoint
    contract = ExecutionContract.intrabar_bracket_chronological(same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH)
    for factory in (QuantBTEndpoint.intrabar_bracket_reference, QuantBTEndpoint.intrabar_bracket_rust,
                    QuantBTEndpoint.intrabar_bracket):
        endpoint = factory(execution_contract=contract)
        assert endpoint.config.metadata["execution_contract_id"] == contract.engine_id
        assert endpoint.config.metadata["execution_contract"] == contract.to_metadata()
        with pytest.raises(ValueError, match="execution_contract_id"):
            factory(execution_contract=contract, metadata={"execution_contract_id": "intrabar_bracket_v1"})


@pytest.mark.parametrize("name,value", [("signal_phase", "bar_open"), ("market_fill_policy", "close"),
    ("funding_phase", "position_at_close"), ("liquidation_priority", "user_stop_first"),
    ("trailing_update_phase", "none")])
def test_new_contract_rejects_ignored_semantics(name, value):
    new = ExecutionContract.intrabar_bracket_chronological(same_bar_policy=IntrabarSameBarPolicy.OHLC_PATH)
    with pytest.raises(ValueError, match=name):
        replace(new, **{name: value})


def request_fixture(capability=True, schema=1):
    calls = []
    class Core:
        entry_margin_policy_schema_version = staticmethod(lambda: 1)
        risk_order_policy_schema_version = staticmethod(lambda: schema)
        @staticmethod
        def from_prepared(*args, **kwargs):
            calls.append(kwargs)
            return SimpleNamespace(fingerprint=str(sorted(kwargs.items())),
                requested_quantity_rule_v2=lambda:'bounded_ulp_lot_floor_v2' if kwargs.get('risk_order_policy')==2 else None)
    class Store(dict):
        def put(self, key, value, **kwargs):
            self[key] = value
    native = SimpleNamespace(NativeIntrabarRequestCore=Core,
        capabilities=lambda: {"native_intrabar_ordered_risk_v1": capability},
        event_requested_quantity_descriptor_v2=lambda:dict(
            schema='quantbt.native_event.requested_quantity_descriptor.v2',authority='shared_native_numeric',
            rule='bounded_ulp_lot_floor_v2',max_quantized_count=9_007_199_254_740_991,
            legacy_default_unchanged=True,surfaces=('owned_targets','ordered_intrabar')))
    cache = SimpleNamespace(_native=lambda: native, _lock=RLock(), _request_cache=Store(),
        _ingress_copy_count=0, _ingress_copied_bytes=0)
    market = SimpleNamespace(symbols=("SYNTH",), signature="market", core=SimpleNamespace(bars=2))
    kwargs = dict(entry_side=np.array([1, 0], np.int8), entry_size=np.array([10., 0.]),
        stop_value=None, take_profit_value=None, trailing_value=None, exit_long=None, exit_short=None,
        level_mode=1, initial_capital=1000., leverage=2., maintenance_ratio=.005, margin_buffer=0.,
        contract_size=1., fee_rate=0., slippage_rate=0., sizing_mode=1, fixed_notional=0., equity_fraction=0.,
        risk_fraction=0., qty_step=0., min_qty=0., min_notional=0., tick_size=0.,
        bar_timestamp_semantics=1, same_bar_policy=4, take_profit_gap_policy=1, close_on_last_bar=False,
        entry_margin_policy=2)
    return cache, market, kwargs, calls


@pytest.mark.parametrize("capability,schema", [(False, 1), (True, 0), (True, 2), (True, True), (True, "1")])
def test_old_native_rejects_before_constructor_even_for_one_shot(capability, schema):
    cache, market, kwargs, calls = request_fixture(capability, schema)
    with pytest.raises(RuntimeError, match="ordered_risk_v1 schema 1"):
        prepare_intrabar_request(cache, market, **kwargs, risk_order_policy=2, reuse_request=False)
    assert not calls and not cache._request_cache


def test_policy_separates_cache_and_cached_hit_cannot_skip_handshake():
    cache, market, kwargs, calls = request_fixture()
    old = prepare_intrabar_request(cache, market, **kwargs)
    new = prepare_intrabar_request(cache, market, **kwargs, risk_order_policy=2)
    assert new is not old and "risk_order_policy" not in calls[0]
    assert calls[1]["risk_order_policy"] == 2
    assert prepare_intrabar_request(cache, market, **kwargs, risk_order_policy=2) is new
    quantity_descriptor=cache._native().event_requested_quantity_descriptor_v2
    cache._native = lambda: SimpleNamespace(NativeIntrabarRequestCore=object,
        event_requested_quantity_descriptor_v2=quantity_descriptor)
    with pytest.raises(RuntimeError, match="ordered_risk_v1 schema 1"):
        prepare_intrabar_request(cache, market, **kwargs, risk_order_policy=2)
    assert len(calls) == 2


@pytest.mark.parametrize("value", [0, 3, True, "2", 2., np.nan])
def test_bad_risk_policy_never_constructs_native_request(value):
    cache, market, kwargs, calls = request_fixture()
    with pytest.raises(ValueError, match="risk_order_policy must be integer"):
        prepare_intrabar_request(cache, market, **kwargs, risk_order_policy=value)
    assert not calls


@pytest.mark.parametrize("side,qty,mm,expected", [(1, 190., .05, 0.), (-1, 190., .05, 0.),
    (1, 19., .005, 810.), (-1, 19., .005, 810.)])
def test_reference_integrates_path_with_one_actual_owner(tmp_path, side, qty, mm, expected):
    frame = pd.DataFrame([[100.]*4, [100.]*4, [100., 115., 85., 100.]],
        columns=["open", "high", "low", "close"],
        index=pd.date_range("2024-01-01", periods=3, freq="1h", tz="UTC"))
    inputs = dict(tape=prepare_market_tape(data=frame, symbols=["SYNTH"], use_funding=False),
        intent=IntrabarIntentTape.from_arrays(entry_side=[side, 0, 0], entry_size=[qty]*3,
            stop_value=[90. if side > 0 else 110.]*3, level_mode=IntrabarLevelMode.ABSOLUTE_PRICE),
        account=AccountConfig(initial_capital=1000., leverage=20. if qty == 190. else 2., maintenance_ratio=mm),
        contract=ExecutionContract.intrabar_bracket_chronological(close_on_last_bar=False,
            same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH if side > 0 else IntrabarSameBarPolicy.OHLC_PATH))
    root = Path(os.environ.get("Q121_ORDERED_REFERENCE_PACKETS", tmp_path))
    root.mkdir(parents=True, exist_ok=True)
    token = str(uuid.uuid4())
    with gzip.open(root / (token+".input.pkl.gz"), "xb") as stream:
        pickle.dump(inputs, stream, protocol=5)
    result = run_intrabar_reference(**inputs)
    with gzip.open(root / (token+".result.pkl.gz"), "xb") as stream:
        pickle.dump(result, stream, protocol=5)
    assert result.equity.iloc[-1] == expected
    assert result.liquidated is (qty == 190.)
    assert len(result.fills) == 2
    assert result.fills[-1].reason.value == ("liquidation" if qty == 190. else "stop_loss")
    assert result.metadata["execution_contract"] == inputs["contract"].to_metadata()
    assert not int(result.event_flags.iloc[-1]) & int(IntrabarEventFlag.FUNDING)


def test_zero_maintenance_opening_insolvency_precedes_rescue_credit(tmp_path):
    frame = pd.DataFrame([[100.]*4, [100.]*4, [40.]*4], columns=["open", "high", "low", "close"],
        index=pd.date_range("2024-01-01", periods=3, freq="1h", tz="UTC"))
    inputs = dict(tape=prepare_market_tape(data=frame, symbols=["SYNTH"], use_funding=True,
            bar_timestamp_semantics="open", funding_event_timestamps=[frame.index[2]], funding_event_rates=[-.2]),
        intent=IntrabarIntentTape.from_arrays(entry_side=[1, 0, 0], entry_size=[19.]*3,
            technical_exit=[False, True, False], level_mode=IntrabarLevelMode.ABSOLUTE_PRICE),
        account=AccountConfig(initial_capital=1000., leverage=2., maintenance_ratio=0.),
        contract=ExecutionContract.intrabar_bracket_chronological(same_bar_policy=IntrabarSameBarPolicy.OLHC_PATH,
            close_on_last_bar=False))
    root = Path(os.environ.get("Q121_ORDERED_REFERENCE_PACKETS", tmp_path))
    root.mkdir(parents=True, exist_ok=True)
    token = str(uuid.uuid4())
    with gzip.open(root/(token+".input.pkl.gz"), "xb") as stream:
        pickle.dump(inputs, stream, protocol=5)
    result = run_intrabar_reference(**inputs)
    with gzip.open(root/(token+".result.pkl.gz"), "xb") as stream:
        pickle.dump(result, stream, protocol=5)
    assert result.liquidated and result.equity.iloc[-1] == 0.
    assert result.funding.sum() == 0.
    assert result.fills[-1].reason.value == "liquidation"
    assert result.fills[-1].price == 40. and result.fills[-1].qty == 19.
