import hashlib
import sys

import pytest

from tools.q121_runtime.packet_public import source_traceback_plan as s


def pins():
    return {name: hashlib.sha256((s.ROOT/name).read_bytes()).hexdigest() for name, _ in s.FUNCTIONS}


def test_actual_source_call_chain_has_a_finite_six_frame_domain_without_importing_it():
    proof = s.report(pins(), message_bytes=168)
    assert proof["binding"] == "SOURCE_CANONICAL_NOT_LIVE"
    assert proof["runtime_live_binding_required_before_finance"] is True
    assert proof["native_execution_authorized"] is False
    if sys.version_info[:2] != (3, 12):
        assert proof["status"] == "HOLD_TRACEBACK_BOUND"
        assert proof["unproved"] == ["CPYTHON_312_UNBOUND"]
        assert proof["traceback_bytes"] is None
    else:
        assert proof["status"] == "FINITE_BOUND_FOR_BOUND_FRAME_DOMAIN", proof
        assert proof["frame_count"] == 6
        assert proof["traceback_bytes"] < 2048


def test_changed_source_pin_cannot_be_replaced_by_a_forecast():
    source = pins()
    source[s.FUNCTIONS[0][0]] = "0"*64
    with pytest.raises(ValueError, match="source authority"):
        s.build(source)


def test_shortened_live_roster_is_rejected():
    with pytest.raises(ValueError, match="six-frame"):
        s.build(pins(), functions=())
