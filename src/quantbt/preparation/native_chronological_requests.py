"""Immutable chronological V2 builders for the existing preparation cache.

Only ingress and immutable handles live here. Native FullSession remains the
account authority; no runner or execution state is prepared or cached.
"""

from __future__ import annotations

from collections.abc import Mapping
from numbers import Integral, Real
from typing import Any

import numpy as np


_TEMPLATE_SCHEMA = "native-chronological-template-cache-v2"
_WINDOW_SCHEMA = "native-chronological-template-window-cache-v2"
_REQUEST_SCHEMA = "native-chronological-request-cache-v2"
_WORKLOAD = "chronological_command_tape_v2"
_PUBLIC_SCORE_SCHEMA = "public-event-scalar-score-v1"


def _native(cache: Any) -> tuple[Any, str]:
    # The cache loads and checks the legacy ABI first, even for V2 reuse.
    native = cache._native()

    from ..core.generated_chronology_contracts import CHRONOLOGY_BUNDLE_FINGERPRINT

    capabilities = getattr(native, "capabilities", None)
    capabilities = capabilities() if callable(capabilities) else None
    if not isinstance(capabilities, Mapping) or capabilities.get(
        "native_event_chronological_request_v2"
    ) is not True:
        raise RuntimeError("installed quantbt-native lacks native_event_chronological_request_v2")
    descriptor = getattr(native, "chronological_request_descriptor_v2", None)
    descriptor = descriptor() if callable(descriptor) else None
    expected = {
        "schema": "quantbt.native_event.chronological_request_descriptor.v2",
        "request_schema": "native-chronological-request-v2",
        "output_schema": "quantbt.native_event.chronological_output.v2",
        "bundle_fingerprint": CHRONOLOGY_BUNDLE_FINGERPRINT,
        "expiry_unit": "UTC_nanoseconds_i64_with_presence_mask",
        "workloads": ("static_command_tape",),
        "account_authority": "FullSession",
        "legacy_registry_unchanged": True,
    }
    if not isinstance(descriptor, Mapping):
        raise RuntimeError("installed quantbt-native lacks chronological request V2 descriptor")
    for name, value in expected.items():
        actual = descriptor.get(name)
        if type(actual) is not type(value) or actual != value:
            raise RuntimeError(f"installed quantbt-native chronological descriptor mismatch: {name}")
    for name, method in (
        ("NativeChronologicalTemplateCoreV2", "from_prepared"),
        ("NativeChronologicalTemplateCoreV2", "window"),
        ("NativeChronologicalRequestCoreV2", "from_template_command_tape"),
    ):
        core_type = getattr(native, name, None)
        if not isinstance(core_type, type) or not callable(getattr(core_type, method, None)):
            raise RuntimeError(f"installed quantbt-native lacks {name}.{method}")
    return native, CHRONOLOGY_BUNDLE_FINGERPRINT


def _integer(value: object, *, name: str, maximum: int) -> int:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Integral):
        raise ValueError(f"{name} must be a nonboolean integer")
    result = int(value)
    if not 0 <= result <= maximum:
        raise ValueError(f"{name} is outside the supported range")
    return result


def _public_score_support(native: Any) -> None:
    capabilities = native.capabilities()
    if not isinstance(capabilities, Mapping) or capabilities.get(
        "native_event_public_scalar_score_v1"
    ) is not True:
        raise RuntimeError("installed quantbt-native lacks native_event_public_scalar_score_v1")
    descriptor = native.chronological_request_descriptor_v2()
    if not isinstance(descriptor, Mapping) or (
        type(descriptor.get("public_score_schema")) is not str
        or descriptor["public_score_schema"] != _PUBLIC_SCORE_SCHEMA
    ):
        raise RuntimeError("installed quantbt-native chronological descriptor mismatch: public_score_schema")


