"""Cold controller metadata and complete financial-summary declarations.

No execution/adaptation occurs here. Exact request authentication, native getter
inventory, successful completion and semantic count proofs belong to the caller.
Source predicates and finite layout arithmetic are necessary evidence, not an
output certificate or permission to execute a financial request.
"""
import ast
from collections.abc import Mapping
import hashlib
import math
from pathlib import Path

from .limited165.actual_domains import domain
from .limited165.wire_capture import object_layout
from .limited165.wire_pretty import pretty_upper
from .limited165.wire_schema import Layout, measure, need

ROOT = Path(__file__).resolve().parents[2]
FINANCIAL_JSON_CAP = 256 * 1024
PUBLIC_JSON_CAP = 2 * 1024**2
SOURCE_PINS = {
    "src/quantbt/backends/financial_replay_adapter.py":
        "285f48080cdeffdf5df175bfcf605d98dcdff6dd23e2365afcbf148e3581b5a9",
    "src/quantbt/backends/financial_order_adapter.py":
        "9b0629d5d3dd789cfc3e673e3d5476fafd4746a3501874f06a54622789992c96",
    "src/quantbt/backends/_risk_reporting.py":
        "b96bd4588fd55a76d753ca69b3cc72d54af9322bbaa1fb5ac5398dc76563b1df",
    "src/quantbt/backends/financial_observations.py":
        "0d2b7b3ea03fadd24ab2e7c95fcc6c282c1fcf3bc4fc4811e868321351b94e3e",
    "src/quantbt/core/carry.py":
        "df21aa214d875675cd51b79df857894f7f8a3532cc68175e87ae2f4d498c556c",
    "src/quantbt/endpoint.py":
        "2ecdecf77cbf4e276795f256f31ee949e64fcaf0efcd808c70120ba084b60bd2",
    "rust/native_event/src/financial_output.rs":
        "20e162a933aebc744abe3bd4355dbf06afb538ea8ecd757285819b82be8d2f2e",
    "tools/q121_runtime/campaign164_store.py":
        "9bfca2817a93f56a85198bbc7d64e926a9f3aefcc92a0baf9d2b6b3726de6536",
    "tools/q121_runtime/controller_controls_output.py":
        "6c4c3570fb3ffce07764662f2740951e3267134fa56a4089dfd7bd17c9bf55db",
}
COUNT_FIELDS = (
    "carry_events", "carry_shortfalls", "carry_rejected", "snapshot_count",
    "valid_snapshot_count", "order_count", "command_count", "report_count",
    "original_fill_count", "correction_count", "rejected_command_count",
)
ACTIVE_BRANCHES = ("base", "financial_observations", "funding_entitlement_policy",
                   "bar_controller", "orders")
INACTIVE_BRANCHES = ("family", "product", "risk", "business_responses",
                     "liquidity", "algorithms", "packages")


def _finite(value, depth=0):
    need(depth <= 8, "finite metadata nesting")
    if value is None or type(value) is bool:
        return
    if type(value) is int:
        need(abs(value) < 2**64, "metadata integer domain")
    elif type(value) is float:
        need(math.isfinite(value), "finite metadata float")
    elif type(value) is str:
        need(len(value.encode("utf-8")) <= 4096, "metadata string domain")
    elif type(value) in (tuple, list):
        need(len(value) <= 4096, "metadata sequence domain")
        for item in value:
            _finite(item, depth + 1)
    else:
        need(type(value) is dict and len(value) <= 128, "metadata mapping domain")
        for key, item in value.items():
            need(type(key) is str and 0 < len(key) <= 128, "metadata key domain")
            _finite(item, depth + 1)


