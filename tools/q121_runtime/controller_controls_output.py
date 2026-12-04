"""Packet B controller custody, independent of request builders and native imports.

The shared publisher captures the entire public result before cold assertions.
This is not an execution grant or a static bound certificate. JSON projections
are supplied by callers; this module never calls an endpoint or invents them.
"""
import math
import re
from types import SimpleNamespace

from . import campaign164_store as store
from .limited165 import packets

SCHEMA = "quantbt.q121166.controller_controls.output.v1"
WHEEL_SHA256 = "6516330464a11e4921e35fd6136f9b6656b37dabcfd2a6404f70bf700d301cd0"
MAX_ARRAYS = packets.MAX_ARRAYS
MAX_HEADER = packets.MAX_HEADER
MAX_NATIVE_BYTES = packets.MAX_BYTES
MAX_AUDIT_ROWS = 16384
FINANCIAL_JSON_CAP = 256 * 1024
PUBLIC_JSON_CAP = 2 * 1024**2
FAILURE = "controller-controls-failure.json"
PRODUCT = "USD_PER_ETHUSDT_INDEX_POINT_V1"
TIMING = "MODELED_RANGE_END_PLUS_1MS_OPEN_PLUS_2MS_NO_BACKDATE"
ENTRY_BASIS = "NATIVE_ACCOUNT_BINARY_AVERAGE_EXPLICIT_DECIMAL_GRID_PROJECTION"
FINANCIAL_FIELDS = (
    "schema_version", "nav", "collateral_adjusted_value", "accepted_operations",
    "duplicate_operations", "posting_count", "audit_posting_rows", "last_committed_operation",
    "status", "valuation_issues", "risk_discrepancies", "carry_visited", "carry_observations",
    "carry_shortfalls", "carry_rejected", "carry_pending_events", "lifecycle_status",
    "carry_outstanding", "product_status", "product_risk_as_of", "product_risk_event_id",
    "product_risk_base_nav", "bar_controller", "observation_history", "order_execution",
    "carry_trace", "fx_validity_metadata", "fx_validity_ids", "fx_validity_schema",
    "product_trace_metadata", "product_trace_basis", "product_pending_claims", "product_basis_keys",
    "product_trade_basis", "product_risk_metadata", "product_risk_values", "product_risk_valid",
    "product_scenario_ids", "product_scenario_values", "product_scenario_valid",
    "product_profile_metadata", "product_profile_strike", "carry_liquidity", "balance_keys",
    "balance_counts", "position_keys", "position_lots", "position_basis", "posting_metadata",
    "posting_counts", "capital_flows", "account_ids", "account_nav", "account_nav_valid",
    "position_posting_keys", "position_posting_lots", "position_posting_basis",
    "reservation_metadata", "reservation_metadata_u64", "reservation_resources",
    "position_realized_counts", "liquidity_counts", "risk_summary", "risk_unit_keys",
    "risk_unit_values", "risk_unit_valid", "withdrawable_status", "available_margin_status",
    "transfer_claims",
)
CONTROLLER_FIELDS = (
    "schema_version", "product", "policy_id", "account", "symbol", "instrument",
    "budget_count", "bar_id", "actual_position_lots", "average_entry",
    "pending_order_id", "residual_exit_latched", "audit_dropped",
    "audit_detail_status", "timing", "entry_basis", "audit",
)
AUDIT_FIELDS = (
    "bar_id", "source_event_id", "source_economic_at", "committed_at", "order_id",
    "reason", "requested_lots", "actual_fill_lots", "actual_position_lots",
    "average_entry", "stop_ticks", "take_ticks", "raw_stop_numerator",
    "raw_take_numerator", "level_denominator", "ambiguous", "status",
)
REASONS = {"ENTRY", "REVERSAL_EXIT", "RESIDUAL_EXIT", "STOP", "TAKE_PROFIT"}


def _need(condition, message):
    store.require(condition, "controller controls: " + message)


def _sha256(value, name):
    _need(type(value) is str and re.fullmatch(r"[0-9a-f]{64}", value) is not None,
          name + " must be a lowercase SHA256")
    return value


