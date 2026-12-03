"""Synthetic full-output contracts only; no native/account execution.

The tiny capture fixture narrows synthetic list domains, not any registered
request, profile, trace retention, financial result or production writer cap.
"""
from dataclasses import dataclass, replace
import shutil
from types import SimpleNamespace

import numpy as np
import pytest

from test_combined_closure import reviewed_source_root

from quantbt.backends.financial_observations import FinancialObservationHistory

from tools.q121_runtime.limited165 import combined_output as output
from tools.q121_runtime.limited165.combined_requests import CASES, build
from tools.q121_runtime.limited165.packets import read_packet, write_packet
from tools.q121_runtime.limited165.wire_capture import CapturePlan, ClosedCapture, SIGNED_ALIAS_ERROR, object_layout
from tools.q121_runtime.limited165.wire_schema import Layout, canonical_dtype, measure, roster, validate_roster

def _walk(node, path="native"):
    yield path, node
    for name, child in node.fields:
        yield from _walk(child, path + "." + name)
    if node.item is not None:
        yield from _walk(node.item, path + "[]")


def _at(node, *parts):
    for part in parts:
        node = dict(node.fields)[part]
    return node


def _change(node, path, value):
    if not path:
        return value
    fields = dict(node.fields)
    fields[path[0]] = _change(fields[path[0]], path[1:], value)
    return replace(node, fields=tuple(sorted(fields.items())))


def _small_counts():
    return output.CombinedCounts(commands=1, orders=1, fills=1, reports=1,
        operations=1, postings=1, algorithms=1, algorithm_traces=1, packages=1,
        package_traces=1, legs=1, matches=1, currencies=1, symbols=1,
        positions=1, snapshots=1)


def _synthetic_plan():
    plan = output.build_combined_layout(_small_counts(), metadata=object_layout(),
        risk=output.risk_summary_layout(accounts=1, positions=1, currencies=1,
            scenarios=1, factors=1, horizons=1, commitments=1, actions=1))

    def small(node):
        return replace(node, fields=tuple((name, small(child)) for name, child in node.fields),
            item=None if node.item is None else small(node.item),
            maximum=min(node.maximum, 1) if node.kind == "list" else node.maximum)

    return replace(plan, native=small(plan.native), history=small(plan.history))


def _value(node):
    if node.kind == "array":
        return np.ones(node.shape, dtype=node.dtype)
    if node.kind == "object":
        values = {name: _value(child) for name, child in node.fields}
        if node.class_name is not None:
            for method in roster()["classes"][node.class_name]["methods"]:
                value = values[method]
                values[method] = lambda value=value: value
        return SimpleNamespace(**values) if node.class_name or node.tagged else values
    if node.kind == "tuple":
        return tuple(_value(child) for _, child in node.fields)
    if node.kind == "list":
        return [_value(node.item)] if node.maximum else []
    return {"null": None, "bool": True, "int": 1, "float": 1.0, "str": "x"}[node.kind]


def _result(plan):
    return SimpleNamespace(native=_value(plan.native), metadata=_value(plan.metadata),
                           observation_history=_value(plan.history))


def test_complete_six_class_getter_method_and_dtype_rosters():
    plan = output.build_combined_layout(_small_counts())
    validate_roster(plan.native)
    found = {}
    for _, node in _walk(plan.native):
        if node.class_name is None:
            continue
        spec = roster()["classes"][node.class_name]
        found[node.class_name] = node
        assert set(dict(node.fields)) == set(spec["getters"]) | set(spec["methods"])
        for name, info in spec["getters"].items():
            if info["dtype"] is not None:
                assert dict(node.fields)[name].dtype == canonical_dtype(info["dtype"])
    assert set(found) == set(roster()["classes"])
    summary = _at(plan.native, "risk_summary")
    assert summary.nullable and summary.kind == "object"
    assert {"actual", "projected", "completion_paths", "adverse", "planner"} <= set(dict(summary.fields))
    unit = _at(summary, "actual", "units").item
    assert {"factors", "scenarios", "liquidity", "issues", "position_lots"} <= set(dict(unit.fields))
    assert _at(plan.native, "order_execution", "algorithms", "trace_descriptions").item.maximum == 2048
    assert _at(plan.native, "order_execution", "packages", "trace_reasons").item.nullable


