"""Continue lower-retention matrix without replaying two saved family accounts."""
from dataclasses import replace
from hashlib import sha256
import json
from types import SimpleNamespace

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_observations import FinancialObservationHistory
from quantbt.contracts._shared import canonical_json
from tools.q121_runtime import final164_units as u,final164_units_trace as trace
from tools.q121_runtime.final164 import control as c
from tools.q121_runtime.pilot164.packet import read_packet


@pytest.mark.parametrize("retention,profile",[("audit","audit"),("score","optimize"),("compact","research")])
def test_generic_native_currency_profile_is_not_a_retention_name(retention,profile):
    endpoint=QuantBTEndpoint.event_driven(profile=profile,backend="rust",input_mode="strategy",
        accounting_backend="native_currency_v1")
    assert endpoint.config.report_level == retention


def _saved_score_digest(request):
    """Packets 117 and 118 predate the optional business response plan."""
    data = json.loads(canonical_json(request))
    if data["order_bundle"].pop("business_response_plan", None) is not None:
        raise ValueError("saved score request cannot carry a business response plan")
    return sha256(canonical_json(data).encode()).hexdigest()


def _archive_surface(current, saved, extensions):
    """Require every archived field and reject unreviewed additions."""
    names = {name for name in dir(current) if not name.startswith("_")}
    archived = set(vars(saved))
    assert names == archived | extensions
    assert archived.isdisjoint(extensions)
    return SimpleNamespace(**{name: getattr(current, name) for name in archived})


def _weekly_score_trace(pilot, arm, saved):
    # Compare only the score contract visible to both recorded family arms.
    assert arm.request.retention == "score"
    assert arm.request.order_bundle.business_response_plan is None
    endpoint = QuantBTEndpoint.event_driven(
        profile="optimize", input_mode="strategy", backend="rust", accounting_backend="native_currency_v1"
    )
    result = endpoint.simulate(financial_request=arm.request, strategy=trace.RecordedPolicy(pilot.new_strategy()))
    assert result.metadata.get("family_schema") is None
    native = result.native
    assert native.bar_controller is None and native.carry_trace_rows_v1 == 0
    assert native.position_sides.size == native.fx_validity_ids.size == native.fx_validity_metadata.size == 0
    methods = {
        "financial_action_receipt_frontier_v1", "financial_actual_clock_metadata_v2",
        "financial_actual_clock_page_v2", "financial_audit_metadata_v1", "financial_audit_page_v1",
        "financial_funding_fixing_anchors_v1", "financial_imported_correction_handoff_v1",
        "financial_imported_funding_handoff_v1", "financial_imported_product_lifecycle_v1",
        "financial_revised_audit_metadata_v1", "financial_revised_audit_page_v1",
        "financial_stream_metadata_v2", "financial_terminal_correction_orders_v1",
        "financial_terminal_order_feedback_v1", "financial_working_order_handoff_v1",
        "modeled_bar_funding_episodes_v1", "modeled_bar_path_fills_v1",
    }
    assert all(callable(getattr(native, name)) for name in methods)
    visible = _archive_surface(native, saved, methods | {
        "actual_work", "bar_controller", "carry_trace_rows_v1", "position_sides",
        "fx_validity_ids", "fx_validity_metadata", "fx_validity_schema",
    })
    order = native.order_execution
    assert order.business_responses is None and order.report_frontiers is None
    assert callable(order.close_all_states)
    visible.order_execution = _archive_surface(
        order, saved.order_execution, {"business_responses", "report_frontiers", "close_all_states"}
    )
    return trace.capture(SimpleNamespace(native=visible, observation_history=result.observation_history), arm)


def test_score_remaining_generic_matches_saved_family_visible_economics():
    row,=[r for r in u.RUNNABLE_PROFILES if r.profile == "weekly_score"]
    pilot=u.reconstruct(row)
    selected=u.arms(pilot)
    expected=[]
    for index,arm in zip((117,118),selected[:2],strict=True):
        intent=json.loads((c.LANE/"native-session-intents"/(str(index).zfill(3)+".json")).read_text())
        assert intent["binding"]["entry_sha256"] == "de5ca47ebe7fb0a516760c804d33f3d186f64f47c219cc27d7610989574a827e"
        assert intent["binding"]["request_sha256"] == _saved_score_digest(arm.request)
        result=read_packet(c.ROOT/intent["output"],store_root=c.LANE/"blobs",binding=intent["binding"])
        assert result.metadata["family_spec_digest"] == arm.spec.fingerprint
        risk=result.native.risk_summary
        result.native.risk_summary=lambda risk=risk:risk
        h=result.observation_history
        result.observation_history=FinancialObservationHistory(buffers=h.buffers,header=h.header)
        expected.append(trace.capture(result,arm))
    trace.compare_trace(expected[0],expected[1],"saved-score-family-rename")
    actual = _weekly_score_trace(pilot, selected[2], result.native)
    # The lower-retention certificate covers retained visible outputs only.
    # Original baseline/rename callback parity passed before the factory error;
    # their transient contexts are not recreated from a terminal packet.
    assert actual["decisions"] == ()
    trace.compare_trace(expected[0],actual,"score-visible-only-generic-continuation")


def test_saved_score_identity_rejects_response_plans_and_preserves_the_clock():
    from quantbt.core.order_business import OrderBusinessResponsePlan
    from tests.test_mac_p09_native_reference import request

    original = request().financial
    orders = replace(original.order_bundle, business_response_plan=OrderBusinessResponsePlan(responses=()))
    with pytest.raises(ValueError, match="cannot carry a business response plan"):
        _saved_score_digest(replace(original, order_bundle=orders))
    assert _saved_score_digest(original) != _saved_score_digest(replace(original, as_of=original.as_of + 1))


@pytest.mark.parametrize("fields", [{"new": 1}, {"saved": 1, "new": 1, "unexpected": 1}])
def test_saved_score_surface_rejects_missing_or_unknown_fields(fields):
    with pytest.raises(AssertionError):
        _archive_surface(SimpleNamespace(**fields), SimpleNamespace(saved=1), {"new"})
