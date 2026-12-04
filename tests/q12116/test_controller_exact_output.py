"""Source composition and authored positive/negative wire proof, never execution."""
from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime.controller_controls import pilot_roster
from tools.q121_runtime.controller_exact_output import normal_layout,certificate,manifest_upper
from tools.q121_runtime.controller_output_golden import result
from tools.q121_runtime.controller_controls_oracle import audit_money
from tools.q121_runtime.limited165.wire_capture import CapturePlan,ClosedCapture
from tools.q121_runtime.limited165.wire_schema import Layout,wire_bounds
from tools.q121_runtime.limited165 import packets


def authored_root():
    value=result()
    value.native.risk_summary=lambda:None
    root=dict(native=value.native,metadata=dict(value.metadata),
        observation_history=NS(buffers=dict(value.observation_history.buffers),header=dict(value.observation_history.header)),
        exception=None,capture_errors=[])
    return value,root


def scalar_validator():
    # The empty historical plan owns no native traversal. Only its value checker
    # is reused on a supplied current layout, in synthetic-test mode.
    return ClosedCapture(CapturePlan(Layout("null"),Layout("null"),header_mode="indent2_v1"),
        proof_kind="synthetic_test")


@pytest.mark.parametrize("case_id",[f"B{i:02d}" for i in range(1,12)])
def test_all_normal_source_domains_fit_but_do_not_promote_errors(case_id):
    request=pilot_roster()[case_id]
    cert=certificate(case_id,request)
    assert cert["normal_source_bound"] and cert["normal_wire"]["header_bytes"]<=256*1024
    assert cert["normal_wire"]["array_count"]<=256
    assert cert["proof"]["history"]["issues_per_snapshot_upper"]==0
    assert not cert["complete_output_bound"] and not cert["native_execution_authorized"]
    assert not cert["actual_native_overflow_observed"] and cert["error_certificate"]["status"]=="HELD"


def test_authored_whole_tree_matches_money_and_full_wire_upper():
    request=pilot_roster()["B01"]
    layout,proof=normal_layout("B01",request)
    value,root=authored_root()
    validator=scalar_validator()
    validator.value(layout,root)
    payloads,specs,_,complete=packets._encode(value,None)
    limits=wire_bounds(layout,header_mode="indent2_v1")
    assert complete and len(specs)<=limits["array_count"]
    assert len(payloads["header"])<=limits["header_bytes"]
    assert len(payloads["arrays"])<=limits["archive_bytes"]
    assert audit_money("paid_open",value.native)["nav"]==20019.96
    assert value.observation_history.complete is False
    assert proof["execution_completed"] is False


def test_current_field_or_shape_addition_cannot_fit_by_omission():
    layout,_=normal_layout("B01",pilot_roster()["B01"])
    _,root=authored_root()
    root["native"].unregistered_field=1
    with pytest.raises(ValueError,match="roster changed"):
        scalar_validator().value(layout,root)
    del root["native"].unregistered_field
    root["native"].position_lots=np.zeros(3,dtype=np.int64)
    with pytest.raises(ValueError,match="upper shape"):
        scalar_validator().value(layout,root)


def test_manifest_scope_is_fixed_provenance_and_binding_not_caller_metadata():
    _,proof=normal_layout("B01",pilot_roster()["B01"])
    bound=manifest_upper("B01",proof["request_sha256"],163)
    assert bound["fits"] and bound["header_bytes"]<=256*1024
    assert bound["provenance"]["kind"]=="actual_native"
    assert "ARBITRARY" in bound["scope"]
    with pytest.raises(ValueError,match="provenance"):
        manifest_upper("other",proof["request_sha256"],163)
