"""Source/synthetic literal contracts only; parent seals before running these."""
from dataclasses import replace
from pathlib import Path
import shutil

import pytest

from test_combined_closure import reviewed_source_root

from tools.q121_runtime.limited165 import combined_literals as literals
from tools.q121_runtime.limited165.combined_output import CombinedCounts, build_combined_layout
from tools.q121_runtime.limited165.wire_capture import ClosedCapture, object_layout
from tools.q121_runtime.limited165.wire_schema import Layout, canonical_dtype, roster, validate_roster

def _plan():
    return build_combined_layout(CombinedCounts(commands=1, orders=1, fills=1,
        reports=1, operations=1, postings=1, algorithms=1, algorithm_traces=1,
        packages=1, package_traces=1, legs=1, matches=1, currencies=1,
        symbols=1, positions=1, snapshots=1), metadata=object_layout(), risk=Layout("null"))


def _walk(node, path=()):
    yield path, node
    for name, child in node.fields:
        yield from _walk(child, (*path, name))
    if node.item is not None:
        yield from _walk(node.item, (*path, "[]"))


def _classes(plan):
    return {node.class_name: node for _, node in _walk(plan.native) if node.class_name}


def _at(node, *path):
    for name in path:
        node = dict(node.fields)[name]
    return node


def _change(node, path, value):
    if not path:
        return value
    return replace(node, fields=tuple((name, _change(child, path[1:], value)
        if name == path[0] else child) for name, child in node.fields))


def _assert_domain(node, value):
    if type(value) is str:
        assert node.kind == "str" and node.maximum == len(value.encode("utf-8"))
        assert node.text_domain == "printable_ascii"
    elif type(value) is int:
        assert node.kind == "int" and abs(value) < 2**node.maximum
        assert node.maximum == max(1, value.bit_length())
    else:
        assert type(value) is tuple and node.kind == "tuple"
        assert len(node.fields) == len(value)
        for (_, child), item in zip(node.fields, value, strict=True):
            _assert_domain(child, item)


def test_reviewed_source_pins_and_no_payload_witness_reads(monkeypatch, reviewed_source_root):
    plan = _plan()
    read = Path.read_bytes
    seen = set()
    assert not any(name.startswith((".maturin/", "docs/")) for name in literals.SOURCE_PINS)
    # CapturePlan also validates against the tracked, digest-checked roster.
    tracked_roster = literals.ROOT / "tools/q121_runtime/limited165/actual_roster.json"
    allowed = {reviewed_source_root / name for name in literals.SOURCE_PINS} | {tracked_roster}

    def source_only(path):
        assert path in allowed, path
        seen.add(path)
        return read(path)

    monkeypatch.setattr(Path, "read_bytes", source_only)
    literals.tighten_static_layout(plan, root=reviewed_source_root)
    assert seen == allowed


def test_fixed_schemas_have_exact_per_value_lengths_and_all_six_rosters(reviewed_source_root):
    before = _plan()
    after = literals.tighten_static_layout(before, root=reviewed_source_root)
    validate_roster(after.native)
    old, new = _classes(before), _classes(after)
    assert set(new) == set(roster()["classes"]) and len(new) == 6
    for key, value in literals.STATIC_VALUES.items():
        class_name, name = key
        node = _at(new[class_name], name)
        _assert_domain(node, value)
        assert node.nullable == _at(old[class_name], name).nullable
    assert tuple(len(rows) for rows in (literals.ORDER_ARRAY_SCHEMA,
        literals.ALGORITHM_ARRAY_SCHEMA, literals.PACKAGE_ARRAY_SCHEMA,
        literals.LIQUIDITY_ARRAY_SCHEMA)) == (75, 10, 19, 8)
    assert len(literals.ORDER_ENUM_SCHEMA) == 12


