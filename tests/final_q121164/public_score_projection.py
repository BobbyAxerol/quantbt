"""Current score projection for the bounded weekly-funding account."""
from types import SimpleNamespace

from quantbt import QuantBTEndpoint
from quantbt.contracts._shared import canonical_json
from tools.q121_runtime import final164_units_trace as trace
from tools.q121_runtime.final164_units_trace_fields import NATIVE_EXACT, NATIVE_LAYOUTS, ORDER_EXACT, ORDER_LAYOUTS


NATIVE_FIELDS = frozenset((
    *NATIVE_EXACT, *NATIVE_LAYOUTS, "nav", "collateral_adjusted_value", "product_risk_base_nav",
    "order_execution", "observation_history", "risk_summary",
))
NATIVE_EXTENSIONS = frozenset("""
actual_work bar_controller carry_trace_rows_v1 financial_action_receipt_frontier_v1
financial_actual_clock_metadata_v2 financial_actual_clock_page_v2 financial_audit_metadata_v1
financial_audit_page_v1 financial_imported_correction_handoff_v1 financial_imported_funding_handoff_v1
financial_imported_product_lifecycle_v1 financial_revised_audit_metadata_v1 financial_revised_audit_page_v1
financial_stream_metadata_v2 financial_terminal_correction_orders_v1 financial_terminal_order_feedback_v1
financial_working_order_handoff_v1 fx_validity_ids fx_validity_metadata fx_validity_schema
financial_funding_fixing_anchors_v1 modeled_bar_funding_episodes_v1 modeled_bar_path_fills_v1 position_sides
""".split())
ORDER_FIELDS = frozenset((
    *ORDER_EXACT, *(name for name in ORDER_LAYOUTS if not name.startswith(("known_", "received_"))),
    "array_schema", "instrument_quantum_exact", "fee_rate_exact", "packages", "algorithms", "liquidity",
))
ORDER_EXTENSIONS = frozenset(("business_responses", "report_frontiers", "close_all_states"))


def _view(value, shared, extensions):
    actual_fields = {name for name in dir(value) if not name.startswith("_")}
    assert actual_fields == shared | extensions, (
        sorted(actual_fields - shared - extensions), sorted((shared | extensions) - actual_fields)
    )
    return SimpleNamespace(**{name: getattr(value, name) for name in sorted(shared)})


def capture_score(result, arm, decisions):
    """Read every earlier score field and the current FX/carry validity arrays."""
    assert arm.request.retention == "score"
    native = result.native
    order = native.order_execution
    assert native.bar_controller is None and native.modeled_bar_path_fills_v1() is None
    assert native.financial_funding_fixing_anchors_v1() is None
    assert native.modeled_bar_funding_episodes_v1() is None
    assert native.position_sides.size == 0
    assert order.business_responses is None and order.report_frontiers is None
    assert order.packages is None and order.algorithms is None and order.liquidity is None
    compatible = _view(native, NATIVE_FIELDS, NATIVE_EXTENSIONS)
    compatible.order_execution = _view(order, ORDER_FIELDS, ORDER_EXTENSIONS)
    result_view = SimpleNamespace(native=compatible, observation_history=result.observation_history)
    snapshot = trace.capture(result_view, arm, decisions)
    current_validity = {
        "carry_trace_rows": native.carry_trace_rows_v1,
        "fx_ids": trace.buffer(native.fx_validity_ids),
        "fx_metadata": trace.buffer(native.fx_validity_metadata),
        "fx_schema": trace._freeze(native.fx_validity_schema),
    }
    return snapshot, current_validity


def run_score(pilot, arm, facade):
    actor = trace.RecordedPolicy(pilot.new_strategy())
    common = dict(input_mode="strategy", backend="rust", accounting_backend="native_currency_v1")
    assert arm.request.retention == "score"
    if facade == "family":
        endpoint = QuantBTEndpoint.arbitrage(arm.spec.family, arm.spec, report_level="score", **common)
    else:
        assert facade == "generic"
        endpoint = QuantBTEndpoint.event_driven(profile="optimize", **common)
    assert endpoint.config.report_level == "score"
    result = endpoint.simulate(financial_request=arm.request, strategy=actor)
    if facade == "family":
        assert result.metadata["financial_family_json"] == canonical_json(arm.spec)
        assert result.metadata["family_spec_digest"] == arm.spec.fingerprint
        assert result.metadata["family_binding_status"] == "EXECUTED_ON_SHARED_NATIVE_OWNER"
    else:
        assert result.metadata.get("family_schema") is None
    return capture_score(result, arm, actor.records)