def _public_score(core: Any) -> tuple[str, dict[str, Any]] | None:
    fingerprint = getattr(core, "public_score_fingerprint", None)
    policy = getattr(core, "public_score_policy", None)
    if fingerprint is None and policy is None:
        # Older V2 wheels have neither getter and remain valid when disabled.
        return None
    if (
        not isinstance(fingerprint, str) or len(fingerprint) != 64
        or any(value not in "0123456789abcdef" for value in fingerprint)
        or not isinstance(policy, dict)
        or set(policy) != {
            "schema", "policy_fingerprint", "trading_days", "bar_annualization",
            "elapsed_days", "first_ns", "last_ns", "bars",
        }
        or policy["schema"] != _PUBLIC_SCORE_SCHEMA
        or policy["policy_fingerprint"] != fingerprint
    ):
        raise ValueError("chronological public score fingerprint/policy does not match native owner")
    days = _integer(policy["trading_days"], name="public score trading_days", maximum=2**63 - 1)
    bars = _integer(policy["bars"], name="public score bars", maximum=int(np.iinfo(np.uintp).max))
    first, last = policy["first_ns"], policy["last_ns"]
    if (
        days == 0 or bars == 0
        or any(isinstance(value, (bool, np.bool_)) or not isinstance(value, Integral)
               for value in (first, last))
    ):
        raise ValueError("chronological public score policy has invalid clocks/convention")
    first, last = int(first), int(last)
    if (
        not -(2**63) < first <= last <= 2**63 - 1
        or last - first > 2**63 - 1
        or (bars == 1) != (first == last)
    ):
        raise ValueError("chronological public score policy has invalid clocks/convention")
    _account_number(policy["bar_annualization"], name="public score bar_annualization", positive=True)
    _account_number(policy["elapsed_days"], name="public score elapsed_days")
    return fingerprint, dict(policy)


def _match_public_score(score: Any, *, trading_days: int | None, bars: int) -> None:
    if trading_days is None:
        valid = score is None
    else:
        valid = score is not None and (
            score[1]["trading_days"] == trading_days and score[1]["bars"] == bars
        )
    if not valid:
        raise ValueError("chronological public score policy does not match requested template")


def _public_score_key(key: tuple[str, ...], score: Any) -> tuple[str, ...]:
    from .native_execution import _digest

    if score is None:
        return key
    return (*key, _PUBLIC_SCORE_SCHEMA, score[0], _digest(_PUBLIC_SCORE_SCHEMA, score[1]))


def _window_public_score(core: Any, parent_score: Any, *, start: int, end: int) -> None:
    score = _public_score(core)
    days = None if parent_score is None else parent_score[1]["trading_days"]
    _match_public_score(score, trading_days=days, bars=end - start)
    if score is not None:
        policy, parent = score[1], parent_score[1]
        if (
            not parent["first_ns"] <= policy["first_ns"] <= policy["last_ns"] <= parent["last_ns"]
            or (policy["first_ns"] == parent["first_ns"]) != (start == 0)
            or (policy["last_ns"] == parent["last_ns"]) != (end == parent["bars"])
        ):
            raise ValueError("chronological public score window policy does not match local view")


def _boolean(value: object, *, name: str) -> bool:
    if not isinstance(value, (bool, np.bool_)):
        raise ValueError(f"{name} must be boolean")
    return bool(value)


def _account_number(value: object, *, name: str, positive: bool = False) -> float:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, Real):
        raise ValueError(f"{name} must be a finite nonboolean number")
    try:
        result = float(value)
    except (OverflowError, ValueError) as error:
        raise ValueError(f"{name} must be finite") from error
    if not np.isfinite(result) or (result <= 0 if positive else result < 0):
        domain = "positive" if positive else "nonnegative"
        raise ValueError(f"{name} must be finite and {domain}")
    return result


def _array(value: object, *, name: str, dtype: np.dtype, ndim: int):
    from .native_execution import _normalise_array

    raw = np.asarray(value)
    if dtype.kind in "ib":
        if raw.dtype != dtype:
            raise ValueError(f"{name} must have exact dtype {dtype}")
        if not isinstance(value, np.ndarray):
            # NumPy inference must not hide mixed Python bool/float integers.
            items = np.asarray(value, dtype=object).flat
            valid = (
                all(isinstance(item, (bool, np.bool_)) for item in items)
                if dtype.kind == "b"
                else all(
                    isinstance(item, Integral) and not isinstance(item, (bool, np.bool_))
                    for item in items
                )
            )
            if not valid:
                raise ValueError(f"{name} must have exact dtype {dtype} without coercion")
    elif raw.dtype.kind not in "iuf":
        raise ValueError(f"{name} must contain real numeric values")
    elif not isinstance(value, np.ndarray) and any(
        isinstance(item, (bool, np.bool_)) for item in np.asarray(value, dtype=object).flat
    ):
        raise ValueError(f"{name} must contain real nonboolean numeric values")
    result = _normalise_array(value, dtype=dtype, ndim=ndim, name=name)
    if dtype.kind == "f" and not np.isfinite(result[0]).all():
        raise ValueError(f"{name} must contain only finite values")
    return result


