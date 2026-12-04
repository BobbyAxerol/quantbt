import json

import numpy as np
import pytest

from tools.q121_runtime.limited165 import packets
from tools.q121_runtime.packet_public import failure_custody as f
from tools.q121_runtime.packet_public.frontier_columns import FrontierColumnsV2
from tools.q121_runtime.packet_public.synthetic import codec_result
from tools.q121_runtime.packet_public import codec_v2
from tools.q121_runtime.packet_public.requests import build


def test_failure_custody_is_unabridged_and_not_a_complete_packet(tmp_path, monkeypatch):
    value = codec_result()
    monkeypatch.setattr(packets, "MAX_HEADER", 10)
    with pytest.raises(ValueError, match="header exceeds"):
        packets.write_packet(tmp_path/"packet", value, binding={},
            provenance={"kind": "synthetic_test"}, tree_codec=FrontierColumnsV2())
    output = tmp_path/"packet"
    receipt = json.loads((output/packets.FAILURE).read_bytes())
    custody = receipt["failure_custody"]
    assert custody["status"] == "UNCERTIFIED_WRITER_FAILURE"
    assert custody["full_captured_root"] is True
    assert custody["native_account_pass"] is False
    diagnostic = json.loads((output/"failure-diagnostic.json").read_bytes())
    assert diagnostic["message"] == "limited packet: complete output header exceeds budget"
    assert diagnostic["args"] == [diagnostic["message"]]
    assert diagnostic["message"] in diagnostic["traceback"]
    assert (output/"failure-header.json").read_bytes() == (output/"failure-root.json").read_bytes()
    with np.load(output/"failure-arrays.npz", allow_pickle=False) as arrays:
        assert len(arrays.files) > 0
    assert not (output/packets.COMMIT).exists()


def test_closed_writer_error_is_saved_not_just_its_message_hash(tmp_path):
    output = tmp_path/"packet"
    with pytest.raises(ValueError, match="unregistered"):
        packets.write_packet(output, None, binding={}, provenance={"kind": "synthetic_test"},
            exception=ValueError("not a registered native error"), tree_codec=FrontierColumnsV2())
    row = json.loads((output/"failure-diagnostic.json").read_bytes())
    assert "unregistered" in row["message"] and len(row["traceback"]) > len(row["message"])
    receipt = json.loads((output/packets.FAILURE).read_bytes())
    assert receipt["failure_custody"]["full_captured_root"] is False


def test_physical_storage_failure_is_not_reclassified_as_complete_custody(tmp_path, monkeypatch):
    def denied(*args):
        raise OSError("storage unavailable")
    monkeypatch.setattr(f, "write_file", denied)
    with pytest.raises(OSError, match="storage unavailable"):
        f.retain(tmp_path, ValueError("writer failure"), {})


def test_custody_bound_cannot_silently_truncate(tmp_path, monkeypatch):
    monkeypatch.setattr(f, "MAX_CUSTODY", 1)
    with pytest.raises(ValueError, match="exceeds reserved"):
        f.retain(tmp_path, ValueError("full message retained or fail"), {})
    assert list(tmp_path.iterdir()) == []


def test_partial_manifest_is_available_before_financial_assertion(tmp_path):
    request = build("G01")
    error = ValueError("financial order session: Capacity")
    error.quantbt_financial_partial = codec_result().native
    manifest = codec_v2.publish(tmp_path/"partial", None, case="G01", request=request, exception=error)
    packet = codec_v2.custody(tmp_path/"partial", manifest_sha256=manifest["manifest_sha256"],
        case="G01", request=request)
    assert packet.result.native is not None
    assert packet.result.exception["classification"] == "NATIVE_PARTIAL"
    with pytest.raises(ValueError, match="incomplete"):
        codec_v2.read(tmp_path/"partial", manifest_sha256=manifest["manifest_sha256"], case="G01", request=request)


def test_actual_provenance_cannot_be_attached_to_synthetic_result(tmp_path):
    with pytest.raises(ValueError, match="actual native"):
        codec_v2.publish(tmp_path/"forged", codec_result(), case="G01", request=build("G01"),
            proof_kind="actual_native")
    assert not (tmp_path/"forged"/packets.COMMIT).exists()