def test_all_schema_names_dtypes_and_widths_match_the_source_roster():
    classes = roster()["classes"]
    tables = {
        "OrderExecutionOutputCore": literals.ORDER_ARRAY_SCHEMA,
        "AlgorithmExecutionCore": literals.ALGORITHM_ARRAY_SCHEMA,
        "PackageExecutionCore": literals.PACKAGE_ARRAY_SCHEMA,
        "LiquidityExecutionCore": literals.LIQUIDITY_ARRAY_SCHEMA,
    }
    for class_name, rows in tables.items():
        getters = classes[class_name]["getters"]
        assert {name for name, _, _, _ in rows} == {
            name for name, spec in getters.items() if spec["dtype"] is not None}
        assert len({row[0] for row in rows}) == len(rows)
        for name, dtype, width, columns in rows:
            assert canonical_dtype(dtype) == canonical_dtype(getters[name]["dtype"])
            assert width == len(columns) and width > 0
    assert literals.ORDER_ARRAY_SCHEMA[0][0] == "command_ids"
    assert literals.ORDER_ARRAY_SCHEMA[14][0] == "order_ids"
    assert literals.ORDER_ARRAY_SCHEMA[31][0] == "instrument_revisions"
    assert literals.ORDER_ARRAY_SCHEMA[46][0] == "report_ids"
    assert literals.ORDER_ARRAY_SCHEMA[63][0] == "account_report_ids"
    assert literals.ORDER_ARRAY_SCHEMA[68][0] == "definition_keys"
    assert literals.ORDER_ENUM_SCHEMA[0][1][-1] == (10, "Expired")


def test_only_catalogued_fields_change_and_all_dynamic_domains_survive(reviewed_source_root):
    before = _plan()
    after = literals.tighten_static_layout(before, root=reviewed_source_root)
    assert after.metadata is before.metadata and after.history is before.history
    assert after.masks is before.masks and after.wheel_sha256 == before.wheel_sha256
    for class_name, old in _classes(before).items():
        new = _classes(after)[class_name]
        assert tuple(name for name, _ in new.fields) == tuple(name for name, _ in old.fields)
        assert new.nullable == old.nullable
        for name, child in old.fields:
            if child.class_name is None and (class_name, name) not in (
                    set(literals.STATIC_VALUES) | set(literals.FINITE_LABELS)):
                assert _at(new, name) == child
    assert _classes(after)["FinancialObservationOutputCore"] == _classes(before)["FinancialObservationOutputCore"]
    assert dict(after.root.fields)["exception"] == dict(before.root.fields)["exception"]
    assert dict(after.root.fields)["capture_errors"] == dict(before.root.fields)["capture_errors"]
    assert literals.tighten_static_layout(after, root=reviewed_source_root) == after


def test_finite_labels_preserve_list_counts_and_optional_items(reviewed_source_root):
    before = _plan()
    old = _classes(before)
    new = _classes(literals.tighten_static_layout(before, root=reviewed_source_root))
    for (class_name, name), labels in literals.FINITE_LABELS.items():
        source, node = _at(old[class_name], name), _at(new[class_name], name)
        while source.kind == "list":
            assert node.kind == "list" and node.maximum == source.maximum
            assert node.nullable == source.nullable
            source, node = source.item, node.item
        assert node.maximum == max(len(label.encode("utf-8")) for label in labels)
        assert node.text_domain == "printable_ascii" and node.nullable == source.nullable
    assert ("AlgorithmExecutionCore", "child_roles") not in literals.FINITE_LABELS
    assert ("AlgorithmExecutionCore", "trace_descriptions") not in literals.FINITE_LABELS
    assert not any(name in {"reasons", "trace_reasons", "report_reasons", "issues"}
                   for _, name in literals.FINITE_LABELS)


def test_unknown_getters_metadata_and_errors_do_not_become_closed(reviewed_source_root):
    plan = _plan()
    node = _change(plan.native, ("order_execution", "array_schema"), Layout("unknown"))
    node = _change(node, ("order_execution", "algorithms", "known_status"), Layout("unknown"))
    plan = replace(plan, native=node, metadata=Layout("unknown"))
    after = literals.tighten_static_layout(plan, root=reviewed_source_root)
    assert _at(after.native, "order_execution", "array_schema").kind == "unknown"
    assert _at(after.native, "order_execution", "algorithms", "known_status").kind == "unknown"
    assert after.metadata.kind == "unknown"
    assert after.preflight()["status"] == "HOLD_OUTPUT_BOUND"


