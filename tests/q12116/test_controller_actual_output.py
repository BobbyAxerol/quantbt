"""Authored cold gates only; native execution is a separate admitted roster."""
from dataclasses import replace
import json
from types import SimpleNamespace as NS

import pytest

from tools.q121_runtime import controller_actual_output as actual
from tools.q121_runtime import controller_controls_output as legacy
from tools.q121_runtime import controller_output_golden as golden
from tools.q121_runtime.limited165 import packets

SHA = "a" * 64


def authored_packet(tmp_path):
    value = golden.result("paid_open")
    result = packets.write_packet(tmp_path / "packet", value,
        binding=actual.binding(SHA), provenance=dict(kind="synthetic_test"))
    return packets.read_packet(tmp_path / "packet", manifest_sha256=result["manifest_sha256"])


def modeled_actual(packet):
    # This is a validator fixture, not evidence that a native call took place.
    manifest = dict(packet.manifest, provenance=dict(kind="actual_native"),
                    native_class="_quantbt_native.FinancialReplayOutputCore")
    return replace(packet, manifest=manifest)


def test_complete_authored_roundtrip_requires_actual_provenance(tmp_path):
    packet = authored_packet(tmp_path)
    with pytest.raises(ValueError, match="actual native origin"):
        actual.validate(packet, request_sha256=SHA)
    candidate = modeled_actual(packet)
    assert actual.validate(candidate, request_sha256=SHA) is candidate
    assert candidate.manifest["binding"]["actual_admission"] == actual.SCHEMA


@pytest.mark.parametrize("change", [
    lambda p: p.manifest.update(complete_output=False),
    lambda p: p.result.__dict__.update(exception={"type": "Failure"}),
    lambda p: p.result.__dict__.update(capture_errors=[{"path": "native.nav"}]),
    lambda p: p.result.__dict__.update(metadata=None),
    lambda p: p.result.__dict__.update(observation_history=None),
    lambda p: p.result.native.__dict__.update(observation_history=None),
    lambda p: p.result.native.__dict__.pop("balance_counts"),
    lambda p: p.result.native.bar_controller.update(audit_dropped=1),
])
def test_incomplete_error_or_missing_output_never_certifies(tmp_path, change):
    packet = modeled_actual(authored_packet(tmp_path))
    change(packet)
    with pytest.raises(ValueError):
        actual.validate(packet, request_sha256=SHA)


def test_schema_retention_and_historical_gate_remain_distinct(tmp_path):
    packet = modeled_actual(authored_packet(tmp_path))
    with pytest.raises(ValueError, match="binding mismatch"):
        actual.validate(packet, request_sha256="b" * 64)
    with pytest.raises(ValueError, match="binding mismatch"):
        actual.validate(packet, request_sha256=SHA, retention="score")
    old = replace(packet, manifest=dict(packet.manifest, binding=legacy.controller_binding(SHA)))
    with pytest.raises(ValueError, match="actual-native qualification HELD"):
        legacy.validate_saved(old, request_sha256=SHA)


def test_overflow_stops_writer_without_trimming(tmp_path):
    value = golden.result("paid_open")
    value = replace(value, metadata=dict(value.metadata, oversized="x" * packets.MAX_HEADER))
    root = tmp_path / "overflow"
    with pytest.raises(ValueError, match="header exceeds"):
        packets.write_packet(root, value, binding=actual.binding(SHA),
                             provenance=dict(kind="synthetic_test"), failure_custody=True)
    assert (root / packets.FAILURE).is_file()
    assert not (root / packets.MANIFEST).exists()
    assert len(value.metadata["oversized"]) == packets.MAX_HEADER
    failure = json.loads((root / packets.FAILURE).read_bytes())
    custody = failure["failure_custody"]
    assert custody["status"] == "UNCERTIFIED_WRITER_FAILURE"
    assert custody["full_captured_root"] is True
    saved = json.loads((root / "failure-root.json").read_bytes())
    assert saved["metadata"]["oversized"] == "x" * packets.MAX_HEADER
    assert (root / "failure-arrays.npz").is_file()


def test_exception_is_retained_before_financial_validation(tmp_path):
    value = golden.result("paid_open")
    error = ValueError("retained original failure")
    root = tmp_path / "failed"
    manifest = packets.write_packet(root, value, binding=actual.binding(SHA),
        provenance=dict(kind="synthetic_test"), exception=error)
    packet = modeled_actual(packets.read_packet(root, manifest_sha256=manifest["manifest_sha256"]))
    assert packet.result.exception["message"] == str(error)
    with pytest.raises(ValueError, match="exception"):
        actual.validate(packet, request_sha256=SHA)


def test_new_exact_artifact_binding_requires_explicit_same_hash(tmp_path):
    packet = modeled_actual(authored_packet(tmp_path))
    new_sha = "b" * 64
    packet.manifest["binding"] = actual.binding(SHA, wheel_sha256=new_sha)
    assert actual.validate(packet, request_sha256=SHA, wheel_sha256=new_sha) is packet
    with pytest.raises(ValueError, match="binding mismatch"):
        actual.validate(packet, request_sha256=SHA)
    with pytest.raises(ValueError, match="SHA256"):
        actual.binding(SHA, wheel_sha256="not-an-artifact")


def test_custody_can_authenticate_exact_adapter_under_new_source_seal():
    from tools.q121_runtime import controller_route_custody as custody
    from tools.q121_runtime import controller_output_inventory as inventory
    mapping = {custody.ADAPTER:inventory.digest(inventory.ROOT/custody.ADAPTER)}
    code, positions = custody.adapter_code(source_pins=mapping)
    assert code.co_name == custody.FUNCTION and len(positions) == 1
    with pytest.raises(ValueError, match="source mapping"):
        custody.adapter_code(source_pins={})
    with pytest.raises(ValueError, match="source drift"):
        custody.adapter_code(source_pins={custody.ADAPTER:"a"*64})
