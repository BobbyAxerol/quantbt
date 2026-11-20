"""Prepared observer capability admission, with no mutable execution owner."""
from collections.abc import Mapping


def require_prepared_ambiguity_capture(module):
    capabilities = getattr(module, "capabilities", None)
    capabilities = capabilities() if callable(capabilities) else None
    methods = (("NativeExecutionRequestCore", "with_order_ambiguity_capture_v1"),
        ("NativeExecutionRunnerCore", "order_ambiguity_snapshot_v1"))
    if (not isinstance(capabilities, Mapping)
            or capabilities.get("native_event_order_ambiguity_history_v1") is not True
            or capabilities.get("native_event_typed_order_ambiguity_v1") is not True
            or any(not callable(getattr(getattr(module, cls, None), method, None))
                for cls, method in methods)):
        raise RuntimeError(
            "installed quantbt-native lacks native_event_typed_order_ambiguity_v1 "
            "or its ambiguity capture builder/snapshot methods"
        )
