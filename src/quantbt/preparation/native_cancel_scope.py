"""Opt-in scope capability checks without creating a native account."""
from collections.abc import Mapping

from ..core.chronological_cancel_scope import CancelCreatorScopeV1, CANCEL_CREATOR_SCOPE_SCHEMA

SCOPE_CAPABILITY = "native_event_cancel_creator_scope_v1"


def require_scope_support(native):
    capabilities = native.capabilities()
    request = getattr(native, "NativeChronologicalRequestCoreV2", None)
    if (not isinstance(capabilities, Mapping) or capabilities.get(SCOPE_CAPABILITY) is not True
            or not callable(getattr(request, "with_cancel_creator_scopes_v1", None))):
        raise NotImplementedError(
            "chronological Rust CANCEL_ALL scopes require native_event_cancel_creator_scope_v1")


def validate_scope(native, scope):
    if scope is not None:
        if not isinstance(scope, CancelCreatorScopeV1):
            raise TypeError("chronological cancel scope must be CancelCreatorScopeV1")
        require_scope_support(native)
    return scope


def scope_schema(scope):
    return None if scope is None else CANCEL_CREATOR_SCOPE_SCHEMA
