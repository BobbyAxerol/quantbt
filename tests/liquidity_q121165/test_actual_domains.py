"""Fixed schema tuples and source-count declarations stay bounded and cold."""
from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from tools.q121_runtime.limited165.actual_counts import CaseCounts
from tools.q121_runtime.limited165.actual_domains import domain, fixed, plan_for, static_reference
from tools.q121_runtime.limited165.wire_capture import CapturePlan, ClosedCapture
from tools.q121_runtime.limited165.wire_schema import Layout, measure
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_fixed_schema_tuple_uses_per_position_domains_not_largest_homogeneous_item():
    node = domain(["field", "uint64", 2, ["left", "right"]])
    assert node.kind == "tuple" and measure(node)[0] is not None
    plan = CapturePlan(Layout("object", fields=(("schema", node),)), Layout("object"))
    value = SimpleNamespace(native={"schema": ["field", "uint64", 2, ["left", "right"]]},
                            metadata={}, observation_history=None)
    tree, arrays, complete = ClosedCapture(plan, proof_kind="synthetic_test").capture(value)
    assert complete and not arrays and tree["native"] == value.native
    value.native["schema"].append("extra")
    with pytest.raises(ValueError, match="fixed tuple arity"):
        ClosedCapture(plan, proof_kind="synthetic_test").capture(value)


def test_fixed_tuple_rejects_ambiguous_labels():
    with pytest.raises(ValueError, match="fixed tuple fields"):
        Layout("tuple", fields=(("one", Layout("null")),))


def test_tuple_arrays_remain_immutable_and_alias_occurrences_are_counted():
    node = fixed((Layout("array", dtype="int64", shape=(2,)),)*2)
    p = CapturePlan(Layout("object", fields=(("items", node),)), Layout("object"))
    a = np.array([1, 2], dtype="int64")
    _, arrays, complete = ClosedCapture(p, proof_kind="synthetic_test").capture(
        SimpleNamespace(native={"items": (a, a)}, metadata={}, observation_history=None))
    assert complete and len(arrays) == 2
    assert all(not v.flags.writeable and not np.shares_memory(a, v) for v in arrays.values())
    assert p.preflight()["array_bytes"] == 32


def test_saved_schema_reference_is_not_an_execution_or_a_native_certificate():
    value = static_reference(ROOT)
    assert value["native"]["type"] == "FinancialReplayOutputCore"
    c = CaseCounts(3, 7, 10, 13, 33, 8035, 2048, 39952, 33, 6)
    plan = plan_for(c, ROOT)
    record = plan.preflight()
    assert record["status"] in {"DECLARED_WIRE_DOMAIN_FITS", "REJECT_OUTPUT_BOUND"}
    assert not record["actual_source_certified"]
    assert record["array_count"] > 100 and record["array_bytes"] >= 8035*9*8+2048*66
    assert dict(plan.native.fields)["observation_history"].kind == "null"
    assert dict(plan.native.fields)["risk_summary"].kind == "null"
    assert plan.identity != replace(plan, metadata=Layout("object")).identity


def test_unknown_schema_still_holds():
    p = CapturePlan(Layout("object", fields=(("schema", Layout("unknown")),)), Layout("object"))
    assert p.preflight()["status"] == "HOLD_OUTPUT_BOUND"