def _market(market: Any, native: Any) -> None:
    from .native_execution import NativePreparedMarket

    if not isinstance(market, NativePreparedMarket) or not isinstance(
        market.core, native.FullPreparedMarketCore
    ):
        raise ValueError("chronological market must be a NativePreparedMarket")
    if (
        not isinstance(market.signature, str) or not market.signature
        or len(market.symbols) != market.core.symbols
        or len(set(market.symbols)) != len(market.symbols)
    ):
        raise ValueError("chronological market header does not match its native owner")


def _template(template: Any, native: Any) -> None:
    from .native_execution import NativePreparedTemplate

    if not isinstance(template, NativePreparedTemplate) or not isinstance(
        template.core, native.NativeChronologicalTemplateCoreV2
    ):
        raise ValueError("chronological template must own a native V2 template")
    _market(template.market, native)
    if (
        not template.signature
        or template.signature != template.core.fingerprint
        or template.core.symbols != len(template.market.symbols)
    ):
        raise ValueError("chronological template fingerprint/header does not match native owner")


def prepare_chronological_template(
    cache: Any,
    market: Any,
    *,
    opening_ns: object,
    path: str,
    minimum_notionals: object,
    contract_sizes: object,
    leverages: object,
    fee_rates: object,
    initial_capital: float,
    maintenance_ratio: float,
    slippage_rate: float,
    use_funding: bool,
    public_score_trading_days: int | None = None,
):
    """Prepare/reuse V2 economics/clocks with an optional native scalar policy."""

    from .native_execution import NativePreparedTemplate, _PREPARATION_SCHEMA, _digest

    with cache._lock:
        native, bundle = _native(cache)
        days = None
        if public_score_trading_days is not None:
            days = _integer(
                public_score_trading_days, name="public_score_trading_days", maximum=2**63 - 1,
            )
            if days == 0:
                raise ValueError("public_score_trading_days must be positive")
            _public_score_support(native)
        _market(market, native)
        if not isinstance(path, str) or path not in ("OHLC", "OLHC"):
            raise ValueError("chronological path must be exactly OHLC or OLHC")
        opening, copies, copied_bytes = _array(
            opening_ns, dtype=np.dtype(np.int64), ndim=1, name="opening_ns"
        )
        if opening.shape != (market.core.bars,):
            raise ValueError("opening_ns length must match prepared market bars")
        if np.any(opening[1:] <= opening[:-1]):
            raise ValueError("opening_ns must be strictly increasing")
        arrays = []
        for name, value, positive in (
            ("minimum_notionals", minimum_notionals, False),
            ("contract_sizes", contract_sizes, True),
            ("leverages", leverages, True),
            ("fee_rates", fee_rates, False),
        ):
            array, count, byte_count = _array(
                value, dtype=np.dtype(np.float64), ndim=1, name=name
            )
            if array.shape != (len(market.symbols),):
                raise ValueError(f"{name} length must match prepared market symbols")
            if np.any(array <= 0 if positive else array < 0):
                raise ValueError(f"{name} is outside the supported domain")
            arrays.append(array)
            copies += count
            copied_bytes += byte_count
        capital = _account_number(initial_capital, name="initial_capital", positive=True)
        maintenance = _account_number(maintenance_ratio, name="maintenance_ratio")
        slippage = _account_number(slippage_rate, name="slippage_rate")
        if slippage >= 1:
            raise ValueError("slippage_rate must be less than 1")
        funding = _boolean(use_funding, name="use_funding")
        signature = _digest(
            _TEMPLATE_SCHEMA, _PREPARATION_SCHEMA, bundle, market.signature,
            opening, path, *arrays, (capital, maintenance, slippage, funding),
        )
        key = (_TEMPLATE_SCHEMA, signature)
        if days is not None:
            # The base digest already binds every market, clock and economic input.
            key += (_PUBLIC_SCORE_SCHEMA, str(days))
        cached = cache._template_cache.get(key)
        if cached is not None:
            _template(cached, native)
            _match_public_score(_public_score(cached.core), trading_days=days, bars=market.core.bars)
            if cached.market.core is market.core and cached.market.symbols == market.symbols:
                return cached
        score_options = {} if days is None else {"public_score_trading_days": days}
        core = native.NativeChronologicalTemplateCoreV2.from_prepared(
            market.core, opening, path, *arrays, capital, maintenance, slippage, funding, bundle,
            **score_options,
        )
        _match_public_score(_public_score(core), trading_days=days, bars=market.core.bars)
        record = NativePreparedTemplate(
            core=core,
            market=market,
            signature=str(core.fingerprint),
            model_bytes=int(opening.nbytes + sum(array.nbytes for array in arrays)),
        )
        cache._template_cache.put(key, record, size_bytes=record.model_bytes)
        cache._ingress_copy_count += copies
        cache._ingress_copied_bytes += copied_bytes
        return record


