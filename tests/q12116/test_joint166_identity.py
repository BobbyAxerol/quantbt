"""Exact canonical JSON parity; no account/native/runtime execution."""
from dataclasses import asdict, dataclass, field
import hashlib
import json

import pytest

from tools.q121_runtime.controller_controls import build_request, request_sha256
from tools.q121_runtime.joint166_identity import canonical_identity


@pytest.mark.parametrize("name", ("paid_open", "unpaid_open", "insufficient_open", "dual_touch",
                                  "partial_reversal", "residual_exit"))
def test_fixed_full_request_identity_matches_existing_copy_based_recipe(name):
    request = build_request(name)
    result = canonical_identity(request)
    raw = json.dumps(asdict(request), sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    assert result == dict(sha256=request_sha256(request), canonical_bytes=len(raw))


@dataclass
class Child:
    values: object
    schema_version: int = field(default=7, init=False)


@dataclass
class Parent:
    child: Child
    mapping: dict


def test_nested_fields_unicode_null_and_binary_floats_keep_exact_json_bytes():
    value = Parent(Child((None, True, -0., 0.30000000000000004, 2**63-1)),
                   dict(z="plain", a="\u03bb", b={"second":2, "first":1}))
    raw = json.dumps(asdict(value), sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    assert canonical_identity(value) == dict(sha256=hashlib.sha256(raw).hexdigest(), canonical_bytes=len(raw))


@pytest.mark.parametrize("value", (float("nan"), float("inf"), -float("inf"), object(), Child))
def test_unsupported_or_nonfinite_values_are_not_normalized_away(value):
    with pytest.raises((ValueError, TypeError)):
        canonical_identity(Child(value))
