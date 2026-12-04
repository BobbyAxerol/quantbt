"""Opt-in primary-owner capture, not inferred fills or an execution route."""
from collections.abc import Mapping

from ..core.order_ambiguity import validate_native_order_ambiguity_limit
from .native_order_ambiguity import NativeOrderAmbiguityV1, native_history_from_snapshot
from .order_ambiguity_projection import unavailable_history


def require_native_capture(module, capabilities, *, limit, typed=False, windowed=False):
    if validate_native_order_ambiguity_limit(limit) is None:
        return
    required = ["native_event_order_ambiguity_history_v1"]
    if typed:
        required.append("native_event_typed_order_ambiguity_v1")
        surfaces = (("NativeExecutionRequestCore", "with_order_ambiguity_capture_v1"),
            ("NativeExecutionRunnerCore", "order_ambiguity_snapshot_v1"))
    else:
        method = "set_order_ambiguity_capture_window_v1" if windowed else "set_order_ambiguity_capture_v1"
        surfaces = (("FullReactiveSessionCore", method),
            ("FullReactiveSessionCore", "order_ambiguity_snapshot_v1"))
        if windowed:
            required.append("native_event_order_ambiguity_window_v1")
    if not isinstance(capabilities, Mapping) or any(capabilities.get(name) is not True for name in required) or any(
        not callable(getattr(getattr(module, cls, None), method, None)) for cls, method in surfaces
    ):
        raise NotImplementedError("requested native ambiguity capture requires its exact route capabilities and owner methods")


def configure_native_capture(owner, *, limit, start, end, total_bars):
    if validate_native_order_ambiguity_limit(limit) is None:
        return
    if (any(type(v) is not int for v in (start, end, total_bars))
            or not 0 <= start < end <= total_bars):
        raise ValueError("native ambiguity capture requires its exact declared market window")
    if start == 0 and end == total_bars:
        owner.set_order_ambiguity_capture_v1(limit)
    else:
        owner.set_order_ambiguity_capture_window_v1(limit, start, end)


def capture_after_run(owner, *, limit, aliases, start, end, output=None, committed_end=None):
    if validate_native_order_ambiguity_limit(limit) is None:
        return None
    raw = None
    try:
        raw = owner.order_ambiguity_snapshot_v1()
        value = native_history_from_snapshot(raw, order_ids=aliases, capability=True)
        if value is None:
            raise ValueError("requested native ambiguity capture returned no primary snapshot")
        validate_capture_binding(value, limit=limit, aliases=aliases, start=start, end=end,
            committed_end=committed_end)
        return value
    except BaseException as error:
        error.quantbt_committed_native_output = output
        error.quantbt_native_ambiguity_snapshot = raw
        error.quantbt_native_ambiguity_owner = owner
        raise


def validate_capture_binding(value, *, limit, aliases, start, end, committed_end=None):
    validate_native_order_ambiguity_limit(limit)
    if (type(value) is not NativeOrderAmbiguityV1 or value.capture_limit != limit
            or type(start) is not int or type(end) is not int
            or not 0 <= start < end or not isinstance(aliases, Mapping)
            or value.history.start_bar != start or value.source_end_bar != end
            or not start <= value.history.end_bar <= end):
        raise ValueError("native ambiguity snapshot differs from its requested owner/window/limit")
    if committed_end is not None and (type(committed_end) is not int
            or not start <= committed_end <= end or value.history.end_bar != committed_end):
        raise ValueError("native ambiguity snapshot differs from the actual committed owner prefix")
    for raw_id, record in zip(value.native_order_ids, value.history.records, strict=True):
        if raw_id >= 0 and (raw_id not in aliases or aliases[raw_id] != record.order_id):
            raise ValueError("native ambiguity snapshot differs from the primary source ID mapping")


def project_native_capture(value, *, aliases, start, end, omitted):
    if value is None:
        return unavailable_history(start, end, omitted=omitted).metadata()
    validate_capture_binding(value, limit=value.capture_limit, aliases=aliases, start=start, end=end)
    return value.metadata()
