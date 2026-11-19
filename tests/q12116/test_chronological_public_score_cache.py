"""Fake-native public score preparation only; no finance or runner imports."""

from __future__ import annotations

import numpy as np
import pytest

from tests.q12116 import test_chronological_preparation_cache as legacy


api = legacy.api
SCORE_SCHEMA = "public-event-scalar-score-v1"
SCORE_CAPABILITY = "native_event_public_scalar_score_v1"


def _enable_score(rig):
    native, state = rig.native, rig.native.state
    state.capabilities[SCORE_CAPABILITY] = True
    state.descriptor["public_score_schema"] = SCORE_SCHEMA
    state.score_plan_calls = 0
    state.score_keywords = []

    class Template(native.NativeChronologicalTemplateCoreV2):
        @classmethod
        def from_prepared(cls, *args, public_score_trading_days=None, **kwargs):
            state.score_keywords.append(public_score_trading_days)
            result = super().from_prepared(*args, **kwargs)
            result._score(public_score_trading_days)
            return result

        def _score(self, days):
            self.public_score_fingerprint = None
            self.public_score_policy = None
            if days is None:
                return
            state.score_plan_calls += 1
            first, last = int(self.closing[0]), int(self.closing[-1])
            annualization = float(days) if self.bars == 1 else (
                31_557_600.0 / (float(np.median(np.diff(self.closing))) / 1_000_000_000)
            )
            policy = dict(
                schema=SCORE_SCHEMA, trading_days=days, bar_annualization=annualization,
                elapsed_days=((last - first) // 1000 / 1_000_000) / 86_400,
                first_ns=first, last_ns=last, bars=self.bars,
            )
            fingerprint = legacy._fingerprint(self.fingerprint, policy)
            self.public_score_fingerprint = fingerprint
            self.public_score_policy = dict(policy, policy_fingerprint=fingerprint)

        def window(self, start, end):
            result = super().window(start, end)
            days = None if self.public_score_policy is None else self.public_score_policy["trading_days"]
            result._score(days)
            return result

    class Request(native.NativeChronologicalRequestCoreV2):
        @classmethod
        def from_template_command_tape(cls, template, *args, **kwargs):
            result = super().from_template_command_tape(template, *args, **kwargs)
            result.public_score_fingerprint = template.public_score_fingerprint
            result.public_score_policy = (
                None if template.public_score_policy is None else dict(template.public_score_policy)
            )
            if result.public_score_fingerprint is not None:
                result.fingerprint = legacy._fingerprint(
                    result.fingerprint, result.public_score_fingerprint,
                )
            return result

    native.NativeChronologicalTemplateCoreV2 = Template
    native.NativeChronologicalRequestCoreV2 = Request


@pytest.fixture
def rig(api):
    result = legacy._rig(api, max_entries=64)
    _enable_score(result)
    return result


def _template(rig, days=252, **overrides):
    return legacy._template(rig, public_score_trading_days=days, **overrides)


def _route(rig, route, days=252):
    template = _template(rig, days)
    if route == "template":
        return template, lambda: _template(rig, days)
    if route == "window":
        return legacy._window(rig, template), lambda: legacy._window(rig, template)
    return legacy._request(rig, template), lambda: legacy._request(rig, template)


def _entry(cache, record):
    return next(entry for entry in cache._entries.values() if entry.value is record)


def _legacy_keys(rig, template, window):
    helpers, owner = rig.api.helpers, rig.api.owner
    inputs = legacy._template_inputs(rig)
    template_key = (helpers._TEMPLATE_SCHEMA, owner._digest(
        helpers._TEMPLATE_SCHEMA, owner._PREPARATION_SCHEMA, rig.api.bundle,
        rig.market.signature, inputs["opening_ns"], inputs["path"],
        *(inputs[name] for name in ("minimum_notionals", "contract_sizes", "leverages", "fee_rates")),
        (1000.0, 0.1, 0.01, True),
    ))
    window_key = (helpers._WINDOW_SCHEMA, owner._digest(
        helpers._WINDOW_SCHEMA, owner._PREPARATION_SCHEMA, rig.api.bundle,
        rig.market.signature, template.signature, (1, 4),
    ))
    tape = legacy._tape(window)
    request_key = (helpers._REQUEST_SCHEMA, owner._digest(
        helpers._REQUEST_SCHEMA, owner._PREPARATION_SCHEMA, rig.api.bundle,
        rig.market.signature, window.signature, helpers._WORKLOAD,
        *(tape[name] for name in (
            "command_ptr", "command_codes", "command_values", "expiry_ns", "expiry_present",
        )),
        (0, None),
    ))
    return template_key, window_key, request_key


def test_none_preserves_exact_old_constructor_and_all_legacy_keys(api):
    rig = legacy._rig(api)
    # This fake's old constructor has no score keyword and its cores have no getters.
    template = _template(rig, None)
    window = legacy._window(rig, template)
    request = legacy._request(rig, window)
    assert legacy._template(rig) is template
    assert _template(rig, None) is template
    assert legacy._window(rig, template) is window
    assert legacy._request(rig, window) is request
    template_key, window_key, request_key = _legacy_keys(rig, template, window)
    assert set(rig.cache._template_cache._entries) == {template_key, window_key}
    assert set(rig.cache._request_cache._entries) == {request_key}
    assert rig.native.state.template_calls == rig.native.state.window_calls == 1
    assert rig.native.state.request_calls == 1


def test_disabled_new_wheel_ignores_optional_capability_and_descriptor(rig):
    del rig.native.state.capabilities[SCORE_CAPABILITY]
    rig.native.state.descriptor["public_score_schema"] = "unsupported-score"
    template = _template(rig, None)
    window = legacy._window(rig, template)
    request = legacy._request(rig, window)
    assert template.core.public_score_policy is None
    assert request.core.public_score_fingerprint is None
    assert _template(rig, None) is template
    assert legacy._request(rig, window) is request
    template_key, window_key, request_key = _legacy_keys(rig, template, window)
    assert set(rig.cache._template_cache._entries) == {template_key, window_key}
    assert set(rig.cache._request_cache._entries) == {request_key}
    assert rig.native.state.score_plan_calls == 0


@pytest.mark.parametrize("value", (
    True, False, np.bool_(True), 0, np.int64(0), -1, 252.0, np.float64(365),
    float("nan"), float("inf"), "252", [], np.array(252), 2**63, -(2**63) - 1,
))
def test_convention_is_positive_nonboolean_integral_i64_before_lookup(rig, value):
    before = rig.cache.diagnostics
    with pytest.raises(ValueError, match="public_score_trading_days"):
        _template(rig, value)
    assert rig.native.state.template_calls == rig.native.state.score_plan_calls == 0
    assert rig.cache.diagnostics == before


@pytest.mark.parametrize("value", (1, np.int64(252), np.uint64(365), 2**63 - 1))
def test_valid_convention_is_forwarded_as_exact_python_integer(rig, value):
    template = _template(rig, value)
    assert rig.native.state.score_keywords == [int(value)]
    assert type(rig.native.state.score_keywords[0]) is int
    assert template.core.public_score_policy["trading_days"] == int(value)
    assert _template(rig, int(value)) is template
    assert rig.native.state.score_plan_calls == 1


def test_score_identity_is_separate_from_financial_template_and_existing_tiers(rig):
    templates = [_template(rig, days) for days in (None, 252, 365)]
    assert len({record.signature for record in templates}) == 1
    assert len({record.core.public_score_fingerprint for record in templates}) == 3
    requests = [legacy._request(rig, record) for record in templates]
    assert len({record.signature for record in requests}) == 3
    for days, template, request in zip((None, 252, 365), templates, requests):
        assert _template(rig, days) is template
        assert legacy._request(rig, template) is request
        assert isinstance(template, rig.api.owner.NativePreparedTemplate)
        assert isinstance(request, rig.api.owner.NativePreparedRequest)
        assert request.template is template
        assert request.core.public_score_policy == template.core.public_score_policy
        assert request.core.public_score_fingerprint == template.core.public_score_fingerprint
    assert set(rig.cache.diagnostics["tiers"]) == {"market", "template", "request"}
    assert rig.cache.diagnostics["tiers"]["template"]["entry_count"] == 3
    assert rig.cache.diagnostics["tiers"]["request"]["entry_count"] == 3
    assert rig.native.state.score_plan_calls == 2


def test_local_nested_and_one_bar_windows_keep_convention_and_new_score_identity(rig):
    parents = [_template(rig, days) for days in (None, 252, 365)]
    windows = [legacy._window(rig, parent) for parent in parents]
    assert len({window.signature for window in windows}) == 1
    assert len({window.core.public_score_fingerprint for window in windows}) == 3
    requests = [legacy._request(rig, window) for window in windows]
    assert len({request.signature for request in requests}) == 3
    for days, parent, window, request in zip((None, 252, 365), parents, windows, requests):
        assert legacy._window(rig, parent) is window
        assert legacy._request(rig, window) is request
        if days is None:
            continue
        policy = window.core.public_score_policy
        assert policy["trading_days"] == days and policy["bars"] == 3
        assert policy["first_ns"] == int(rig.market.core.arrays[0][1])
        assert policy["last_ns"] == int(rig.market.core.arrays[0][-1])
        assert window.core.public_score_fingerprint != parent.core.public_score_fingerprint
        nested = legacy._window(rig, window, 1, 3)
        direct = legacy._window(rig, parent, 2, 4)
        assert nested.signature == direct.signature
        assert nested.core.public_score_policy == direct.core.public_score_policy
        assert nested.core.public_score_fingerprint == direct.core.public_score_fingerprint
        assert nested.model_bytes == window.model_bytes == parent.model_bytes
        single = legacy._window(rig, window, 1, 2)
        assert single.core.public_score_policy["bars"] == 1
        assert single.core.public_score_policy["bar_annualization"] == float(days)
        assert single.core.public_score_policy["elapsed_days"] == 0.0


def test_equal_length_different_windows_cannot_alias_score_or_requests(rig):
    template = _template(rig)
    first = legacy._window(rig, template, 0, 3)
    last = legacy._window(rig, template, 1, 4)
    assert first.core.public_score_fingerprint != last.core.public_score_fingerprint
    assert first.core.public_score_policy["bars"] == last.core.public_score_policy["bars"]
    first_request = legacy._request(rig, first)
    last_request = legacy._request(rig, last)
    assert first_request.signature != last_request.signature
    assert legacy._request(rig, first) is first_request
    assert legacy._request(rig, last) is last_request


def test_cached_equal_length_window_with_wrong_local_clocks_is_rejected(rig):
    template = _template(rig)
    first = legacy._window(rig, template, 0, 3)
    last = legacy._window(rig, template, 1, 4)
    _entry(rig.cache._template_cache, last).value = first
    with pytest.raises(ValueError, match="public score window"):
        legacy._window(rig, template, 1, 4)


def test_plan_is_prepared_once_per_template_window_never_per_request(rig):
    template = _template(rig)
    window = legacy._window(rig, template)
    request = legacy._request(rig, window)
    for _ in range(3):
        assert _template(rig) is template
        assert legacy._window(rig, template) is window
        assert legacy._request(rig, window) is request
    fresh = legacy._request(rig, window, reuse_request=False)
    assert fresh is not request and fresh.signature == request.signature
    assert fresh.core.public_score_policy == window.core.public_score_policy
    assert rig.native.state.score_plan_calls == 2
    assert rig.native.state.template_calls == rig.native.state.window_calls == 1
    assert rig.native.state.request_calls == 2


def test_old_wheel_opt_in_rejects_before_constructor_and_cache_lookup(api):
    rig = legacy._rig(api)
    before = rig.cache.diagnostics
    with pytest.raises(RuntimeError, match=SCORE_CAPABILITY):
        _template(rig)
    assert rig.native.state.template_calls == 0
    assert rig.cache.diagnostics == before


@pytest.mark.parametrize("route", ("template", "window", "request"))
@pytest.mark.parametrize("value", (None, False, 1, np.bool_(True)))
def test_exact_score_capability_is_rechecked_on_warm_reuse(rig, route, value):
    _, call = _route(rig, route)
    if value is None:
        del rig.native.state.capabilities[SCORE_CAPABILITY]
    else:
        rig.native.state.capabilities[SCORE_CAPABILITY] = value
    before = rig.cache.diagnostics
    calls = (
        rig.native.state.template_calls, rig.native.state.window_calls, rig.native.state.request_calls,
    )
    with pytest.raises(RuntimeError, match=SCORE_CAPABILITY):
        call()
    assert rig.cache.diagnostics == before
    assert calls == (
        rig.native.state.template_calls, rig.native.state.window_calls, rig.native.state.request_calls,
    )


@pytest.mark.parametrize("warm_route", (None, "template", "window", "request"))
@pytest.mark.parametrize("value", (None, "public-event-scalar-score-v0", True, np.str_(SCORE_SCHEMA)))
def test_score_descriptor_is_exact_on_cold_admission_and_warm_reuse(rig, warm_route, value):
    call = (lambda: _template(rig)) if warm_route is None else _route(rig, warm_route)[1]
    if value is None:
        del rig.native.state.descriptor["public_score_schema"]
    else:
        rig.native.state.descriptor["public_score_schema"] = value
    before = rig.cache.diagnostics
    plans = rig.native.state.score_plan_calls
    with pytest.raises(RuntimeError, match="public_score_schema"):
        call()
    assert rig.cache.diagnostics == before
    assert rig.native.state.score_plan_calls == plans


@pytest.mark.parametrize("route", ("template", "window", "request"))
@pytest.mark.parametrize("target_days,other_days", ((252, 365), (252, None), (None, 252)))
def test_cross_score_cache_record_substitution_is_rejected(rig, route, target_days, other_days):
    record, call = _route(rig, route, target_days)
    other, _ = _route(rig, route, other_days)
    assert record.signature == other.signature or route == "request"
    cache = rig.cache._request_cache if route == "request" else rig.cache._template_cache
    _entry(cache, record).value = other
    with pytest.raises(ValueError, match="public score"):
        call()


@pytest.mark.parametrize("route", ("template", "window", "request"))
@pytest.mark.parametrize("field,value", (
    ("schema", "old-score"), ("policy_fingerprint", "0" * 64),
    ("trading_days", 365), ("trading_days", True), ("trading_days", 0),
    ("bars", 99), ("bars", 3.0), ("first_ns", True), ("last_ns", -(2**63)),
    ("bar_annualization", 0.0), ("bar_annualization", float("inf")),
    ("elapsed_days", -1.0), ("elapsed_days", False),
))
def test_cached_native_score_policy_tamper_is_rejected(rig, route, field, value):
    record, call = _route(rig, route)
    record.core.public_score_policy[field] = value
    with pytest.raises(ValueError, match="public score"):
        call()


@pytest.mark.parametrize("route", ("template", "window", "request"))
@pytest.mark.parametrize("corruption", (
    "uppercase", "short", "nonhex", "missing_fingerprint", "missing_policy",
    "disabled", "missing_field", "extra_field",
))
def test_native_score_getters_are_checked_on_every_cached_record(rig, route, corruption):
    record, call = _route(rig, route)
    core = record.core
    if corruption == "uppercase":
        core.public_score_fingerprint = "A" * 64
    elif corruption == "short":
        core.public_score_fingerprint = "a" * 63
    elif corruption == "nonhex":
        core.public_score_fingerprint = "g" * 64
    elif corruption == "missing_fingerprint":
        del core.public_score_fingerprint
    elif corruption == "missing_policy":
        del core.public_score_policy
    elif corruption == "disabled":
        core.public_score_fingerprint = core.public_score_policy = None
    elif corruption == "missing_field":
        del core.public_score_policy["elapsed_days"]
    else:
        core.public_score_policy["unknown"] = 1
    with pytest.raises(ValueError, match="public score"):
        call()


@pytest.mark.parametrize("route", ("window", "request"))
def test_input_template_native_score_is_validated_before_lookup(rig, route):
    template = _template(rig)

    def call():
        return (legacy._window if route == "window" else legacy._request)(rig, template)

    call()
    template.core.public_score_policy["policy_fingerprint"] = "0" * 64
    before = rig.cache.diagnostics
    with pytest.raises(ValueError, match="public score"):
        call()
    assert rig.cache.diagnostics == before


def test_window_reusing_full_parent_policy_is_rejected_without_cache_insertion(rig, monkeypatch):
    template = _template(rig)
    original = template.core.window

    def bad_window(start, end):
        core = original(start, end)
        core.public_score_fingerprint = template.core.public_score_fingerprint
        core.public_score_policy = dict(template.core.public_score_policy)
        return core

    monkeypatch.setattr(template.core, "window", bad_window)
    count = rig.cache.diagnostics["tiers"]["template"]["entry_count"]
    with pytest.raises(ValueError, match="public score"):
        legacy._window(rig, template)
    assert rig.cache.diagnostics["tiers"]["template"]["entry_count"] == count


@pytest.mark.parametrize("route", ("template", "request"))
def test_constructor_must_return_matching_score_before_caching(rig, monkeypatch, route):
    template = None if route == "template" else _template(rig)
    cls = (rig.native.NativeChronologicalTemplateCoreV2 if route == "template"
           else rig.native.NativeChronologicalRequestCoreV2)
    method = "from_prepared" if route == "template" else "from_template_command_tape"
    original = getattr(cls, method)

    def bad_constructor(cls, *args, **kwargs):
        core = original(*args, **kwargs)
        core.public_score_fingerprint = core.public_score_policy = None
        return core

    monkeypatch.setattr(cls, method, classmethod(bad_constructor))
    with pytest.raises(ValueError, match="public score"):
        if route == "template":
            _template(rig)
        else:
            legacy._request(rig, template)
    tier = "template" if route == "template" else "request"
    assert rig.cache.diagnostics["tiers"][tier]["entry_count"] == 0


def test_score_keys_include_full_native_policy_identity_not_only_financial_fingerprint(rig):
    template = _template(rig)
    request = legacy._request(rig, template)
    window = legacy._window(rig, template)
    template.core.public_score_policy["bar_annualization"] *= 2
    template.core.public_score_fingerprint = legacy._fingerprint(template.core.public_score_policy)
    template.core.public_score_policy["policy_fingerprint"] = template.core.public_score_fingerprint
    assert legacy._request(rig, template) is not request
    assert legacy._window(rig, template) is not window


@pytest.mark.parametrize("budgets", (dict(max_bytes=0), dict(max_entries=0), dict(max_bytes=100)))
def test_score_preparation_keeps_existing_zero_and_small_cache_budgets(api, budgets):
    rig = legacy._rig(api, **budgets)
    _enable_score(rig)
    template = _template(rig)
    assert _template(rig) is not template
    request = legacy._request(rig, template)
    assert legacy._request(rig, template) is not request
    window = legacy._window(rig, template)
    assert legacy._window(rig, template) is not window
    assert window.model_bytes == template.model_bytes
    assert rig.cache.diagnostics["entry_count"] == 0
    assert rig.cache.diagnostics["resident_bytes"] == 0
