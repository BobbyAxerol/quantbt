"""Authored cold metadata/report witnesses; never native execution evidence."""
import builtins
from copy import deepcopy
from dataclasses import replace
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from tests.q12116.controller_source_fixtures import reviewed_controller_sources
from tools.q121_runtime import controller_controls_output as output
from tools.q121_runtime import controller_output_golden as golden
from tools.q121_runtime import controller_output_reports as reports
from tools.q121_runtime.controller_controls import build_request, pilot_roster, request_sha256
from tools.q121_runtime.limited165.actual_domains import domain
from tools.q121_runtime.limited165.wire_capture import CapturePlan, ClosedCapture
from tools.q121_runtime.limited165.wire_schema import Layout, measure
from tools.q121_runtime.limited165.wire_pretty import pretty_upper

ROOT = Path(__file__).resolve().parents[2]
REPORT_KEYS = {
    "financial_contract", "nav", "collateral_adjusted_value", "financial_status",
    "lifecycle_status", "carry_events", "carry_shortfalls", "carry_rejected",
    "outstanding", "performance_status", "financial_observations",
    "funding_entitlement_policy", "bar_controller", "orders",
}
ORDER_KEYS = {
    "schema_version", "profile_revision", "order_count", "command_count", "report_count",
    "original_fill_count", "correction_count", "rejected_command_count",
    "report_detail_status", "completion_unit_policy",
}


def capture(layout, value):
    # Plain JSON values only; the empty native plan performs no getter traversal.
    plan = CapturePlan(Layout("null"), Layout("null"), header_mode="indent2_v1")
    return ClosedCapture(plan, proof_kind="synthetic_test").value(layout, value)


def authored_layout(value):
    summary = value.summary()
    return reports.financial_report_layout(domain(summary["bar_controller"]),
        outstanding=Layout("list", maximum=4, item=Layout("str", maximum=1024)))


