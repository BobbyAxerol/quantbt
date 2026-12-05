"""Cold explanation of declared responses/frontiers, never financial arithmetic."""
from __future__ import annotations

from ..core.order_business import BUSINESS_RESPONSE_OUTCOMES

_RESPONSE_FIELDS = ("event_id", "source_id", "source_sequence", "command_id", "order_id",
                    "revision_id", "clocks", "microstep", "outcome", "pending", "resolved")
_ORDER_FIELDS = ("order_id", "task_id", "revision_id", "lifecycle", "pending_action",
                 "quantities", "actual_fill_lots", "reservation_id", "reserved_resources")
_POLICY_FIELDS = ("policy_id", "known_at", "status", "reason", "quantities", "protection")
_CHILD_FIELDS = ("policy_id", "order_id", "role", "filled_count", "working_count",
                 "committed_count", "pending_action", "terminal")
_QUANTITIES = ("original_total", "accepted_total", "filled", "leaves", "working",
               "pending_submission", "terminal_remainder")
_POLICY_QUANTITIES = ("original_target_count", "filled_count", "working_count", "pending_count",
                      "unreleased_count", "terminal_unfilled_count", "actual_fill_lots", "exit_fill_lots")
_PROTECTION = ("open_protection_lots", "virtual_protection_lots", "exit_committed_lots",
               "pending_protection_lots", "actions")
_BALANCES = ("available", "reserved", "locked", "principal", "interest", "receivable", "payable")


def _row(values, names):
    if type(values) not in (tuple, list) or len(values) != len(names):
        raise RuntimeError("native business/frontier row does not match schema v1")
    return dict(zip(names, values, strict=True))


def _owned(value):
    if value is None or type(value) in (int, str, bool):
        return value
    if type(value) in (tuple, list):
        return [_owned(item) for item in value]
    if type(value) is dict:
        return {name: _owned(item) for name, item in value.items()}
    raise RuntimeError("unsupported value in exact business/frontier output")


def _frontier(source):
    if type(source.schema_version) is not int or source.schema_version != 1:
        raise RuntimeError("unsupported native report frontier schema")
    if source.phase not in ("native_report_applied", "client_report_applied", "corrective_dispatch_completed"):
        raise RuntimeError("unsupported native report frontier phase")
    result = {name: getattr(source, name) for name in (
        "schema_version", "event_id", "report_id", "at", "microstep", "phase", "actor", "committed_operation_id")}
    result["clocks"] = _row(source.clocks, ("economic_at", "available_at", "received_at"))
    result["dispatch_clocks"] = _row(source.dispatch_clocks, ("economic_at", "available_at", "received_at"))
    for name in ("balances", "known_balances"):
        rows = [_row(row, ("account", "currency", "counts")) for row in getattr(source, name)]
        for row in rows:
            row["counts"] = _row(row["counts"], _BALANCES)
        result[name] = rows
    for name in ("positions", "known_positions"):
        result[name] = [_row(row, ("account", "instrument", "lots")) for row in getattr(source, name)]
        side_name = name + "_by_side"
        sides = [_row(row, ("account", "instrument", "position_side", "lots"))
                 for row in getattr(source, side_name, ())]
        if any(row["position_side"] not in ("net", "long", "short") for row in sides):
            raise RuntimeError("unknown position side in native report frontier")
        if any(row["position_side"] != "net" for row in sides):
            result[side_name] = sides
    result["orders"] = [_row(row, _ORDER_FIELDS) for row in source.orders]
    for row in result["orders"]:
        row["quantities"] = _row(row["quantities"], _QUANTITIES)
        if row["pending_action"] is not None:
            row["pending_action"] = _row(row["pending_action"], ("command_id", "kind"))
        row["reserved_resources"] = [_row(amount, ("currency", "count"))
                                      for amount in row["reserved_resources"]]
    result["policies"] = [_row(row, _POLICY_FIELDS) for row in source.policies]
    for row in result["policies"]:
        row["quantities"] = _row(row["quantities"], _POLICY_QUANTITIES)
        row["protection"] = _row(row["protection"], _PROTECTION)
    result["children"] = [_row(row, _CHILD_FIELDS) for row in source.children]
    result["order_requests"] = [_row(row, ("order_id", "account", "symbol", "side", "style", "tif",
        "expires_at", "demand_unit", "demand_count", "price_ticks", "flags")) for row in source.order_requests]
    for row in result["order_requests"]:
        row["flags"] = _row(row["flags"], ("reduce_only", "post_only"))
    result["order_terminals"] = [_row(row, ("order_id", "reason", "clocks", "economic_ordinal"))
                                 for row in source.order_terminals]
    for row in result["order_terminals"]:
        row["clocks"] = _row(row["clocks"], ("economic_at", "available_at", "received_at"))
    return _owned(result)


def business_response_report(orders, *, fidelity, include_frontiers):
    """Preserve the complete requested data; missing detail is an error, not zero."""
    if fidelity != "declared_modeled_business_responses_v1":
        raise RuntimeError("unsupported business response fidelity")
    if orders.business_responses is None:
        raise RuntimeError("native run omitted requested business-response observations")
    if include_frontiers and orders.report_frontiers is None:
        raise RuntimeError("native run omitted requested report frontiers")
    responses = [_row(row, _RESPONSE_FIELDS) for row in orders.business_responses]
    for row in responses:
        row["clocks"] = _row(row["clocks"], ("economic_at", "effective_at", "available_at", "received_at"))
        if row["outcome"] not in BUSINESS_RESPONSE_OUTCOMES:
            raise RuntimeError("unsupported native business outcome")
        if type(row["pending"]) is not bool or type(row["resolved"]) is not bool or row["pending"] and row["resolved"]:
            raise RuntimeError("invalid native business response disposition")
    frontiers = None if orders.report_frontiers is None else [_frontier(row) for row in orders.report_frontiers]
    return _owned(dict(schema_version=1, fidelity=fidelity, response_count=len(responses),
        pending_count=sum(row["pending"] for row in responses),
        resolved_count=sum(row["resolved"] for row in responses),
        frontier_count=None if frontiers is None else len(frontiers),
        responses=responses, frontiers=frontiers,
        scope="OWNED_AUDIT_NOT_A_STRATEGY_EXCHANGE_STATE_GETTER"))