def test_full_synthetic_capture_calls_risk_method_and_retains_all_arrays():
    plan = _synthetic_plan()
    assert plan.preflight()["status"] == "DECLARED_WIRE_DOMAIN_FITS"
    result = _result(plan)
    calls = []
    summary = result.native.risk_summary()
    result.native.risk_summary = lambda: calls.append("risk_summary") or summary
    tree, arrays, complete = ClosedCapture(plan, proof_kind="synthetic_test").capture(result)
    assert complete and calls == ["risk_summary"]
    assert len(arrays) == plan.preflight()["array_count"]
    assert tree["native"]["$object"]["risk_summary"]["actual"]["units"]
    assert all(not array.flags.writeable for array in arrays.values())
    result.native.order_execution.unexpected_getter = 1
    with pytest.raises(ValueError, match="getter roster"):
        ClosedCapture(plan, proof_kind="synthetic_test").capture(result)


def test_raw_and_wrapper_history_alias_occurrences_are_independently_retained(tmp_path):
    plan = _synthetic_plan()
    result = _result(plan)
    shared = np.array([float("nan")], dtype="float64")
    result.native.observation_history.nav = shared
    result.observation_history.buffers["nav"] = shared
    result.native.observation_history.valid = np.array([False])
    result.observation_history.buffers["valid"] = np.array([False])
    capture = ClosedCapture(plan, proof_kind="synthetic_test")
    _, arrays, complete = capture.capture(result)
    assert complete
    left = capture.paths["native.observation_history.nav"]
    right = capture.paths["history.buffers.nav"]
    assert np.isnan(left[0]) and np.isnan(right[0]) and left is not right
    assert not np.shares_memory(left, shared) and not np.shares_memory(right, shared)
    assert sum(array.nbytes for array in arrays.values()) == plan.preflight()["array_bytes"]
    manifest = write_packet(tmp_path / "packet", result, binding={"fixture": "full-six-roster"},
        provenance={"kind": "synthetic_test"}, capture_plan=plan)
    packet = read_packet(tmp_path / "packet", manifest_sha256=manifest["manifest_sha256"])
    assert packet.manifest["complete_output"]
    assert packet.result.native.observation_history.clocks.shape == (4,)
    assert packet.result.observation_history.buffers["clocks"].shape == (1, 4)
    assert np.isnan(packet.result.observation_history.buffers["nav"][0])


@pytest.mark.parametrize("mutation", ["dtype", "shape", "masked", "mask_rows"])
def test_no_cast_truncation_or_mask_alignment_repair(mutation):
    plan = _synthetic_plan()
    result = _result(plan)
    if mutation == "dtype":
        result.native.order_execution.algorithms.task_ids = np.ones(6, dtype="int64")
    elif mutation == "shape":
        result.native.order_execution.packages.package_risk = np.ones(9, dtype="float64")
    elif mutation == "masked":
        result.native.account_nav = np.ma.array([1.0], mask=[True])
    else:
        result.native.order_execution.algorithms.trace_valid = np.ones(5, dtype="bool")
    with pytest.raises(ValueError, match="dtype/upper shape|row mask alignment"):
        ClosedCapture(plan, proof_kind="synthetic_test").capture(result)


def test_signed_reservation_alias_fault_preserves_unsigned_alias():
    plan = _synthetic_plan()
    result = _result(plan)

    class AliasFailure(SimpleNamespace):
        @property
        def reservation_metadata(self):
            raise ValueError(SIGNED_ALIAS_ERROR)

    fields = dict(vars(result.native))
    fields.pop("reservation_metadata")
    result.native = AliasFailure(**fields)
    result.native.reservation_metadata_u64 = np.array([2**63 + 1, 0, 0, 0], dtype="uint64")
    tree, arrays, complete = ClosedCapture(plan, proof_kind="synthetic_test").capture(result)
    assert not complete and len(tree["capture_errors"]) == 1
    assert tree["capture_errors"][0]["path"] == "native.reservation_metadata"
    name = tree["native"]["$object"]["reservation_metadata_u64"]["$array"]
    assert arrays[name][0] == 2**63 + 1


