"""Independent indent/escaping byte oracles, no engine execution."""
import json
from types import SimpleNamespace as NS

import numpy as np
import pytest

from tools.q121_runtime.limited165.wire_schema import Layout, measure, wire_bounds
from tools.q121_runtime.limited165.wire_capture import CapturePlan, ClosedCapture, object_layout
from tools.q121_runtime.limited165.wire_pretty import pretty_upper

from test_combined_closure import reviewed_source_root


@pytest.mark.parametrize("node,value", (
    (Layout("str", maximum=5), '\\"\n\u00e9'),
    (Layout("str", maximum=7), "\u65e5\U0001f680"),
    (Layout("tuple", fields=(("0", Layout("int", maximum=8)), ("1", Layout("null")))), [-127, None]),
    (Layout("list", maximum=5, item=Layout("list", maximum=0, item=Layout("null"))), [[], [], [], [], []]),
    (object_layout(empty=object_layout(), text=Layout("str", maximum=3)), {"empty": {}, "text": 'a"\\'}),
    (Layout("object", fields=(("x", Layout("bool")),), tagged=True), {"$object": {"x": True}}),
    (Layout("object", nullable=True), None),
))
def test_indent2_upper_matches_independent_json(node, value):
    raw = (json.dumps(value, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()
    assert len(raw) <= pretty_upper(node)+1


def test_array_placeholder_and_aliases_not_dropped():
    node = Layout("array", dtype="int64", shape=(3,))
    plan = CapturePlan(object_layout(a=node, b=node), object_layout(), header_mode="indent2_v1")
    values = np.frombuffer(np.array([1, 2, 3], dtype="int64").tobytes(), dtype="int64")
    root, arrays, complete = ClosedCapture(plan, proof_kind="synthetic_test").capture(
        NS(native=dict(a=values, b=values), metadata={}, observation_history=None))
    assert complete and len(arrays) == 2
    assert len((json.dumps(root, indent=2, sort_keys=True)+"\n").encode()) <= plan.preflight()["header_bytes"]


@pytest.mark.parametrize("value", ['a"b', "a\\b", '"\\', "abcd"])
def test_two_escape_domain_keeps_raw_values(value):
    node = Layout("str", maximum=4, text_domain="printable_ascii_2escapes")
    plan = CapturePlan(object_layout(x=node), object_layout(), header_mode="indent2_v1")
    root, _, _ = ClosedCapture(plan, proof_kind="synthetic_test").capture(
        NS(native=dict(x=value), metadata={}, observation_history=None))
    assert root["native"]["x"] == value
    assert len(json.dumps(value).encode()) <= measure(node)[0]


@pytest.mark.parametrize("value", ['"\\"', "\n", "\u00e9"])
def test_escape_domain_rejects_rather_than_truncates(value):
    node = Layout("str", maximum=8, text_domain="printable_ascii_2escapes")
    plan = CapturePlan(object_layout(x=node), object_layout())
    with pytest.raises(ValueError, match="ASCII"):
        ClosedCapture(plan, proof_kind="synthetic_test").capture(
            NS(native=dict(x=value), metadata={}, observation_history=None))


def test_default_bound_is_bitwise_legacy_formula_and_policy_is_identified():
    plan = CapturePlan(object_layout(x=Layout("str", maximum=5)), object_layout())
    compact, nodes, _, _, _, depth = measure(plan.root)
    assert plan.preflight()["header_bytes"] == compact+nodes*(2*depth+8)+2
    precise = CapturePlan(plan.native, plan.metadata, header_mode="indent2_v1")
    assert precise.identity != plan.identity
    assert wire_bounds(plan.root) == wire_bounds(plan.root, header_mode="legacy")
    with pytest.raises(ValueError, match="header bound policy"):
        wire_bounds(plan.root, header_mode="unregistered")


def test_lossless_guard_metadata_compression(tmp_path, monkeypatch):
    from tools.q121_runtime import actual165_control as control
    monkeypatch.setattr(control, "SUCCESSOR", NS(COMPRESSED_RESULTS=True))
    value = dict(status="FAIL_RETAINED", values=[1, 2, 3], reason="keep full history")
    path = tmp_path/"result.json"
    control.save(path, value)
    assert path.with_name("result.json.gz").is_file() and not path.exists()
    assert control.load(path) == value
    path.write_text("{}")
    with pytest.raises(ValueError, match="AMBIGUOUS_METADATA_ENCODING"):
        control.load(path)


@pytest.mark.parametrize("case", ["D04", "D06", "D08"])
def test_only_nonatomic_trade_trace_reasons_are_null(case, reviewed_source_root):
    from tools.q121_runtime.limited165.combined_closure import plan_for
    from tools.q121_runtime.limited165.combined_requests import build
    proof = plan_for(build(case), case_id=case, root=reviewed_source_root)
    orders = dict(proof.capture_plan.native.fields)["order_execution"]
    assert dict(orders.fields)["command_early_rejections"].item.maximum == 36
    assert dict(orders.fields)["report_reasons"].item.maximum == 128
    package = dict(orders.fields)["packages"]
    reasons = dict(package.fields)["trace_reasons"]
    if case in {"D06", "D07"}:
        assert reasons.item.kind == "str" and reasons.item.maximum == 128
    else:
        assert reasons.item.kind == "null" and reasons.maximum > 0
