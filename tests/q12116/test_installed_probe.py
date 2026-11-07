"""Focused harness controls; the parent separately runs real installed consumers.

No wheel build, install, checkout production import or financial study here.
Execution belongs to the parent's admitted serial test lane.
"""
import copy
import importlib.util
import json
import math
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import numpy as np
import pytest


SCRIPT = Path(__file__).resolve().parents[2] / "tools/q121_runtime/installed16_probe.py"
SPEC = importlib.util.spec_from_file_location("_q12116_probe_unit", SCRIPT)
probe = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(probe)


def native(**changes):
    values = dict(__version__="0.4.4", version=lambda: "0.4.4",
                  api_version=lambda: "0.4", core_abi_version=lambda: "0.5")
    values.update(changes)
    return SimpleNamespace(**values)


def test_legacy_result_snapshot_keeps_absent_costs_unavailable_not_zero():
    result = SimpleNamespace(equity=[100., 99.], returns=[0., -.01], positions=[0., 1.])
    snapshot = probe.financial_snapshot(result)
    assert snapshot["equity"] == result.equity
    assert snapshot["fees"] == snapshot["funding"] == {"status": "NOT_RETAINED"}
    result.fees = [0., 1.]
    assert probe.financial_snapshot(result)["fees"] == {"status": "RETAINED", "values": [0., 1.]}


def test_completed_result_gets_new_report_witness_without_backdating_inputs():
    from quantbt.diagnostics import AccessPolicy, AccessWitness
    access = AccessPolicy("input", ("synthetic",), ("m",), 25, "selection")
    witness = AccessWitness("m", "synthetic", 0, 10, 20)
    policy, completed = probe.completed_report_rights(access, witness,
        {"chronology": {"first_trial_ns": 30}}, 40)
    assert policy.purpose == "diagnostic" and policy.cutoff_ns == 40
    assert completed.ready_ns == 40 and completed.start_ns == witness.start_ns
    assert access.cutoff_ns == 25 and access.purpose == "selection" and witness.ready_ns == 20
    with pytest.raises(ValueError, match="cannot predate"):
        probe.completed_report_rights(access, witness, {"chronology": {"first_trial_ns": 30}}, 29)


def descriptor():
    return {**probe.EXPECTED_DESCRIPTOR, "required_capabilities": ["q121.numeric.v1"]}


def product_descriptor():
    return dict(descriptor_version="native-event-product-v1",
                product_registry_fingerprint="a" * 64,
                lifecycle_registry_fingerprint="b" * 64,
                core_package_version="1.2.1", native_package_version="0.4.4",
                native_protocol_min=1, native_protocol_max=1,
                command_abi="full-command-v1", result_abi="native-event-result-v1",
                trace_schema="canonical-execution-trace-v1", strategy_ir="unit-control-v1")


def financial_native(**changes):
    def do_not_execute(*args, **kwargs):
        raise AssertionError("transport validation must not execute finance")

    values = {**probe.FINANCIAL_COMPONENT_SCHEMAS, "run_financial_account_v1": do_not_execute,
              "product_descriptor": product_descriptor}
    values.update(changes)
    return native(**values)


def test_core_distribution_is_engine_not_import_module_name():
    assert probe.CORE_DISTRIBUTION == "quantbt-engine"


def test_extreme_interval_proof_retains_finite_log_difference_and_null_reason():
    expected = math.log(1e-200) - math.log(1e200)
    proof = probe.extreme_interval_proof(SimpleNamespace(log_return=expected, log_reason=None))
    assert proof["log_return"] == proof["expected_log_return"] == expected
    assert proof["log_reason"] is None and proof["absolute_error"] == 0
    assert len(proof["sha256"]) == 64


@pytest.mark.parametrize("log_return,reason", ((None, None), (float("-inf"), None),
    (0., None), (math.log(1e-200) - math.log(1e200), "NONPOSITIVE_GROSS_RETURN")))
def test_extreme_interval_proof_rejects_missing_wrong_or_mislabeled_log(log_return, reason):
    with pytest.raises(ValueError, match="exact_interval"):
        probe.extreme_interval_proof(SimpleNamespace(log_return=log_return, log_reason=reason))


