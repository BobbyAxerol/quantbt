"""Source-only arithmetic and preservation, no engine or optimizer imports."""
import ast
import hashlib
import json
from pathlib import Path
import subprocess

import pytest

from tools.q121_runtime import runtime_boundfix as fix
from tools.q121_runtime import runtime_pexec as runtime


RUNTIME_SOURCE = "tools/q121_runtime/runtime_pexec.py"
PREIMAGE_COMMIT = "6eba15d986fd28e4fd1347896c85628b295bac1f"
PREIMAGE_SHA256 = "e1bf883092c7770de5d6c9a44e7c0a09648a071d62e6effd0059d2ef82b924b3"
RECOVERY_COMMIT = "9efdcde37e8902dbb96f610b06c5dab7ad1a191e"
RECOVERY_SHA256 = "5e1e4415b441f18c553df764dab18c76dd2f5db0ebc1336affee6f645db5a53d"


def _committed_runtime(commit):
    return subprocess.check_output(["git", "show", f"{commit}:{RUNTIME_SOURCE}"], cwd=runtime.ROOT)


def _function_asts(source):
    return {node.name: ast.dump(node, include_attributes=False)
        for node in ast.parse(source).body if isinstance(node, ast.FunctionDef)}


def test_registered_source_trace_arithmetic():
    proof = fix.trace_proof(runtime._sealed()[0])
    assert proof["places"] == 3 and proof["commands"] == 6 and proof["reports"] == 15
    assert proof["maximum_trace_rows"] == 27
    assert proof["economic_outcomes_measured"] is False


def test_original_rejection_and_caps_are_preserved():
    old = runtime._capture_layout()
    assert old.preflight()["header_bytes"] == 299187
    assert old.preflight()["status"] == "REJECT_OUTPUT_BOUND"
    new = runtime.capture_plan()
    assert new.preflight()["status"] == "DECLARED_WIRE_DOMAIN_FITS"
    assert new.preflight()["header_bytes"] <= 262144
    assert runtime.MAX_HEADER == 262144 and runtime.MAX_ARRAYS == 256
    assert runtime.MAX_PACKET == 4 * 1024**2
    for key in ("array_count", "array_bytes", "expanded_npy_bytes", "archive_bytes"):
        assert old.preflight()[key] == new.preflight()[key]


def test_only_two_non_numeric_sequence_counts_change():
    old, new = runtime._capture_layout(), runtime.capture_plan()
    differences = []
    def visit(a, b, path):
        assert a.kind == b.kind and a.dtype == b.dtype and a.shape == b.shape
        assert a.nullable == b.nullable and a.text_domain == b.text_domain
        assert a.class_name == b.class_name and a.tagged == b.tagged
        if a.maximum != b.maximum:
            differences.append(path)
        assert [n for n, _ in a.fields] == [n for n, _ in b.fields]
        for (name, x), (_, y) in zip(a.fields, b.fields, strict=True):
            visit(x, y, path + "." + name)
        if a.item is not None:
            visit(a.item, b.item, path + "[]")
        else:
            assert b.item is None
    visit(old.root, new.root, "root")
    assert sorted(differences) == ["root.native.order_execution.algorithms.trace_descriptions",
                                    "root.native.order_execution.algorithms.trace_kinds"]
    assert old.masks == new.masks and old.metadata == new.metadata and old.history == new.history


def test_fixture_mutation_does_not_receive_smaller_envelope():
    spec = runtime._sealed()[0]
    spec["request"]["order_bundle"]["profile"]["feedback_latency_ns"] = 1
    with pytest.raises(ValueError, match="unsupported mutation"):
        fix.trace_proof(spec)


def test_17_reused_nodes_are_unchanged_not_rerun():
    lane = runtime.ROOT / ".maturin/q121-16-8/attempt-001/runtime-bounds-source-01"
    roster = json.loads((lane / "remaining-tests.json").read_bytes())
    assert len(roster["reused_nodes"]) == 17 and len(roster["remaining_nodes"]) == 46
    for node, expected in roster["reused_ast_pins"].items():
        filename, name = node.split("::", 1)
        name = name.split("[", 1)[0]
        tree = ast.parse((runtime.ROOT / filename).read_bytes())
        fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name)
        assert hashlib.sha256(ast.dump(fn, include_attributes=False).encode()).hexdigest() == expected


def test_request_oracle_and_non_bound_helpers_do_not_change():
    lane = runtime.ROOT / ".maturin/q121-16-8/attempt-001/runtime-bounds-source-01"
    preimage_path = lane / "original-runtime-pexec.py"
    assert not preimage_path.is_symlink()
    if preimage_path.exists():
        old_source = preimage_path.read_bytes()
    else:
        old_source = _committed_runtime(PREIMAGE_COMMIT)
    assert hashlib.sha256(old_source).hexdigest() == PREIMAGE_SHA256

    current_source = Path(runtime.__file__).read_bytes()
    recovered_source = current_source
    if hashlib.sha256(recovered_source).hexdigest() != RECOVERY_SHA256:
        recovered_source = _committed_runtime(RECOVERY_COMMIT)
    assert hashlib.sha256(recovered_source).hexdigest() == RECOVERY_SHA256

    before = _function_asts(old_source)
    recovered = _function_asts(recovered_source)
    for name, expected in before.items():
        if name != "capture_plan":
            assert recovered[name] == expected, name

    # Later P-EXEC work changed run for diagnostic custody and validate_packet
    # for snapshot tombstones. The source-bound helpers still match recovery.
    current = _function_asts(current_source)
    for name, expected in recovered.items():
        if name not in {"run", "validate_packet"}:
            assert current[name] == expected, name


def test_unknown_installed_bound_is_not_promoted():
    from tools.q121_runtime import runtime_installed
    source = Path(runtime_installed.__file__).read_text()
    assert 'status="HOLD_UNPROVEN_COMPLETE_OUTPUT_BOUND"' in source
    assert "complete_output_upper_bound_proven=False" in source
