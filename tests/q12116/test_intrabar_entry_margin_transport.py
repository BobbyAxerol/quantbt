"""Request transport/identity controls; fake constructor never executes finance."""
from threading import RLock
from types import SimpleNamespace

import numpy as np
import pytest

from quantbt.preparation.native_intrabar_requests import prepare_intrabar_request


class Store:
    def __init__(self):
        self.values = {}

    def get(self, key):
        return self.values.get(key)

    def put(self, key, value, *, size_bytes):
        self.values[key] = value


def fixture(version=1):
    calls = []

    class Core:
        @classmethod
        def from_prepared(cls, *args, **kwargs):
            calls.append(kwargs)
            return SimpleNamespace(fingerprint="legacy" if "entry_margin_policy" not in kwargs else "post-fee")

    if version is not None:
        Core.entry_margin_policy_schema_version = staticmethod(lambda: version)
    cache = SimpleNamespace(_lock=RLock(), _request_cache=Store(),
        _native=lambda: SimpleNamespace(NativeIntrabarRequestCore=Core),
        _ingress_copy_count=0, _ingress_copied_bytes=0)
    market = SimpleNamespace(symbols=("ETH",), signature="immutable-market", core=SimpleNamespace(bars=2))
    kwargs = dict(entry_side=np.array([1, 0], dtype=np.int8), entry_size=np.array([10.0, 0.0]),
        stop_value=None, take_profit_value=None, trailing_value=None, exit_long=None, exit_short=None,
        level_mode=1, initial_capital=1_000.0, leverage=1.0, maintenance_ratio=0.005,
        margin_buffer=0.0, contract_size=1.0, fee_rate=0.0004, slippage_rate=0.0,
        sizing_mode=1, fixed_notional=0.0, equity_fraction=1.0, risk_fraction=0.0,
        qty_step=1.0, min_qty=0.0, min_notional=0.0, tick_size=1.0,
        bar_timestamp_semantics=1, same_bar_policy=4, take_profit_gap_policy=1,
        close_on_last_bar=False)
    return cache, market, kwargs, calls


@pytest.mark.parametrize("version", [None, 0, 2, True, "1"])
def test_old_or_wrong_native_capability_rejects_before_constructor_and_cache(version):
    cache, market, kwargs, calls = fixture(version)
    with pytest.raises(RuntimeError, match="post_entry_fee_v1 schema 1"):
        prepare_intrabar_request(cache, market, entry_margin_policy=2, **kwargs)
    assert not calls
    assert not cache._request_cache.values


@pytest.mark.parametrize("policy", [0, 3, True, 2.0, "2", np.nan])
def test_unknown_numeric_policy_rejects_without_constructing_request(policy):
    cache, market, kwargs, calls = fixture()
    with pytest.raises(ValueError, match="entry_margin_policy must be integer"):
        prepare_intrabar_request(cache, market, entry_margin_policy=policy, **kwargs)
    assert not calls


def test_policy_is_in_cache_identity_but_legacy_keyword_shape_is_unchanged():
    cache, market, kwargs, calls = fixture()
    legacy = prepare_intrabar_request(cache, market, **kwargs)
    corrected = prepare_intrabar_request(cache, market, entry_margin_policy=2, **kwargs)
    assert corrected is not legacy
    assert len(cache._request_cache.values) == 2
    assert "entry_margin_policy" not in calls[0]
    assert calls[1]["entry_margin_policy"] == 2
    assert prepare_intrabar_request(cache, market, **kwargs) is legacy
    assert prepare_intrabar_request(cache, market, entry_margin_policy=2, **kwargs) is corrected
    assert len(calls) == 2


def test_corrected_cached_request_cannot_skip_current_capability_guard():
    cache, market, kwargs, calls = fixture()
    prepare_intrabar_request(cache, market, entry_margin_policy=2, **kwargs)
    cache._native = lambda: SimpleNamespace(NativeIntrabarRequestCore=object)
    with pytest.raises(RuntimeError, match="post_entry_fee_v1 schema 1"):
        prepare_intrabar_request(cache, market, entry_margin_policy=2, **kwargs)
    assert len(calls) == 1


def test_one_shot_request_cannot_bypass_corrected_capability_guard():
    cache, market, kwargs, calls = fixture(None)
    with pytest.raises(RuntimeError, match="post_entry_fee_v1 schema 1"):
        prepare_intrabar_request(cache, market, entry_margin_policy=2, reuse_request=False, **kwargs)
    assert not calls


def test_frozen_legacy_request_does_not_require_new_native_surface():
    cache, market, kwargs, calls = fixture(None)
    result = prepare_intrabar_request(cache, market, **kwargs)
    assert result.signature == "legacy"
    assert len(calls) == 1 and "entry_margin_policy" not in calls[0]