def metadata_values(envelope):
    """Pure lowering for the authenticated fixed, static orders envelope.

    The caller must authenticate the exact request separately. These route
    guards reject optional summary branches, not certify the request identity.
    Order initial_risk is preflight input; financial risk_request remains absent.
    """
    r, handshake = envelope.financial, envelope.handshake
    b, carry, plan = r.order_bundle, r.carry_bundle, r.observation_plan
    need(type(envelope).__name__ == "FinancialExecutionRequestV1"
         and type(envelope).__module__ == "quantbt.core.financial_transport",
         "typed financial execution envelope required")
    need(b is not None and carry is not None and plan is not None
         and plan.schema_version == 1 and r.product_bundle is None
         and r.risk_request is None, "fixed controller metadata route")
    need(b.liquidity_bundle is None and b.algorithm_bundle is None
         and b.package_bundle is None and b.business_response_plan is None
         and not b.recorded_reports, "unsupported optional order metadata branch")
    need(any(row.kind == "ta_bar_configure_v1" for row in carry.events),
         "configured controller metadata required")
    historical = any(row.kind == "funding_entitlement"
        and row.available_at > row.economic_at for row in carry.events)
    values = dict(
        funding_entitlement_policy="historical_actual_lots_v1" if historical
            else "declared_timely_snapshot_phase_v1",
        engine_id="native_currency_order_events_v1", financial_contract="native_currency_v1",
        backend="rust", matching_certified=False,
        bar_clock="NOT_APPLICABLE_EXPLICIT_ECONOMIC_EVENTS", retention=r.retention,
        valuation_asof_ns=int(r.as_of), reporting_numeraire=f"currency:{r.reporting_currency}",
        currency_units=tuple((i, d.quantum, d.rounding) for i, d in enumerate(r.currencies)),
        carry_schema=carry.schema_version, product_schema=None, risk_schema=None,
        risk_configuration_json=None,
        instrument_units=tuple((i, d.settlement, d.quantity_quantum, d.multiplier,
            d.product, d.price_domain) for i, d in enumerate(r.instruments)),
        correction_policy=carry.correction_policy,
        performance_status="UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL",
        financial_transport_schema=envelope.schema_version,
        financial_transport_request_schema=handshake.request_schema,
        financial_transport_capabilities=handshake.required_capabilities,
        financial_transport_fingerprint=handshake.fingerprint,
        bar_controller_schema=1,
        bar_controller_authority="NATIVE_CONTROLLER_EXISTING_FINANCIAL_OWNER",
        bar_controller_product="MODELED_USD_PER_ETHUSDT_INDEX_POINT_NOT_OBSERVED_ETH_USD",
        bar_controller_timing="MODELED_RANGE_END_PLUS_1MS_OPEN_PLUS_2MS_NO_BACKDATE",
        bar_controller_default_promotion=False,
        matching_status="MODELED_ORDER_PROFILE_V1_CANDIDATE",
        order_schema=b.schema_version, order_profile_revision=b.profile.revision,
        order_report_mode=b.profile.report_mode, order_input_mode="orders",
        callback_invocations=0, callback_ownership="NO_USER_CALLBACK",
        risk_execution_status="NATIVE_FUNDS_ONLY_NO_MARGIN_PROXY" if b.initial_risk is None else
            "COMMITTED_CARRY_PRICES_COMPLETION_ENVELOPE_V1" if b.risk_observation_plan is not None
            else "FIXED_COMPLETION_ENVELOPE_PREFLIGHT_ONLY",
        risk_observation_source=None if b.risk_observation_plan is None
            else b.risk_observation_plan.source,
        economic_fidelity="DECLARED_SYNTHETIC_OPPORTUNITIES_NOT_VENUE_CALIBRATION",
        recorded_report_schema=None, recorded_report_inputs=0,
        business_response_schema=None, business_response_fidelity=None,
        report_frontier_schema=None, liquidity_schema=None,
        liquidity_profile_revision=None, liquidity_model_id=None, queue_scope="NOT_CONFIGURED",
        empirical_model_calibration="NOT_CERTIFIED", algorithm_schema=None,
        algorithm_authority="NOT_CONFIGURED",
        algorithm_profile_scope="GENERIC_MODELED_NOT_VENUE_NATIVE_CERTIFICATION",
        package_schema=None, package_authority="NOT_CONFIGURED",
        package_profile_scope="GENERIC_MODELED_NOT_OBSERVED_NATIVE_SPREAD_OR_VENUE_RFQ",
        package_risk_execution="NOT_CONFIGURED", financial_observation_schema=1,
    )
    _finite(values)
    return values


def metadata_layout(envelope):
    return domain(metadata_values(envelope))


def _closed_json(node):
    need(type(node) is Layout and node.kind not in {"unknown", "array"}
         and node.class_name is None and not node.tagged, "closed plain JSON report domain")
    if node.kind in {"int", "str", "list"}:
        need(node.maximum is not None, "finite report domain")
    for _, child in node.fields:
        _closed_json(child)
    if node.item is not None:
        _closed_json(node.item)