def prepare_chronological_window(cache: Any, template: Any, *, start: int, end: int):
    """Prepare/reuse a local V2 view retaining the full immutable clock owner."""

    from .native_execution import NativePreparedTemplate, _PREPARATION_SCHEMA, _digest

    with cache._lock:
        native, bundle = _native(cache)
        _template(template, native)
        score = _public_score(template.core)
        if score is not None:
            _match_public_score(score, trading_days=score[1]["trading_days"], bars=template.core.bars)
            _public_score_support(native)
        maximum = int(np.iinfo(np.uintp).max)
        start = _integer(start, name="start", maximum=maximum)
        end = _integer(end, name="end", maximum=maximum)
        if start >= end or end > template.core.bars:
            raise ValueError("chronological template window is outside prepared view")
        key = (_WINDOW_SCHEMA, _digest(
            _WINDOW_SCHEMA, _PREPARATION_SCHEMA, bundle, template.market.signature,
            template.signature, (start, end),
        ))
        key = _public_score_key(key, score)
        cached = cache._template_cache.get(key)
        if cached is not None:
            _template(cached, native)
            _window_public_score(cached.core, score, start=start, end=end)
            if cached.market.core is template.market.core:
                return cached
        core = template.core.window(start, end)
        _window_public_score(core, score, start=start, end=end)
        record = NativePreparedTemplate(
            core=core,
            market=template.market,
            signature=str(core.fingerprint),
            # A view retains full opening/minima/instrument storage after eviction.
            model_bytes=template.model_bytes,
        )
        cache._template_cache.put(key, record, size_bytes=record.model_bytes)
        return record