def test_nested_unknown_static_domains_survive_and_smaller_caps_are_not_raised(reviewed_source_root):
    plan = _plan()
    schema = _at(plan.native, "order_execution", "array_schema")
    node = _change(plan.native, ("order_execution", "array_schema"),
                   replace(schema, item=Layout("unknown")))
    after = literals.tighten_static_layout(replace(plan, native=node), root=reviewed_source_root)
    assert _at(after.native, "order_execution", "array_schema").item.kind == "unknown"
    node = _change(plan.native, ("order_execution", "array_schema"), replace(schema, maximum=1))
    with pytest.raises(ValueError, match="contradictory static schema layout"):
        literals.tighten_static_layout(replace(plan, native=node), root=reviewed_source_root)


def test_header_reduces_without_changing_arrays_or_wire_limits(reviewed_source_root):
    before = _plan()
    after = literals.tighten_static_layout(before, root=reviewed_source_root)
    wide, tight = before.preflight(), after.preflight()
    assert tight["header_bytes"] < wide["header_bytes"]
    assert all(tight[key] == wide[key] for key in (
        "array_bytes", "array_count", "expanded_npy_bytes", "archive_bytes"))
    assert not tight["actual_source_certified"]
    assert tight["status"] == "DECLARED_WIRE_DOMAIN_FITS"


def test_full_static_values_are_captured_not_trimmed_and_overflow_rejects(reviewed_source_root):
    plan = literals.tighten_static_layout(_plan(), root=reviewed_source_root)
    capture = ClosedCapture(plan, proof_kind="synthetic_test")
    classes = _classes(plan)
    for (class_name, name), value in literals.STATIC_VALUES.items():
        node = _at(classes[class_name], name)
        result = capture.value(node, value)
        assert len(result) == len(value)
        assert result[-1] is not None
        with pytest.raises(ValueError, match="fixed tuple arity"):
            capture.value(node, value[:-1])
        with pytest.raises(ValueError, match="fixed tuple arity"):
            capture.value(node, (*value, value[-1]))
    scalar = _at(classes["OrderExecutionOutputCore"], "array_schema", "0", "0")
    with pytest.raises(ValueError, match="scalar domain"):
        capture.value(scalar, "x" * (scalar.maximum + 1))
    with pytest.raises(ValueError):
        capture.value(scalar, "\n")


def test_every_changed_or_missing_source_invalidates_without_digest_refresh(tmp_path, reviewed_source_root):
    plan = _plan()
    for name in literals.SOURCE_PINS:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(reviewed_source_root / name, target)
    assert literals.verify_sources(tmp_path) == ()
    for name in literals.SOURCE_PINS:
        target = tmp_path / name
        original = target.read_bytes()
        target.write_bytes(original + b"\n// unreviewed source change\n")
        assert literals.verify_sources(tmp_path) == (name,)
        with pytest.raises(ValueError, match="combined literal source pins"):
            literals.tighten_static_layout(plan, root=tmp_path)
        target.write_bytes(original)
    missing = next(iter(literals.SOURCE_PINS))
    (tmp_path / missing).unlink()
    assert literals.verify_sources(tmp_path) == (missing,)


def test_source_symlink_is_not_a_reviewed_regular_source(tmp_path, reviewed_source_root):
    name = next(iter(literals.SOURCE_PINS))
    target = tmp_path / name
    target.parent.mkdir(parents=True)
    target.symlink_to(reviewed_source_root / name)
    assert name in literals.verify_sources(tmp_path)
    with pytest.raises(ValueError, match="combined literal source pins"):
        literals.tighten_static_layout(_plan(), root=tmp_path)
