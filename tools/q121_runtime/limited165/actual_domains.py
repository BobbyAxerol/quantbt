"""Artifact-pinned static schemas, reused from saved output without an account."""
from dataclasses import replace
import hashlib
from pathlib import Path

from ..campaign164_store import json_object, read_file
from .actual_layout import build_layout
from .wire_schema import Layout, need

REFERENCE = ".maturin/q121-16-5/attempt-001/fx-owner-successor-01/synthetic-calls/call-004-result.json"
REFERENCE_SHA = "51f4514a1d66fb55fd8a5cc51c7c6f2ec95a1b287a722c70d25021229bf6f663"


def fixed(items):
    return Layout("tuple", fields=tuple((str(i), item) for i, item in enumerate(items)))


def domain(value):
    if value is None:
        return Layout("null")
    if type(value) is bool:
        return Layout("bool")
    if type(value) is int:
        return Layout("int", maximum=64)
    if type(value) is float:
        return Layout("float")
    if type(value) is str:
        return Layout("str", maximum=max(1, len(value.encode())))
    if type(value) in (list, tuple):
        return fixed(tuple(map(domain, value)))
    need(type(value) is dict, "closed static schema value")
    return Layout("object", fields=tuple((k, domain(v)) for k, v in sorted(value.items())))


def static_reference(root: Path):
    path = root / REFERENCE
    raw = read_file(path.parent, path.name, 128*1024)
    need(hashlib.sha256(raw).hexdigest() == REFERENCE_SHA, "static schema witness hash")
    value = json_object(raw)
    need(value["status"] == "RETURNED", "static schema witness returned")
    return value["output"]


def _replace_path(node, path, value):
    if not path:
        return value
    fields = dict(node.fields)
    need(path[0] in fields, "declared replacement path")
    fields[path[0]] = _replace_path(fields[path[0]], path[1:], value)
    return replace(node, fields=tuple(sorted(fields.items())))


def plan_for(counts, root):
    reference = static_reference(root)
    native = reference["native"]["fields"]
    orders = native["order_execution"]["fields"]
    metadata = {name: domain(value) for name, value in reference["metadata"].items()}
    # Values differ across the admitted fixed requests; field names do not.
    for name, value in tuple(metadata.items()):
        if value.kind == "str":
            metadata[name] = Layout("str", maximum=256)
    metadata.update(currency_units=fixed((fixed((Layout("int", maximum=64), Layout("str", maximum=32),
                                                Layout("str", maximum=16))),)*2),
        financial_transport_capabilities=Layout("list", maximum=16, item=Layout("str", maximum=64)),
        instrument_units=fixed(()), liquidity_schema=Layout("int", maximum=32),
        liquidity_model_id=Layout("int", maximum=64), liquidity_profile_revision=Layout("int", maximum=64),
        package_schema=Layout("null"), risk_schema=Layout("null"))
    contract = build_layout(order_rows=counts.commands, report_rows=counts.reports,
        trace_rows=counts.carry_rows, posting_rows=counts.postings, carry_rows=counts.carry_rows,
        retained_levels=counts.retained_levels, definition_rows=counts.definition_rows,
        account_report_rows=counts.reports, account_operation_rows=counts.operations,
        valuation_issue_rows=4, fx_validity_rows=counts.fx_validity_rows,
        metadata=Layout("object", fields=tuple(sorted(metadata.items()))), tuple_layout=fixed)
    depth = [
        ("level_keys", "uint64", 3, ("symbol", "epoch", "sequence")),
        ("level_sides", "int8", 1, ("side",)),
        ("level_values", "int64", 5, ("price_ticks", "displayed_lots", "consumed_lots", "available_lots", "known_at")),
        ("level_valid", "bool", 1, ("valid",)),
        ("queue_keys", "uint64", 4, ("order_id", "symbol", "epoch", "priority")),
        ("queue_sides", "int8", 1, ("side",)),
        ("queue_values", "int64", 5, ("price_ticks", "remaining_lots", "external_ahead_lots", "own_ahead_lots", "known_at")),
        ("queue_valid", "bool", 1, ("valid",)),
    ]
    tree = contract.native
    for path, value in (
        (("fx_validity_schema",), domain(native["fx_validity_schema"])),
        (("order_execution", "array_schema"), domain(orders["array_schema"])),
        (("order_execution", "enum_schema"), domain(orders["enum_schema"])),
        (("order_execution", "liquidity", "array_schema"), domain(depth)),
        (("risk_summary",), Layout("null")),
    ):
        tree = _replace_path(tree, path, value)
    return replace(contract, native=tree)