def test_financial_transport_checks_actual_entrypoint_schemas_and_product_without_execution():
    value = financial_native()
    assert not hasattr(value, "q121_boundary_descriptor")
    proof = probe.validate_financial_transport(value, product_descriptor())
    assert proof["entrypoint"] == "run_financial_account_v1"
    assert proof["component_schemas"] == {
        "FINANCIAL_CARRY_SCHEMA_VERSION": 1, "FINANCIAL_PRODUCT_SCHEMA_VERSION": 1,
        "FINANCIAL_RISK_SCHEMA_VERSION": 1, "ORDER_EXECUTION_SCHEMA_VERSION": 1,
        "LIQUIDITY_EXECUTION_SCHEMA_VERSION": 1, "ORDER_ALGORITHMS_SCHEMA_VERSION": 1,
        "PACKAGE_EXECUTION_SCHEMA_VERSION": 1, "ORDER_EFFECTIVE_RULES_SCHEMA_VERSION": 1,
        "FUNDING_ENTITLEMENT_HISTORY_SCHEMA_VERSION": 1,
    }
    assert proof["product_descriptor"] == product_descriptor()
    assert proof["product_descriptor_sha256"] == proof["expected_product_descriptor_sha256"]


@pytest.mark.parametrize("schema", tuple(probe.FINANCIAL_COMPONENT_SCHEMAS))
@pytest.mark.parametrize("advertised", (None, 0, 2, True, "1"))
def test_financial_transport_rejects_each_missing_or_incompatible_component(schema, advertised):
    with pytest.raises(ValueError, match="component schema mismatch: " + schema):
        probe.validate_financial_transport(financial_native(**{schema: advertised}), product_descriptor())


@pytest.mark.parametrize("field", tuple(product_descriptor()))
def test_financial_product_descriptor_matches_each_core_field_exactly(field):
    value = product_descriptor()
    value[field] = "wrong"
    with pytest.raises(ValueError, match="differs from core"):
        probe.validate_financial_transport(financial_native(product_descriptor=lambda: value), product_descriptor())


@pytest.mark.parametrize("changes", (
    dict(run_financial_account_v1=None), dict(product_descriptor=None),
    dict(product_descriptor=lambda: None), dict(product_descriptor=lambda: {**product_descriptor(), "extra": 1}),
))
def test_financial_transport_does_not_guess_missing_entrypoint_or_product_descriptor(changes):
    with pytest.raises(ValueError):
        probe.validate_financial_transport(financial_native(**changes), product_descriptor())


def test_absent_canonical_reader_requires_real_structured_rejection_not_a_fabricated_descriptor():
    request = SimpleNamespace(request_schema="quantbt.execution_request.q121.v1")
    value = financial_native()

    class Rejection(ValueError):
        code = "SCHEMA_HANDSHAKE_REQUIRED"

    def reject(actual_request, actual_native):
        assert actual_request is request and actual_native is value
        raise Rejection("canonical envelope not supported")

    proof = probe.canonical_reader_status(value, request, reject)
    assert proof["status"] == "NOT_SUPPORTED"
    assert proof["rejection_code"] == "SCHEMA_HANDSHAKE_REQUIRED"
    assert proof["descriptor_present"] is False
    assert proof["financial_transport_capability_inferred"] is False
    assert "descriptor" not in proof and "handshake_fingerprint" not in proof
    assert not hasattr(value, "q121_boundary_descriptor")


def test_absent_canonical_reader_cannot_silently_succeed():
    with pytest.raises(ValueError, match="absent canonical native reader was accepted"):
        probe.canonical_reader_status(financial_native(), object(), lambda *args: "fake-success")


def test_absent_canonical_reader_rejects_unrelated_unstructured_failure():
    def reject(*args):
        raise ValueError("some unrelated failure")

    with pytest.raises(ValueError, match="unexpected rejection"):
        probe.canonical_reader_status(financial_native(), object(), reject)


