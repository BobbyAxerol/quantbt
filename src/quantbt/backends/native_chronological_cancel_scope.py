"""Capability-gated source predicates for the existing chronological owner."""
from __future__ import annotations

from ..preparation.native_cancel_scope import require_scope_support, validate_scope


def scope_kwargs(scope, native):
    if scope is None:
        return {}
    validate_scope(native, scope)
    return {"cancel_scope_" + name: value for name, value in scope.as_native().items()}


def scope_bytes(scope):
    return 0 if scope is None else sum(value.nbytes for value in scope.as_native().values())