def test_full_committed_partial_and_operation_marker_presence_are_retained():
    plan = _synthetic_plan()
    result = _result(plan)
    error = ValueError("financial order session: Overflow")
    error.quantbt_financial_partial = result.native
    error.failed_operation = 17
    tree, _, _ = ClosedCapture(plan, proof_kind="synthetic_test").capture(result, error)
    assert tree["native"] is not None
    assert tree["exception"]["partial_location"] == "native"
    assert tree["exception"]["attributes"]["failed_operation"] == {"present": True, "value": 17}
    assert tree["exception"]["attributes"]["uncertain_operation"] == {"present": False, "value": None}


def test_legitimate_absent_object_branches_preserve_partial_and_do_not_require_arrays():
    plan = _synthetic_plan()
    result = _result(plan)
    result.native.observation_history = None
    result.native.order_execution = None
    result.observation_history = None
    error = ValueError("financial order session: CommittedOutputIncomplete")
    error.quantbt_financial_partial = result.native
    tree, _, _ = ClosedCapture(plan, proof_kind="synthetic_test").capture(result, error)
    assert tree["native"]["$object"]["observation_history"] is None
    assert tree["native"]["$object"]["order_execution"] is None
    assert tree["observation_history"] is None
    assert tree["exception"]["classification"] == "NATIVE_PARTIAL"
    proof = output.CombinedOutputProof("partial", plan, _small_counts(), ())
    assert not proof.certificate()["complete_output_bound"]


def test_absent_native_no_partial_has_incomplete_capture():
    plan = _synthetic_plan()
    error = ValueError("financial order session: Capacity")
    tree, arrays, complete = ClosedCapture(plan, proof_kind="synthetic_test").capture(None, error)
    assert not complete and not arrays and tree["native"] is None
    assert tree["exception"]["classification"] == "NO_PARTIAL_EXPOSED"


@pytest.mark.parametrize("both_absent", [False, True])
def test_nullable_arrays_do_not_suppress_missing_masks(both_absent):
    plan = _synthetic_plan()
    result = _result(plan)
    result.native.order_execution.algorithms.trace_valid = None
    if both_absent:
        result.native.order_execution.algorithms.trace_values = None
    with pytest.raises(ValueError, match="row mask alignment"):
        ClosedCapture(plan, proof_kind="synthetic_test").capture(result)


def test_exact_public_history_dataclass_is_captured_with_flat_and_reshaped_domains():
    plan = _synthetic_plan()
    result = _result(plan)
    result.observation_history = FinancialObservationHistory(**vars(result.observation_history))
    capture = ClosedCapture(plan, proof_kind="synthetic_test")
    tree, _, complete = capture.capture(result)
    assert complete and tree["observation_history"]["$object"]["header"]["issues"]
    assert capture.paths["native.observation_history.clocks"].shape == (4,)
    assert capture.paths["history.buffers.clocks"].shape == (1, 4)
    assert capture.paths["history.buffers.wallet_counts"].shape == (1, 7)


def test_custom_history_dataclass_is_not_accepted_as_the_public_type():
    plan = _synthetic_plan()
    result = _result(plan)

    @dataclass
    class History:
        buffers: dict
        header: dict

    result.observation_history = History(**vars(result.observation_history))
    with pytest.raises(ValueError, match="closed mapping/object"):
        ClosedCapture(plan, proof_kind="synthetic_test").capture(result)


def test_unknown_overflow_and_unregistered_exception_domains_fail_closed():
    unknown = output.build_combined_layout(_small_counts())
    assert unknown.preflight()["status"] == "HOLD_OUTPUT_BOUND"
    with pytest.raises(ValueError, match="unknown/oversized"):
        ClosedCapture(unknown, proof_kind="synthetic_test")
    huge = output.build_combined_layout(replace(_small_counts(), postings=2**30), metadata=object_layout())
    assert huge.preflight()["status"] == "REJECT_OUTPUT_BOUND"
    with pytest.raises(ValueError, match="unknown/oversized"):
        ClosedCapture(huge, proof_kind="synthetic_test")
    plan = _synthetic_plan()
    with pytest.raises(ValueError, match="unregistered"):
        ClosedCapture(plan, proof_kind="synthetic_test").capture(_result(plan), RuntimeError("not a native code"))
    with pytest.raises(ValueError, match="natural counts"):
        replace(_small_counts(), reports=True)