def controller_binding(request_sha256, *, retention="audit", wheel_sha256=WHEEL_SHA256):
    """Bind a caller-sealed request hash to this qualified wheel, not Packet A."""
    _sha256(request_sha256, "request hash")
    _need(type(retention) is str and retention in {"score", "compact", "audit"},
          "retention must be exactly score/compact/audit")
    _need(wheel_sha256 == WHEEL_SHA256, "qualified controller wheel mismatch")
    return dict(schema=SCHEMA, artifact_sha256=WHEEL_SHA256,
                request_sha256=request_sha256, retention=retention)


def _roster(value, fields, path):
    _need(type(value) is dict, path + " must remain a dict")
    _need(all(type(key) is str for key in value), path + " requires string keys")
    wanted, actual = set(fields), set(value)
    _need(actual == wanted, path + " field roster; missing="
          + repr(sorted(wanted - actual)) + "; extra=" + repr(sorted(actual - wanted)))


def _integer(value, name, bits=64, *, signed=True, optional=False):
    if optional and value is None:
        return
    lower = -(1 << (bits - 1)) if signed else 0
    upper = (1 << (bits - int(signed))) - 1
    _need(type(value) is int and lower <= value <= upper, name + " integer range/type")


def _average(value, path):
    _need(type(value) is float and math.isfinite(value), path + " finite native f64 required")


def validate_controller_output(value, *, require_full_audit=True):
    """Validate every source getter field without projection, coercion or trimming.

    Source schema/type checks do not establish economic correctness, native
    ownership or successful completion. The cold financial oracle owns those
    distinct obligations. Omitted retention is explicit, never full-audit PASS.
    """
    _need(type(require_full_audit) is bool, "require_full_audit must be bool")
    _roster(value, CONTROLLER_FIELDS, "bar_controller")
    _need(type(value["schema_version"]) is int and value["schema_version"] == 1,
          "controller schema_version")
    for name, expected in (("product", PRODUCT), ("timing", TIMING), ("entry_basis", ENTRY_BASIS)):
        _need(value[name] == expected and type(value[name]) is str, name + " contract")
    for name in ("policy_id", "bar_id", "pending_order_id"):
        _integer(value[name], name, signed=False, optional=name != "policy_id")
    for name in ("account", "symbol", "instrument"):
        _integer(value[name], name, 32, signed=False)
    for name in ("budget_count", "actual_position_lots"):
        _integer(value[name], name)
    _average(value["average_entry"], "average_entry")
    _need(type(value["residual_exit_latched"]) is bool, "residual_exit_latched bool required")
    _integer(value["audit_dropped"], "audit_dropped", signed=False)
    detail = value["audit_detail_status"]
    _need(type(detail) is str and detail in {"AVAILABLE", "OMITTED_BY_RETENTION"},
          "audit_detail_status")
    audit = value["audit"]
    _need(type(audit) is list and len(audit) <= MAX_AUDIT_ROWS,
          "audit list exceeds 16384 rows or has wrong type; no trimming")
    _need(detail != "OMITTED_BY_RETENTION" or not audit, "omitted audit contains rows")
    if require_full_audit:
        _need(detail == "AVAILABLE" and value["audit_dropped"] == 0,
              "full audit required; omitted/dropped rows remain HELD")
    else:
        _need(detail == "OMITTED_BY_RETENTION" and not audit,
              "score/compact require explicit OMITTED_BY_RETENTION with no audit rows")
    for index, row in enumerate(audit):
        path = "bar_controller.audit[" + str(index) + "]"
        _roster(row, AUDIT_FIELDS, path)
        for name in ("bar_id", "source_event_id", "order_id"):
            _integer(row[name], path + "." + name, signed=False, optional=name == "order_id")
        for name in ("source_economic_at", "committed_at", "requested_lots",
                     "actual_fill_lots", "actual_position_lots", "stop_ticks", "take_ticks"):
            _integer(row[name], path + "." + name, optional=name in {"stop_ticks", "take_ticks"})
        for name in ("raw_stop_numerator", "raw_take_numerator", "level_denominator"):
            _integer(row[name], path + "." + name, 128, optional=True)
        _average(row["average_entry"], path + ".average_entry")
        _need(row["reason"] is None or type(row["reason"]) is str and row["reason"] in REASONS,
              path + ".reason")
        _need(type(row["ambiguous"]) is bool, path + ".ambiguous bool required")
        _need(type(row["status"]) is str and bool(row["status"]), path + ".status string required")
    return value