def unavailable_controller_layout():
    return domain(dict(status="UNAVAILABLE",
        reason="CONTROLLER_NOT_CONFIGURED_OR_EXECUTION_INCOMPLETE"))


def financial_report_layout(controller, *, outstanding, count_domains=None):
    """Whole NativeFinancialReplayResult.summary(), never controller-only.

    Supply the configured controller layout, or unavailable_controller_layout()
    for its distinct fallback shape. Layout has no object-union kind, so callers
    must bound both branches separately. Count domains are representation
    declarations; neither they nor a retention capacity prove semantic counts.
    """
    _closed_json(controller)
    _closed_json(outstanding)
    need(controller.kind == "object" and not controller.nullable,
         "controller summary object required")
    need(outstanding.kind == "list" and not outstanding.nullable
         and outstanding.item.kind == "str" and not outstanding.item.nullable,
         "outstanding string-list domain required")
    supplied = {} if count_domains is None else count_domains
    need(isinstance(supplied, Mapping) and set(supplied) <= set(COUNT_FIELDS),
         "known summary count domains required")
    counts = {name: supplied.get(name, Layout("int", maximum=64)) for name in COUNT_FIELDS}
    for node in counts.values():
        need(type(node) is Layout and node.kind == "int" and not node.nullable
             and node.maximum is not None, "finite integer count domain required")
    observations = object_layout(schema_version=Layout("int", maximum=32),
        complete=Layout("bool"), snapshot_count=counts["snapshot_count"],
        valid_snapshot_count=counts["valid_snapshot_count"],
        flow_return_status=domain("FACTS_ONLY_REQUIRES_FLOW_AND_COST_RECONCILIATION"))
    orders = object_layout(schema_version=Layout("int", maximum=32),
        profile_revision=Layout("int", maximum=64),
        **{name: counts[name] for name in COUNT_FIELDS[5:]},
        report_detail_status=Layout("str", maximum=len("OMITTED_BY_RETENTION")),
        completion_unit_policy=domain("DECLARED_DEMAND_UNIT_NOT_SUM_OF_MIXED_LEGS"))
    return object_layout(financial_contract=domain("native_currency_v1"),
        nav=Layout("float", nullable=True),
        collateral_adjusted_value=Layout("float", nullable=True),
        financial_status=Layout("str", maximum=128),
        lifecycle_status=Layout("str", maximum=128),
        **{name: counts[name] for name in COUNT_FIELDS[:3]},
        outstanding=outstanding,
        performance_status=domain("UNAVAILABLE_WITHOUT_CANONICAL_ACCOUNT_RETURN_PANEL"),
        financial_observations=observations,
        funding_entitlement_policy=Layout("str", maximum=len("declared_timely_snapshot_phase_v1")),
        bar_controller=controller, orders=orders)


def declared_report_bounds(controller, *, outstanding, count_domains=None):
    """Conservative compact/indent=2 bytes including writer's final newline.

    The endpoint projection is the SAME whole summary for this source-guarded
    route, not a second controller projection or a Packet A waiver.
    """
    layouts = {
        "configured": financial_report_layout(controller, outstanding=outstanding,
            count_domains=count_domains),
        "unavailable": financial_report_layout(unavailable_controller_layout(),
            outstanding=outstanding, count_domains=count_domains),
    }
    branches = {}
    for name, layout in layouts.items():
        row = measure(layout)
        need(row is not None, "closed summary measurement")
        branches[name] = dict(json_compact=row[0] + 1,
            json_indent2=pretty_upper(layout) + 1, depth=row[5])
    compact = max(row["json_compact"] for row in branches.values())
    pretty = max(row["json_indent2"] for row in branches.values())
    return dict(schema="quantbt.controller_output.report_bounds.v1", status="HELD",
        complete_output_bound=False, actual_source_certified=False,
        successful_completion_bound=False, counts_semantically_proved=False,
        native_execution_authorized=False, scope="WHOLE_RESULT_SUMMARY_AND_ENDPOINT_FULL_REPORT",
        branches=branches, declared_json_compact=compact, declared_json_indent2=pretty,
        financial_json_cap=FINANCIAL_JSON_CAP, public_json_cap=PUBLIC_JSON_CAP,
        declared_financial_json_fits=pretty <= FINANCIAL_JSON_CAP,
        declared_public_json_fits=pretty <= PUBLIC_JSON_CAP,
        packet_a_waiver=False,
        unresolved=["exact request authentication and current source predicate",
            "semantic count/outstanding/controller row derivation and successful completion",
            "full native/history/metadata/error custody bounds remain separate",
            "arbitrary exception, callback and resource-failure closure is not established"])


