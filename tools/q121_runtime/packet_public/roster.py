"""Successor getter inventory; historical artifact rosters stay byte-identical."""
from copy import deepcopy
import json
import numpy as np

from ..limited165.wire_schema import roster as historical_roster
from ..packet_native.surface import FRONTIER_GETTERS
from .requests import ROOT, WHEEL_SHA256


def inventory():
    old = historical_roster()
    value = deepcopy(old)
    value["schema"] = "quantbt.packet_a.public_roster.v1"
    value["historical_wheel_sha256"] = old["wheel_sha256"]
    value["wheel_sha256"] = WHEEL_SHA256
    parent = value["classes"]["OrderExecutionOutputCore"]["getters"]
    for name, rust_type in (
        ("business_responses", "Option<Vec<super::frontiers::BusinessRow>>"),
        ("report_frontiers", "Option<Vec<super::frontiers::OrderReportFrontierCore>>"),
    ):
        if name in parent:
            raise ValueError("historical roster unexpectedly contains successor fields")
        parent[name] = dict(rust_type=rust_type, dtype=None, optional=True)
    value["classes"]["OrderReportFrontierCore"] = dict(
        getters={name: dict(dtype=None, optional=name in {"report_id", "committed_operation_id"})
                 for name in FRONTIER_GETTERS}, methods=[])
    value["source_authority"] = ".maturin/q121-16-5/attempt-001/packet-a-native-qualification-02/seal.json"
    value["new_sources"] = ["rust/native_event/src/order_output/frontiers.rs"]
    return value


def check_object(value, class_name, *, actual=False):
    """Only a schema check; native ownership requires separate repeated reads."""
    spec = inventory()["classes"][class_name]
    names = set(spec["getters"]) | set(spec["methods"])
    if actual:
        if type(value).__module__ != "_quantbt_native" or type(value).__name__ != class_name:
            raise ValueError("Packet A native class identity")
        found = {name for name in dir(value) if not name.startswith("_")}
    else:
        found = set(vars(value))
    if found != names:
        raise ValueError("Packet A complete getter roster: " + class_name)
    for name, field in spec["getters"].items():
        member = getattr(value, name)
        if member is None:
            if not field["optional"]:
                raise ValueError("Packet A omitted required getter: " + name)
        elif field["dtype"] is not None and (
            type(member) is not np.ndarray or member.dtype != np.dtype(field["dtype"])
            or member.flags.writeable or np.ma.isMaskedArray(member)
        ):
            raise ValueError("Packet A exact immutable dtype: " + name)
    return names


def check_tree(result):
    native = result.native
    check_object(native, "FinancialReplayOutputCore")
    order = native.order_execution
    check_object(order, "OrderExecutionOutputCore")
    for name, cls in (("algorithms", "AlgorithmExecutionCore"),
                      ("packages", "PackageExecutionCore"), ("liquidity", "LiquidityExecutionCore")):
        child = getattr(order, name)
        if child is not None:
            check_object(child, cls)
    if native.observation_history is not None:
        check_object(native.observation_history, "FinancialObservationOutputCore")
    if order.report_frontiers is not None:
        for row in order.report_frontiers:
            check_object(row, "OrderReportFrontierCore")
    return dict(status="PASS_SOURCE_ROSTER", classes=len(inventory()["classes"]),
                native_ownership="NOT_ESTABLISHED_BY_COLD_SCHEMA")


def verify_artifact_source():
    from ..packet_native.context import Context
    from ..packet_native.register import verify_absolute
    from ..qualify import digest
    seal = verify_absolute(Context(generation="fixture-successor"))
    facts = json.loads((ROOT/"docs/upgrades/q121-16-5/packet_a_native_qualification_result.json").read_bytes())
    artifact = facts["artifact"]
    if artifact["wheel_sha256"] != WHEEL_SHA256 or digest(ROOT/artifact["wheel"]) != WHEEL_SHA256:
        raise ValueError("Packet A qualified artifact changed")
    return dict(source_pins=len(seal["pins"]), wheel_sha256=WHEEL_SHA256)