def json_report_bytes(report, *, public=False):
    """Bound the complete caller-provided projection; no legacy 1 MiB waiver."""
    _need(type(public) is bool, "public must be bool")
    raw = store.json_bytes(report)
    cap = PUBLIC_JSON_CAP if public else FINANCIAL_JSON_CAP
    _need(len(raw) <= cap, ("public" if public else "financial")
          + " JSON exceeds unchanged cap; no truncation")
    return raw


def validate_saved(packet, *, request_sha256, retention="audit"):
    """Qualify a cold packet after full custody; never suppress capture errors."""
    _need(packet.manifest["binding"] == controller_binding(request_sha256, retention=retention),
          "request/artifact/schema binding mismatch")
    _need(packet.manifest["provenance"].get("kind") == "synthetic_test",
          "actual-native qualification HELD: complete static output bounds unproved")
    result = packet.result
    _need(packet.manifest["complete_output"] and result.exception is None
          and not result.capture_errors, "incomplete/exception/getter failure remains retained")
    _need(type(result.native) is SimpleNamespace, "complete cold financial object required")
    _roster(vars(result.native), FINANCIAL_FIELDS, "FinancialReplayOutputCore")
    _need(type(result.metadata) is dict, "full public metadata dictionary required")
    validate_controller_output(result.native.bar_controller, require_full_audit=retention == "audit")
    return packet


def read_packet(output, *, manifest_sha256, request_sha256, retention="audit"):
    root = store.absolute(output)
    _need(not (root / FAILURE).exists() and not (root / FAILURE).is_symlink(),
          "failure receipt prevents successful qualification")
    return validate_saved(packets.read_packet(root, manifest_sha256=manifest_sha256),
                          request_sha256=request_sha256, retention=retention)


def write_packet(output, result, *, request_sha256, provenance, exception=None, retention="audit"):
    """Publish full native/metadata/history/error trees, then assert cold schema.

    Returns the shared manifest, including its hash for caller pinning. The
    caller must seal its financial intent before any separately authorized call.
    A capture overflow retains the shared failure receipt, not complete custody.
    A post-capture failure retains the entire packet and a separate failure
    receipt. Neither failure is relabeled as successful financial output.
    Actual-native capture can retain a supplied result, but qualification stays
    HELD until a separately reviewed complete static-bound contract exists.
    """
    bound = controller_binding(request_sha256, retention=retention)
    manifest = packets.write_packet(output, result, binding=bound,
                                    provenance=provenance, exception=exception)
    try:
        read_packet(output, manifest_sha256=manifest["manifest_sha256"],
                    request_sha256=request_sha256, retention=retention)
    except BaseException as error:
        failure = dict(schema=SCHEMA + ".failure", status="FAIL_COLD_QUALIFICATION",
                       complete_output=False, full_output_manifest_sha256=manifest["manifest_sha256"],
                       binding=bound, error_module=type(error).__module__,
                       error_type=type(error).__qualname__, message=str(error))
        try:
            packets._publish(store.absolute(output), FAILURE, store.json_bytes(failure))
        except BaseException as receipt_error:
            error.add_note("Controller failure receipt unavailable: " + repr(receipt_error))
        raise
    return manifest


def static_bounds(*, forecast_audit_rows=None):
    """Arithmetic limits only; no synthetic roundtrip can certify long output."""
    if forecast_audit_rows is not None:
        _integer(forecast_audit_rows, "forecast_audit_rows", signed=False)
    return dict(schema=SCHEMA + ".static_bounds", status="HELD",
                actual_native_observed=False, actual_source_certified=False,
                native_execution="NOT_AUTHORIZED", pilot_ready=False,
                forecast_audit_rows=forecast_audit_rows,
                audit_count_fits=None if forecast_audit_rows is None else forecast_audit_rows <= MAX_AUDIT_ROWS,
                caps=dict(arrays=MAX_ARRAYS, header=MAX_HEADER, native_wire=MAX_NATIVE_BYTES,
                          controller_audit_rows=MAX_AUDIT_ROWS, financial_json=FINANCIAL_JSON_CAP,
                          public_json=PUBLIC_JSON_CAP),
                unresolved=["long full audit forecast and successful-completion bound",
                            "source-closed complete financial/controller getter and error wire certificate",
                            "full histories, nested order/carry/product/risk and dynamic strings within caps",
                            "complete financial/public JSON projections within unchanged caps",
                            "actual getter values, ownership and prefix/retention comparisons",
                            "dynamic carry coordination is not proved by the fixed TA controls"])