def _function(tree, name):
    matches = [node for node in ast.walk(tree)
               if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name == name]
    need(len(matches) == 1, "unique source function: " + name)
    return matches[0]


def _dict_keys(node):
    need(isinstance(node, ast.Dict) and all(isinstance(k, ast.Constant)
        and type(k.value) is str for k in node.keys), "literal source metadata keys")
    return {key.value for key in node.keys}


def source_metadata_keys(root=ROOT):
    """Inspect current adapter key emissions without importing either adapter."""
    root = Path(root)
    adapter = _function(ast.parse((root / "src/quantbt/backends/financial_replay_adapter.py")
        .read_bytes()), "adapt_native_financial_result")
    keys = set()
    for node in ast.walk(adapter):
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id == "metadata":
                    keys.update(_dict_keys(node.value))
                elif (isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name)
                      and target.value.id == "metadata"):
                    need(isinstance(target.slice, ast.Constant), "static metadata subscript")
                    keys.add(target.slice.value)
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name) and node.func.value.id == "metadata"
                and node.func.attr == "update"):
            for arg in node.args:
                if isinstance(arg, ast.Dict):
                    keys.update(_dict_keys(arg))
            keys.update(kw.arg for kw in node.keywords)
    orders = _function(ast.parse((root / "src/quantbt/backends/financial_order_adapter.py")
        .read_bytes()), "run_native_financial_orders")
    extras = [kw.value for node in ast.walk(orders) if isinstance(node, ast.Call)
              for kw in node.keywords if kw.arg == "extra_metadata"]
    need(len(extras) == 1, "single source order metadata adapter call")
    keys.update(_dict_keys(extras[0]))
    need(all(type(key) is str for key in keys), "closed metadata key roster")
    return tuple(sorted(keys))


def report_source_predicate(root=ROOT):
    """Fail closed on source drift, then verify the stored-result call chain.

    Full-file pins cover ALL conditional summary branches and both metadata
    adapters; AST inspection independently checks the endpoint handoff. This is
    source evidence only: no native getter, financial call or import is made.
    """
    root, changed = Path(root), []
    for name, expected in SOURCE_PINS.items():
        path = root / name
        try:
            valid = not path.is_symlink() and hashlib.sha256(path.read_bytes()).hexdigest() == expected
        except OSError:
            valid = False
        if not valid:
            changed.append(name)
    same_chain = False
    if not changed:
        try:
            tree = ast.parse((root / "src/quantbt/endpoint.py").read_bytes())
            endpoints = [node for node in tree.body
                         if isinstance(node, ast.ClassDef) and node.name == "QuantBTEndpoint"]
            need(len(endpoints) == 1, "unique source endpoint class")
            report = _function(endpoints[0], "full_report")
            require = _function(endpoints[0], "_require_result")
            backtest = _function(endpoints[0], "backtest")
            direct = "self._require_result().summary()"
            summaries = [node for node in ast.walk(report) if isinstance(node, ast.Return)
                         and ast.unparse(node.value) == direct]
            stored = any(isinstance(node, ast.Return) and ast.unparse(node.value) == "self.result"
                         for node in ast.walk(require))
            handoff = any(isinstance(node, ast.Assign)
                and any(ast.unparse(t) == "self.result" for t in node.targets)
                and isinstance(node.value, ast.Call)
                and ast.unparse(node.value.func) == "run_native_financial_orders"
                for node in ast.walk(backtest))
            same_chain = len(summaries) == 1 and stored and handoff
        except (SyntaxError, ValueError):
            same_chain = False
    return dict(schema="quantbt.controller_output.report_sources.v1",
        valid=not changed and same_chain, changed=changed, source_pins=dict(SOURCE_PINS),
        endpoint_summary_same_callchain=same_chain,
        active_summary_branches=list(ACTIVE_BRANCHES), inactive_summary_branches=list(INACTIVE_BRANCHES),
        route_conditions=dict(financial_contract="native_currency_v1", input_mode="orders",
            walk_forward=False, financial_family_spec=None, strategy=None,
            report_scope="auto", reporting=None),
        request_identity_authenticated=False, counts_semantically_proved=False,
        complete_output_bound=False, actual_native_observed=False)