@pytest.mark.parametrize("case_id", CASES)
def test_registered_requests_never_promote_caps_or_templates_to_source_certificates(case_id, reviewed_source_root):
    request = build(case_id)
    proof = output.plan_for_combined(request, case_id=case_id, root=reviewed_source_root)
    certificate = proof.certificate()
    assert not certificate["source_failures"]
    assert certificate["request_sha256"]
    assert certificate["status"] == "HOLD_OUTPUT_BOUND"
    assert not certificate["complete_output_bound"] and not certificate["actual_source_certified"]
    assert certificate["native_execution"] == "NOT_AUTHORIZED"
    assert {"scheduler_total_and_clock_fanout", "observation_complete", "formatted_strings",
        "exception_publication"} <= set(certificate["unresolved"])
    terms = {term["name"]: term for term in certificate["terms"]}
    assert terms["metadata"]["status"] == "SOURCE_FORMULA"
    assert terms["algorithm_debug_string"]["upper"] == 2048
    assert terms["history_wrapper_capture"]["status"] == "SOURCE_FORMULA"
    assert terms["partial_nullable_masks"]["status"] == "SOURCE_FORMULA"
    assert proof.counts.snapshots == 1024
    assert proof.counts.algorithm_traces == 8 * (6 if case_id == "D01N" else 32) + 32
    assert proof.counts.package_traces == (0 if case_id == "D01N" else 8 * 256 + 32)
    assert measure(proof.capture_plan.history)[2] > 0
    assert proof.capture_plan.metadata.kind == "object"
    assert proof.capture_plan.preflight()["status"] in {"DECLARED_WIRE_DOMAIN_FITS", "REJECT_OUTPUT_BOUND"}


def test_request_mutation_is_not_accepted_on_matching_cardinalities(reviewed_source_root):
    request = build("D04")
    changed = replace(request, financial=replace(request.financial, as_of=99))
    with pytest.raises(ValueError, match="IDENTITY_CHANGED"):
        output.plan_for_combined(changed, case_id="D04", root=reviewed_source_root)


def test_source_pin_invalidation_removes_plan_before_request_qualification(tmp_path, reviewed_source_root):
    names = set(output.source_pins(reviewed_source_root)) | {output.DESIGN}
    for name in names:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(reviewed_source_root / name, target)
    assert output.verify_sources(tmp_path) == ()
    path = tmp_path / "rust/native_event/src/order_output/algorithms.rs"
    path.write_bytes(path.read_bytes() + b"\n// changed source\n")
    proof = output.plan_for_combined(object(), case_id="D04", root=tmp_path)
    assert proof.capture_plan is None and proof.counts is None
    assert proof.certificate()["unresolved"] == ["source_pins"]
    assert proof.source_failures == ("rust/native_event/src/order_output/algorithms.rs",)


def test_source_changes_after_planning_invalidate_the_certificate(monkeypatch, reviewed_source_root):
    proof = output.CombinedOutputProof("synthetic", _synthetic_plan(), _small_counts(), (),
                                     source_root=reviewed_source_root)
    assert not proof.certificate()["source_failures"]
    monkeypatch.setattr(output, "verify_sources", lambda root: ("changed-source.rs",))
    record = proof.certificate()
    assert record["source_failures"] == ["changed-source.rs"]
    assert record["declared_wire_domain"] is None and record["counts"] is None
    assert record["status"] == "HOLD_OUTPUT_BOUND"


def test_historical_pins_hold_current_checkout_before_request_qualification():
    proof = output.plan_for_combined(object(), case_id="D04")
    record = proof.certificate()
    assert "src/quantbt/endpoint.py" in record["source_failures"]
    assert record["unresolved"] == ["source_pins"]
    assert proof.capture_plan is None and proof.counts is None
    assert record["status"] == "HOLD_OUTPUT_BOUND"
    assert not record["actual_source_certified"] and not record["complete_output_bound"]
    assert record["native_execution"] == "NOT_AUTHORIZED"


def test_declared_wire_fit_cannot_clear_proof_holds():
    proof = output.CombinedOutputProof("synthetic", _synthetic_plan(), _small_counts(), (
        output.ProofTerm("missing_source_fact", "not yet proved", None, "HOLD", ()),))
    record = proof.certificate()
    assert record["declared_wire_domain"]["status"] == "DECLARED_WIRE_DOMAIN_FITS"
    assert record["status"] == "HOLD_OUTPUT_BOUND" and not record["actual_source_certified"]