def prepare_chronological_command_request(
    cache: Any,
    template: Any,
    *,
    command_ptr: object,
    command_codes: object,
    command_values: object,
    expiry_ns: object,
    expiry_present: object,
    output_profile: int = 0,
    detail_row_limit: int | None = None,
    reuse_request: bool = True,
    native_order_ambiguity_capture_limit: int | None = None,
    cancel_creator_scope=None,
):
    """Prepare exact UTC commands, optionally bypassing only Python L4 reuse."""

    from ..core.order_ambiguity import validate_native_order_ambiguity_limit

    validate_native_order_ambiguity_limit(native_order_ambiguity_capture_limit)
    if native_order_ambiguity_capture_limit is not None:
        raise NotImplementedError(
            "native order ambiguity capture is not bridged for general typed chronological requests; "
            "use the public chronological command or callback route"
        )
    from .native_execution import (
        NativePreparedRequest,
        NativePreparedTemplate,
        _PREPARATION_SCHEMA,
        _digest,
    )

    with cache._lock:
        native, bundle = _native(cache)
        _template(template, native)
        from .native_cancel_scope import validate_scope, scope_schema
        cancel_creator_scope = validate_scope(native, cancel_creator_scope)
        score = _public_score(template.core)
        if score is not None:
            _match_public_score(score, trading_days=score[1]["trading_days"], bars=template.core.bars)
            _public_score_support(native)
        profile = _integer(output_profile, name="output_profile", maximum=2)
        limit = None
        if detail_row_limit is not None:
            limit = _integer(
                detail_row_limit, name="detail_row_limit", maximum=int(np.iinfo(np.uintp).max)
            )
            if profile != 2:
                raise ValueError("chronological detail_row_limit requires audit profile")
        reuse = _boolean(reuse_request, name="reuse_request")
        arrays = []
        copies = 0
        copied_bytes = 0
        for name, value, dtype, ndim in (
            ("command_ptr", command_ptr, np.dtype(np.int64), 1),
            ("command_codes", command_codes, np.dtype(np.int64), 2),
            ("command_values", command_values, np.dtype(np.float64), 2),
            ("expiry_ns", expiry_ns, np.dtype(np.int64), 1),
            ("expiry_present", expiry_present, np.dtype(np.bool_), 1),
        ):
            array, count, byte_count = _array(value, dtype=dtype, ndim=ndim, name=name)
            arrays.append(array)
            copies += count
            copied_bytes += byte_count
        ptr, codes, values, expiry, present = arrays
        count = codes.shape[0]
        if (
            ptr.shape != (template.core.bars + 1,)
            or codes.shape != (count, 16)
            or values.shape != (count, 3)
            or expiry.shape != (count,)
            or present.shape != (count,)
        ):
            raise ValueError("chronological command matrix/expiry shapes disagree with template")
        if (
            ptr[0] != 0 or ptr[-1] != count or np.any(ptr < 0)
            or np.any(ptr[1:] < ptr[:-1]) or ptr[1] != 0
        ):
            raise ValueError("chronological command_ptr must partition commands with empty bar zero")
        if np.any(codes[:, 12] < 0) or np.any(codes[:, 12] > np.iinfo(np.uint32).max):
            raise ValueError("chronological source command index must fit u32 without coercion")
        if np.any(expiry[~present] != 0):
            expiry = expiry.copy()
            expiry[~present] = 0
            arrays[3] = expiry
            copies += 1
            copied_bytes += int(expiry.nbytes)
        key = None
        if reuse:
            key = (_REQUEST_SCHEMA, _digest(
                _REQUEST_SCHEMA, _PREPARATION_SCHEMA, bundle, template.market.signature,
                template.signature, _WORKLOAD, *arrays, (profile, limit),
            ))
            key = _public_score_key(key, score)
            if cancel_creator_scope is not None:
                key += (scope_schema(cancel_creator_scope), cancel_creator_scope.fingerprint)
        if key is not None:
            cached = cache._request_cache.get(key)
            if cached is not None:
                if (
                    not isinstance(cached, NativePreparedRequest)
                    or not isinstance(cached.core, native.NativeChronologicalRequestCoreV2)
                    or cached.signature != cached.core.fingerprint
                    or cached.workload != _WORKLOAD
                    or not isinstance(cached.template, NativePreparedTemplate)
                ):
                    raise ValueError("chronological request fingerprint/header does not match native owner")
                _template(cached.template, native)
                if _public_score(cached.core) != score or _public_score(cached.template.core) != score:
                    raise ValueError("chronological public score request policy does not match template")
                if cached.market_signature != cached.template.market.signature:
                    raise ValueError("chronological request fingerprint/header does not match native owner")
                if getattr(cached.core, "cancel_creator_scope_schema", None) != scope_schema(cancel_creator_scope):
                    raise ValueError("chronological cached cancel scope identity does not match requested policy")
                if (
                    cached.template.core is template.core
                    and cached.template.market.core is template.market.core
                    and cached.market_signature == template.market.signature
                ):
                    return cached
        core = native.NativeChronologicalRequestCoreV2.from_template_command_tape(
            template.core, ptr, codes, values, expiry, present,
            output_profile=profile, detail_row_limit=limit,
            **({} if cancel_creator_scope is None else {
                "cancel_scope_" + name: value for name, value in cancel_creator_scope.as_native().items()}),
        )
        if getattr(core, "cancel_creator_scope_schema", None) != scope_schema(cancel_creator_scope):
            raise ValueError("chronological native cancel scope identity does not match requested policy")
        if _public_score(core) != score:
            raise ValueError("chronological public score request policy does not match template")
        record = NativePreparedRequest(
            core=core,
            template=template,
            signature=str(core.fingerprint),
            workload=_WORKLOAD,
            request_bytes=int(sum(array.nbytes for array in arrays) + (0 if cancel_creator_scope is None
                else sum(array.nbytes for array in cancel_creator_scope.as_native().values()))),
            market_signature=template.market.signature,
        )
        if key is not None:
            cache._request_cache.put(key, record, size_bytes=record.request_bytes)
        cache._ingress_copy_count += copies
        cache._ingress_copied_bytes += copied_bytes
        return record


__all__ = [
    "prepare_chronological_template",
    "prepare_chronological_window",
    "prepare_chronological_command_request",
]