def test_absolute_script_help_needs_no_bootstrap_or_production_import():
    code = """
import importlib.abc, runpy, sys
class Block(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split('.')[0] in {'quantbt', '_quantbt_native', 'quantbt_native', 'numpy', 'pandas'}:
            raise AssertionError('eager consumer dependency: ' + fullname)
sys.meta_path.insert(0, Block())
sys.argv = [sys.argv[1], '--help']
runpy.run_path(sys.argv[0], run_name='__main__')
"""
    result = subprocess.run([sys.executable, "-I", "-c", code, str(SCRIPT)],
                            capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stderr
    assert all(option in result.stdout for option in ("--target", "--output", "--work"))


def test_versions_pin_modules_distributions_and_native_api_abi_independently():
    actual = probe.require_versions(SimpleNamespace(__version__="1.2.1"), native(), "1.2.1", "0.4.4")
    assert actual["core_module"] == actual["core_distribution"] == "1.2.1"
    assert actual["native_module"] == actual["native_function"] == actual["native_distribution"] == "0.4.4"


@pytest.mark.parametrize("field", ("core_module", "core_distribution", "native_module", "native_function",
                                   "native_distribution", "native_api", "core_abi"))
def test_version_mismatch_fails_each_independent_field(field):
    core = SimpleNamespace(__version__="wrong" if field == "core_module" else "1.2.1")
    changes = {"native_module": dict(__version__="wrong"),
               "native_function": dict(version=lambda: "wrong"),
               "native_api": dict(api_version=lambda: "wrong"),
               "core_abi": dict(core_abi_version=lambda: "wrong")}
    with pytest.raises(ValueError, match="version/API/ABI mismatch"):
        probe.require_versions(core, native(**changes.get(field, {})),
                               "wrong" if field == "core_distribution" else "1.2.1",
                               "wrong" if field == "native_distribution" else "0.4.4")


def test_version_label_does_not_manufacture_q121_handshake():
    with pytest.raises(ValueError, match="SCHEMA_HANDSHAKE_REQUIRED"):
        probe.validate_descriptor(native())


@pytest.mark.parametrize("field", tuple(probe.EXPECTED_DESCRIPTOR))
def test_descriptor_rejects_each_schema_api_abi_mismatch(field):
    value = descriptor()
    value[field] = "wrong"
    with pytest.raises(ValueError, match="SCHEMA_VERSION_MISMATCH: " + field):
        probe.validate_descriptor(native(q121_boundary_descriptor=lambda: value))


@pytest.mark.parametrize("value", (None, {}, {**descriptor(), "extra": "unreviewed"}))
def test_descriptor_is_complete_not_guessed(value):
    with pytest.raises(ValueError, match="INVALID_NATIVE_DESCRIPTOR"):
        probe.validate_descriptor(native(q121_boundary_descriptor=lambda: value))


@pytest.mark.parametrize("caps", ([], ["unrelated"], ["q121.numeric.v1"] * 2, "q121.numeric.v1", [None]))
def test_descriptor_requires_real_unique_capability_roster(caps):
    value = {**descriptor(), "required_capabilities": caps}
    with pytest.raises(ValueError, match="MISSING_NATIVE_CAPABILITY"):
        probe.validate_descriptor(native(q121_boundary_descriptor=lambda: value))


def test_descriptor_retains_actual_additional_capabilities():
    value = descriptor()
    value["required_capabilities"].append("q121.explicit.additional.v1")
    assert probe.validate_descriptor(native(q121_boundary_descriptor=lambda: value)) == value


def test_origin_checks_loaded_modules_package_paths_and_spec_origins(tmp_path):
    target, checkout = tmp_path / "site", tmp_path / "checkout"
    target.mkdir()
    checkout.mkdir()
    installed = target / "installed.py"
    installed.write_text("# synthetic origin control\n")
    module = SimpleNamespace(__file__=str(installed), __path__=[str(target)],
                             __spec__=SimpleNamespace(origin=str(installed)))
    result = probe.assert_origins(target, checkout, modules={"quantbt.unit": module})
    assert result["quantbt.unit"]["sha256"] == probe.digest_file(installed)
    for field, value in (("__file__", str(checkout / "src.py")),
                         ("__path__", [str(checkout)]),
                         ("__spec__", SimpleNamespace(origin=str(checkout / "hidden.py")))):
        changed = copy.copy(module)
        setattr(changed, field, value)
        with pytest.raises(ValueError, match="production import outside target"):
            probe.assert_origins(target, checkout, modules={"quantbt.unit": changed})


def test_native_submodule_cannot_hide_outside_target(tmp_path):
    target, checkout = tmp_path / "site", tmp_path / "checkout"
    with pytest.raises(ValueError, match="production import outside target"):
        probe.assert_origins(target, checkout, modules={
            "_quantbt_native._quantbt_native": SimpleNamespace(__file__=str(tmp_path / "wrong.so"))})


def test_target_inside_checkout_and_unverifiable_modules_are_rejected(tmp_path):
    with pytest.raises(ValueError, match="outside checkout"):
        probe.assert_origins(tmp_path / "site", tmp_path, modules={})
    with pytest.raises(ValueError, match="unverifiable production module"):
        probe.assert_origins(tmp_path / "site", tmp_path / "checkout", modules={"quantbt": SimpleNamespace()})


def test_symlink_origin_is_resolved_before_validation(tmp_path):
    target, checkout = tmp_path / "site", tmp_path / "checkout"
    target.mkdir()
    checkout.mkdir()
    outside = checkout / "production.py"
    outside.write_text("# not installed\n")
    alias = target / "production.py"
    alias.symlink_to(outside)
    with pytest.raises(ValueError, match="production import outside target"):
        probe.assert_origins(target, checkout, modules={"quantbt": SimpleNamespace(__file__=str(alias))})


def test_bootstrap_target_first_and_no_checkout_search_roots(tmp_path, monkeypatch):
    target, checkout, deps = (tmp_path / n for n in ("site", "checkout", "deps"))
    for path in (target, checkout, deps):
        path.mkdir()
    monkeypatch.setattr(probe, "assert_origins", lambda *args, **kwargs: {})
    monkeypatch.setattr(sys, "path", ["", str(checkout), str(checkout / "src"), str(deps), str(target)])
    monkeypatch.setattr(sys, "dont_write_bytecode", False)
    probe.bootstrap(target, checkout)
    assert sys.path == [str(target), str(deps)]
    assert sys.dont_write_bytecode


def test_fixture_loader_never_adds_checkout_to_sys_path(tmp_path, monkeypatch):
    relative = "tests/control.py"
    path = tmp_path / relative
    path.parent.mkdir()
    path.write_text("VALUE = 37\n")
    monkeypatch.setattr(probe, "FIXTURES", frozenset({relative}))
    before, sources = list(sys.path), {}
    name = "_q12116_loader_control"
    try:
        module = probe.load_fixture(tmp_path, relative, name, sources)
        assert module.VALUE == 37
        assert sys.path == before
        assert sources[relative]["sha256"] == probe.digest_file(path)
        with pytest.raises(ValueError, match="already in use"):
            probe.load_fixture(tmp_path, relative, name, sources)
        with pytest.raises(ValueError, match="unregistered fixture"):
            probe.load_fixture(tmp_path, "src/quantbt/__init__.py", "_never_loaded", sources)
    finally:
        sys.modules.pop(name, None)


def test_numeric_proof_has_no_relative_tolerance_and_catches_changes():
    evidence = probe.numeric_proof([1., np.nan, -3.], [1., np.nan, -3.])
    assert evidence["max_abs_error"] == 0 and evidence["atol"] == evidence["rtol"] == 0
    assert evidence["actual"] == evidence["expected"]
    with pytest.raises(AssertionError):
        probe.numeric_proof([1. + 1e-8], [1.])
    with pytest.raises(ValueError, match="shape"):
        probe.numeric_proof([1.], [[1.]])


def test_array_hash_keeps_dtype_shape_and_missing_mask_distinct():
    a = np.asarray([1., 2.])
    assert probe.digest(a) != probe.digest(a.reshape(1, 2))
    assert probe.digest(a) != probe.digest(a.astype(np.float32))
    assert probe.digest(a) != probe.digest(np.asarray([1., np.nan]))
    encoded = probe.dumps(probe.canonical(dict(metric=float("nan"))))
    assert json.loads(encoded) == {"metric": {"nonfinite": "nan"}}


@pytest.mark.parametrize("kind", ("png", "svg", "pdf"))
def test_exports_are_checked_not_just_hashed(tmp_path, kind):
    path = tmp_path / ("bad." + kind)
    path.write_bytes(b"not an actual export" * 20)
    with pytest.raises((ValueError, OSError, probe.ET.ParseError)):
        probe.inspect_export(path)


def test_blank_png_is_not_visual_proof(tmp_path):
    from PIL import Image

    path = tmp_path / "blank.png"
    Image.new("RGB", (64, 64), "white").save(path)
    with pytest.raises(ValueError, match="blank PNG"):
        probe.inspect_export(path)


def test_report_refuses_overwrite_and_preserves_original_bytes(tmp_path):
    path = tmp_path / "report.json"
    first = probe._write_report(path, {"measured": 3.})
    with pytest.raises(FileExistsError):
        probe._write_report(path, {"measured": 4.})
    assert probe.digest_file(path) == first["sha256"]
    assert json.loads(path.read_text()) == {"measured": 3.}
