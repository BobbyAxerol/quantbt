"""Pure measured-custody controls; no QuantBT/native/optimizer or accounts."""
import copy
import gzip
import json
from types import SimpleNamespace

import numpy as np
import pytest

from tools.q121_runtime import runtime_admission as admission
from tools.q121_runtime import runtime_installed as runtime
from tools.q121_runtime import runtime_stage as staging
from tools.q121_runtime import runtime_custody as custody
from tools.q121_runtime import runtime_pexec as pexec


def forecast():
    return runtime.fixture_bounds(runtime.ROOT, runtime.ROOT / "src")


def test_owner_amendment_preserves_unknown_static_proof_and_all_caps():
    original = forecast()
    policy = admission.approved_policy()
    actual = admission.admit(original, policy)
    assert actual["complete_output_upper_bound_proven"] is False
    assert actual["status"] == "ADMITTED_MEASURED_OUTPUT_CHECKS_NOT_STATIC_PROOF"
    assert original["status"] == "HOLD_UNPROVEN_COMPLETE_OUTPUT_BOUND"
    assert original["financial_packet_raw_bytes"] == actual["financial_packet_raw_bytes"] == 262144
    assert actual["public_packet_raw_bytes"] == 2097152
    assert policy["native_arrays"] == 256 and policy["native_packet_bytes"] == 4194304
    actual["output_admission"]["mode"] = "changed copy"
    assert policy == admission.approved_policy()


@pytest.mark.parametrize("patch", [
    {"grant": "expired grant"}, {"static_bound_claim": True}, {"truncation": True},
    {"retry": True}, {"financial_packet_raw_bytes": 262145},
    {"public_packet_raw_bytes": 2097153}, {"native_arrays": 257},
    {"financial_packet_raw_bytes": 262144.0}, {"static_bound_claim": 0},
    {"extra": "not admitted"},
])
def test_forged_or_ambiguous_owner_policy_rejected(patch):
    with pytest.raises(ValueError, match="exact sealed owner"):
        admission.admit(forecast(), {**admission.approved_policy(), **patch})


def test_missing_owner_policy_is_not_a_fallback():
    with pytest.raises(ValueError, match="exact sealed owner"):
        admission.admit(forecast(), None)


@pytest.mark.parametrize("field,value", [
    ("proposals", 13), ("bars", 769), ("financial_packet_raw_bytes", 262145),
    ("visual_bytes", 6291457), ("reserved_raw_bytes", 30 * 1024**2),
    ("complete_output_upper_bound_proven", True), ("status", "PASS"),
])
def test_changed_roster_or_cap_or_falsified_static_proof_is_blocked(field, value):
    value = {**forecast(), field: value}
    with pytest.raises(ValueError):
        admission.admit(value, admission.approved_policy())


def leaf(value):
    return runtime.load_tool(runtime.ROOT, "night168_consumer").full_value(value)


def test_readback_verifies_complete_bytes_before_certification(tmp_path):
    original = np.array([0., -0., np.nan, np.inf])
    proof = runtime.retain_full(tmp_path, "packet", original, leaf, limit=262144)
    assert proof["readback_bytes_verified"] is True
    assert proof["status"] == "FULL_OUTPUT_RETAINED"
    assert json.loads((tmp_path / "packet-manifest.json").read_bytes()) == proof


def test_readback_mismatch_is_retained_failure_not_a_retry(tmp_path, monkeypatch):
    monkeypatch.setattr(runtime.gzip, "decompress", lambda payload: b"not the saved bytes")
    with pytest.raises(ValueError, match="incomplete or out-of-bound"):
        runtime.retain_full(tmp_path, "packet", np.array([1.]), leaf, limit=262144)
    proof = json.loads((tmp_path / "packet-manifest.json").read_bytes())
    assert proof["status"] == "FAIL_RETAINED" and proof["readback_bytes_verified"] is False
    assert (tmp_path / "packet.json.gz").is_file()


def test_export_byte_overflow_keeps_complete_file(tmp_path):
    path = tmp_path / "retained.svg"
    path.write_bytes(b"all data")
    budget = runtime.VisualBudget()
    budget.bytes = 6 * 1024**2
    with pytest.raises(ValueError, match="visual byte cap exceeded"):
        budget.measure([path])
    assert path.read_bytes() == b"all data"


def test_export_measures_actual_files_without_extra_figures(tmp_path):
    path = tmp_path / "retained.pdf"
    path.write_bytes(b"all pages")
    budget = runtime.VisualBudget()
    budget.debit(2, 1)
    budget.measure([path])
    assert (budget.figures, budget.files, budget.bytes) == (2, 1, 9)


def test_installer_custody_rejects_post_install_binary_change(tmp_path):
    path = tmp_path / "offline-installer"
    path.write_bytes(b"original installer")
    expected = staging.p.digest(path)
    staging.verify_installer(path, expected)
    path.write_bytes(b"different installer")
    with pytest.raises(ValueError, match="INSTALLER_CUSTODY_CHANGED"):
        staging.verify_installer(path, expected)


def test_apf_return_is_saved_before_caller_assertion_and_hook_restored():
    kept = []
    class Service:
        def apf(self):
            return {"nav": 100., "status": "VALID"}
    original = Service.apf
    with pytest.raises(AssertionError):
        with custody.capture_returns(Service, lambda n, v: kept.append((n, copy.deepcopy(v))), ceiling=1):
            result = Service().apf()
            assert kept == [(1, result)]
            raise AssertionError("caller failed after full return was saved")
    assert Service.apf is original and kept[0][1]["nav"] == 100.


def test_apf_budget_blocks_extra_reduction_before_call():
    called = []
    class Service:
        def apf(self):
            called.append(True)
            return {"complete": True}
    with custody.capture_returns(Service, lambda n, v: None, ceiling=1):
        Service().apf()
        with pytest.raises(ValueError, match="unregistered APF"):
            Service().apf()
    assert len(called) == 1


def test_final_retention_includes_result_and_keeps_overflow(tmp_path):
    (tmp_path / "packet.json").write_bytes(b"123456")
    assert custody.check_retention(tmp_path, 10) == 6
    (tmp_path / "result.json").write_bytes(b"12345")
    with pytest.raises(ValueError, match="complete final output"):
        custody.check_retention(tmp_path, 10)
    assert (tmp_path / "result.json").read_bytes() == b"12345"


def test_native_writer_failure_keeps_original_return_without_account_retry(tmp_path, monkeypatch):
    calls = []
    class Writer:
        @staticmethod
        def write_packet(path, result, **options):
            calls.append((path, result))
            raise ValueError("native packet rejected")
    monkeypatch.setattr(pexec, "_support", lambda name: runtime)
    original = {"all_original_buffers": np.array([1., 2.]), "status": "UNCERTIFIED"}
    with pytest.raises(ValueError, match="native packet rejected"):
        pexec._write_packet(Writer, tmp_path, original)
    assert len(calls) == 1 and calls[0][1] is original
    proof = json.loads((tmp_path / "uncertified-native-capture-manifest.json").read_bytes())
    assert proof["readback_bytes_verified"] is True
    assert (tmp_path / "uncertified-native-capture.json.gz").is_file()