def forbid_native_import(monkeypatch):
    real = builtins.__import__
    def guarded(name, *args, **kwargs):
        if name == "_quantbt_native" or name.startswith("_quantbt_native."):
            raise AssertionError("native import is prohibited in cold report evidence")
        return real(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", guarded)


@pytest.fixture(scope="module")
def report_source_root(tmp_path_factory):
    return reviewed_controller_sources(ROOT, reports.SOURCE_PINS, tmp_path_factory)


def test_flat_exact_metadata_roster_for_all_eleven_fixed_envelopes(monkeypatch, report_source_root):
    forbid_native_import(monkeypatch)
    source_keys = set(reports.source_metadata_keys(report_source_root))
    for case_id, envelope in pilot_roster().items():
        values = reports.metadata_values(envelope)
        assert type(values) is dict and set(values) == source_keys, case_id
        assert values["engine_id"] == "native_currency_order_events_v1"
        assert values["order_input_mode"] == "orders" and values["callback_invocations"] == 0
        assert values["bar_controller_schema"] == 1
        assert values["financial_observation_schema"] == 1
        assert values["carry_schema"] == 1
        assert values["product_schema"] is values["risk_schema"] is None
        assert values["risk_configuration_json"] is None
        assert values["risk_execution_status"] == "COMMITTED_CARRY_PRICES_COMPLETION_ENVELOPE_V1"
        assert values["risk_observation_source"] == envelope.financial.order_bundle.risk_observation_plan.source
        assert "family_schema" not in values
        assert values["retention"] == envelope.financial.retention
        assert values["valuation_asof_ns"] == envelope.financial.as_of
        assert values["currency_units"] == tuple((i, row.quantum, row.rounding)
            for i, row in enumerate(envelope.financial.currencies))
        assert values["financial_transport_capabilities"] == envelope.handshake.required_capabilities
        assert values["financial_transport_fingerprint"] == envelope.handshake.fingerprint
        assert capture(reports.metadata_layout(envelope), values)
        assert measure(reports.metadata_layout(envelope)) is not None


def test_metadata_matches_actual_static_order_adapter_on_authored_native(monkeypatch):
    from quantbt.backends import financial_order_adapter as adapter

    forbid_native_import(monkeypatch)
    authored = golden.result("paid_open")
    envelope = build_request("paid_open")
    seen = []
    def supplied_native(request):
        assert request is envelope
        seen.append(request)
        return authored.native
    def forbidden(*args, **kwargs):
        raise AssertionError("native owner or feedback session must not run")
    monkeypatch.setattr(adapter, "run_financial_replay", supplied_native)
    monkeypatch.setattr(adapter, "native_financial_module", forbidden)
    actual = adapter.run_native_financial_orders(envelope, strategy=None,
        input_mode="orders", report_level="audit")
    assert seen == [envelope]
    assert dict(actual.metadata) == reports.metadata_values(envelope)
    assert actual.summary() == authored.summary()
    assert actual.native.risk_summary is None


def test_lowering_retains_required_risk_and_fixed_funding_contract():
    from quantbt.core.financial_transport import FinancialExecutionRequestV1

    envelope = build_request("paid_open")
    r = envelope.financial
    with pytest.raises(TypeError, match="controller requires typed initial native gross risk"):
        FinancialExecutionRequestV1(financial=replace(r,
            order_bundle=replace(r.order_bundle, initial_risk=None, risk_observation_plan=None)))
    values = reports.metadata_values(envelope)
    assert values["risk_schema"] is None
    assert values["risk_execution_status"] == "COMMITTED_CARRY_PRICES_COMPLETION_ENVELOPE_V1"
    assert values["funding_entitlement_policy"] == "declared_timely_snapshot_phase_v1"


@pytest.mark.parametrize("branch", ("product", "risk", "orders", "carry", "observations"))
def test_metadata_rejects_uncovered_request_branches(branch):
    from quantbt.core.financial_transport import FinancialExecutionRequestV1
    from quantbt.core.product_lifecycle import ProductBundle

    envelope = build_request("paid_open")
    r = envelope.financial
    updates = {
        "product": dict(product_bundle=ProductBundle(())), "risk": dict(risk_request=r.order_bundle.initial_risk),
        "orders": dict(order_bundle=None), "carry": dict(carry_bundle=None),
        "observations": dict(observation_plan=None),
    }
    if branch in {"product", "orders"}:
        error, message = (ValueError, "does not support product-managed") if branch == "product" else (
            TypeError, "requires the ordinary typed order bundle/profile")
        with pytest.raises(error, match=message):
            FinancialExecutionRequestV1(financial=replace(r, **updates[branch]))
    else:
        candidate = FinancialExecutionRequestV1(financial=replace(r, **updates[branch]))
        candidate.validate_components()
        with pytest.raises(ValueError, match="metadata route"):
            reports.metadata_values(candidate)


@pytest.mark.parametrize("branch", ("liquidity_bundle", "algorithm_bundle", "package_bundle",
                                    "business_response_plan", "recorded_reports"))
def test_metadata_rejects_optional_order_report_branches(branch):
    from quantbt.core.order_business import OrderBusinessResponsePlan
    from quantbt.core.financial_transport import FinancialExecutionRequestV1

    envelope = build_request("paid_open")
    r = envelope.financial
    message = "controller cannot mix" if branch == "business_response_plan" else (
        "order-risk observations v1 require ordinary modeled orders")
    value = OrderBusinessResponsePlan(responses=()) if branch == "business_response_plan" else (
        (object(),) if branch == "recorded_reports" else object())
    with pytest.raises(ValueError, match=message):
        b = replace(r.order_bundle, **{branch: value})
        FinancialExecutionRequestV1(financial=replace(r, order_bundle=b))


def test_whole_financial_summary_keys_and_every_active_branch(monkeypatch):
    forbid_native_import(monkeypatch)
    value = golden.result("paid_open")
    report = value.summary()
    layout = authored_layout(value)
    assert set(report) == set(dict(layout.fields)) == REPORT_KEYS
    assert set(report["orders"]) == ORDER_KEYS
    assert set(report["financial_observations"]) == {
        "schema_version", "complete", "snapshot_count", "valid_snapshot_count", "flow_return_status"}
    assert report["financial_observations"]["complete"] is False
    assert report["orders"]["report_count"] == 2
    assert report["orders"]["original_fill_count"] == 1
    assert not {"family", "risk", "risk_configuration", "product_status", "liquidity",
                "algorithms", "packages"} & set(report)
    assert capture(layout, report) == report


@pytest.mark.parametrize("field", sorted(REPORT_KEYS))
def test_every_missing_report_key_rejects(field):
    value = golden.result("paid_open")
    report = value.summary()
    del report[field]
    with pytest.raises(ValueError, match="mapping fields changed"):
        capture(authored_layout(value), report)


def test_controller_unavailable_and_retention_branches_are_not_silently_waived():
    value = golden.result("paid_open")
    value.native.bar_controller = None
    report = value.summary()
    unavailable = reports.financial_report_layout(reports.unavailable_controller_layout(),
        outstanding=Layout("list", maximum=0, item=Layout("str", maximum=1)))
    assert capture(unavailable, report) == report
    assert report["bar_controller"] == dict(status="UNAVAILABLE",
        reason="CONTROLLER_NOT_CONFIGURED_OR_EXECUTION_INCOMPLETE")
    value.native.order_execution.reports_available = False
    assert capture(unavailable, value.summary())["orders"]["report_detail_status"] == "OMITTED_BY_RETENTION"


def test_nullable_financial_valuation_and_summary_deepcopy():
    value = golden.result("paid_open")
    layout = authored_layout(value)
    value.native.nav = value.native.collateral_adjusted_value = None
    report = value.summary()
    assert capture(layout, report)["nav"] is None
    report["bar_controller"]["audit"].clear()
    assert value.native.bar_controller["audit"]


def test_complete_report_pretty_json_bound_and_unchanged_caps():
    value = golden.result("paid_open")
    report = value.summary()
    layout = authored_layout(value)
    bounds = reports.declared_report_bounds(dict(layout.fields)["bar_controller"],
        outstanding=dict(layout.fields)["outstanding"])
    raw = output.json_report_bytes(report)
    assert json.loads(raw) == report
    assert len(raw) <= pretty_upper(layout) + 1 <= bounds["declared_json_indent2"]
    assert len(json.dumps(report, separators=(",", ":"))) + 1 <= measure(layout)[0] + 1
    assert bounds["financial_json_cap"] == output.FINANCIAL_JSON_CAP == 256 * 1024
    assert bounds["public_json_cap"] == output.PUBLIC_JSON_CAP == 2 * 1024**2
    assert bounds["status"] == "HELD" and bounds["packet_a_waiver"] is False
    assert bounds["complete_output_bound"] is bounds["counts_semantically_proved"] is False
    assert bounds["successful_completion_bound"] is bounds["actual_source_certified"] is False
    assert bounds["native_execution_authorized"] is False
    assert bounds["declared_financial_json_fits"] is True
    assert bounds["declared_public_json_fits"] is True
    assert set(bounds["branches"]) == {"configured", "unavailable"}


def test_escaped_outstanding_strings_and_large_declarations_remain_conservative():
    value = golden.result("paid_open")
    value.native.carry_outstanding = ["\"\\\n\u0001\u00e9"]
    layout = reports.financial_report_layout(domain(value.native.bar_controller),
        outstanding=Layout("list", maximum=1, item=Layout("str", maximum=16)))
    assert len(output.json_report_bytes(value.summary())) <= pretty_upper(layout) + 1
    huge = reports.declared_report_bounds(domain(value.native.bar_controller),
        outstanding=Layout("list", maximum=1024, item=Layout("str", maximum=1024)))
    assert huge["declared_financial_json_fits"] is False
    assert huge["declared_public_json_fits"] is False
    assert huge["complete_output_bound"] is False


@pytest.mark.parametrize("counts", ({"invented": Layout("int", maximum=64)},
    {"order_count": Layout("unknown")}, {"report_count": Layout("float")},
    {"snapshot_count": Layout("int", maximum=64, nullable=True)}))
def test_report_count_domains_fail_closed(counts):
    with pytest.raises(ValueError):
        reports.financial_report_layout(reports.unavailable_controller_layout(),
            outstanding=Layout("list", maximum=0, item=Layout("str", maximum=1)),
            count_domains=counts)


def test_same_summary_endpoint_projection_and_authored_full_packet_roundtrip(
        tmp_path, monkeypatch, report_source_root):
    import ast
    from quantbt.backends.financial_replay_adapter import adapt_native_financial_result

    forbid_native_import(monkeypatch)
    assert reports.report_source_predicate(report_source_root)["valid"]
    path = report_source_root / "src/quantbt/endpoint.py"
    tree = ast.parse(path.read_bytes())
    classes = [n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "QuantBTEndpoint"]
    assert len(classes) == 1
    methods = [n for n in classes[0].body if isinstance(n, ast.FunctionDef) and n.name == "full_report"]
    assert len(methods) == 1
    # Execute the exact pinned method, not the eager facade or an installed endpoint.
    isolated = ast.Module(body=[ast.ImportFrom(module="__future__",
        names=[ast.alias(name="annotations")], level=0), methods[0]], type_ignores=[])
    namespace = {"__name__": "quantbt.endpoint", "__package__": "quantbt"}
    exec(compile(ast.fix_missing_locations(isolated), str(path), "exec"), namespace)
    full_report = namespace["full_report"]
    value = golden.result("paid_open")
    envelope = build_request("paid_open")
    endpoint = NS(config=NS(metadata={"financial_contract": "native_currency_v1"}, mode="event_driven"),
                  _require_result=lambda: value)
    summary = value.summary()
    assert full_report(endpoint) == summary
    for kwargs in ({"scope": "full"}, {"reporting": {}}):
        with pytest.raises(ValueError, match="no qualified performance-return panel"):
            full_report(endpoint, **kwargs)
    manifest = output.write_packet(tmp_path / "packet", value,
        request_sha256=request_sha256(envelope), provenance=golden.PROVENANCE)
    cold = output.read_packet(tmp_path / "packet", manifest_sha256=manifest["manifest_sha256"],
        request_sha256=request_sha256(envelope))
    restored = adapt_native_financial_result(envelope, cold.result.native,
        extra_metadata=reports.metadata_values(envelope))
    assert restored.summary() == summary
    assert json.loads(output.json_report_bytes(restored.summary())) == summary
    assert output.json_report_bytes(summary, public=True) == output.json_report_bytes(summary)
    assert cold.manifest["provenance"]["kind"] == "synthetic_test"
    assert capture(authored_layout(value), restored.summary()) == summary


def test_report_source_predicate_is_source_only_and_honestly_limited(monkeypatch, report_source_root):
    forbid_native_import(monkeypatch)
    if report_source_root != ROOT:
        assert not reports.report_source_predicate(ROOT)["valid"]
    evidence = reports.report_source_predicate(report_source_root)
    assert evidence["valid"] and evidence["changed"] == []
    assert evidence["endpoint_summary_same_callchain"] is True
    assert evidence["active_summary_branches"] == list(reports.ACTIVE_BRANCHES)
    assert evidence["request_identity_authenticated"] is False
    assert evidence["counts_semantically_proved"] is False
    assert evidence["complete_output_bound"] is evidence["actual_native_observed"] is False


@pytest.mark.parametrize("target,old,new", (
    ("src/quantbt/backends/financial_replay_adapter.py", '"financial_contract": "native_currency_v1"',
     '"financial_contract": "silently_changed"'),
    ("src/quantbt/backends/financial_replay_adapter.py", 'report["financial_observations"]', 'report["omitted_observations"]'),
    ("src/quantbt/backends/financial_replay_adapter.py", 'report["bar_controller"]', 'report["controller_only"]'),
    ("src/quantbt/backends/financial_replay_adapter.py", 'report["orders"] =', 'report["omitted_orders"] ='),
    ("src/quantbt/backends/financial_order_adapter.py", '"callback_invocations": calls', '"callback_invocations": 999'),
    ("src/quantbt/endpoint.py", 'return self._require_result().summary()', 'return {}'),
    ("src/quantbt/endpoint.py", 'return self.result\n\n    def _result_for_report_scope',
     'return None\n\n    def _result_for_report_scope'),
))
def test_source_negative_mutations_invalidate_without_native(
        tmp_path, monkeypatch, target, old, new, report_source_root):
    forbid_native_import(monkeypatch)
    for relative in reports.SOURCE_PINS:
        destination = tmp_path / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes((report_source_root / relative).read_bytes())
    path = tmp_path / target
    source = path.read_text()
    assert old in source
    path.write_text(source.replace(old, new, 1))
    evidence = reports.report_source_predicate(tmp_path)
    assert evidence["valid"] is False and evidence["changed"] == [target]
    assert evidence["endpoint_summary_same_callchain"] is False


def test_source_missing_or_symlink_invalidates(tmp_path):
    assert not reports.report_source_predicate(tmp_path)["valid"]
    for relative in reports.SOURCE_PINS:
        destination = tmp_path / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        target = tmp_path / "targets" / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((ROOT / relative).read_bytes())
        destination.symlink_to(target)
    assert set(reports.report_source_predicate(tmp_path)["changed"]) == set(reports.SOURCE_PINS)
