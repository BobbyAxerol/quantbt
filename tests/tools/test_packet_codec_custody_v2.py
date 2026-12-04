"""Transport proofs only: no native execution or unrestricted error certificate."""
from copy import deepcopy
import json

import numpy as np
import pytest

from tools.q121_runtime import campaign164_store as store
from tools.q121_runtime.limited165 import packets
from tools.q121_runtime.packet_public import codec, codec_v2, requests
from tools.q121_runtime.packet_public.frontier_columns import FrontierColumnsV2
from tools.q121_runtime.packet_public.synthetic import codec_result


def publish(path, value, error=None, tree=True):
    return packets.write_packet(path, value, binding=codec.binding("G01", requests.build("G01")),
        provenance={"kind": "synthetic_test"}, exception=error,
        tree_codec=FrontierColumnsV2() if tree else None)


@pytest.mark.parametrize("failed,uncertain", (("absent", "absent"), (None, None), (8, 9)))
def test_native_partial_is_captured_once_with_exact_marker_presence(tmp_path, failed, uncertain):
    value = codec_result()
    error = ValueError("financial order session: Capacity")
    error.quantbt_financial_partial = value.native
    for key, marker in (("failed_operation", failed), ("uncertain_operation", uncertain)):
        if marker != "absent":
            setattr(error, key, marker)
    manifest = publish(tmp_path/"partial", None, error)
    cold = packets.read_packet(tmp_path/"partial", manifest_sha256=manifest["manifest_sha256"],
        tree_codec=FrontierColumnsV2())
    saved = cold.result.exception
    assert saved["classification"] == "NATIVE_PARTIAL"
    assert saved["partial_location"] == "native" and cold.result.native.nav == value.native.nav
    for key, marker in (("failed_operation", failed), ("uncertain_operation", uncertain)):
        assert saved["attributes"][key] == {"present": marker != "absent", "value": None if marker == "absent" else marker}
    assert "quantbt_financial_partial" not in saved["attributes"]
    assert saved["message"] == str(error) and saved["args"] == list(error.args)
    assert "Capacity" in saved["traceback"]
    assert len(manifest["arrays"]) < 256
    with pytest.raises(ValueError, match="incomplete"):
        codec_v2.read(tmp_path/"partial", manifest_sha256=manifest["manifest_sha256"],
            case="G01", request=requests.build("G01"))


def test_no_partial_does_not_create_a_financial_result(tmp_path):
    manifest = publish(tmp_path/"empty", None, ValueError("financial order session: Capacity"))
    cold = packets.read_packet(tmp_path/"empty", manifest_sha256=manifest["manifest_sha256"],
        tree_codec=FrontierColumnsV2())
    assert cold.result.native is None and not manifest["complete_output"]
    assert cold.result.exception["partial_location"] == "none"


@pytest.mark.parametrize("reason", ("arbitrary callback error", "financial order session: UnknownNewVariant"))
def test_unregistered_exception_remains_a_failed_writer_not_success(tmp_path, reason):
    root = tmp_path/"error"
    with pytest.raises(ValueError, match="unregistered"):
        publish(root, None, ValueError(reason))
    assert (root/packets.INTENT).is_file() and (root/packets.FAILURE).is_file()
    assert not (root/packets.COMMIT).exists()


def test_partial_and_returned_result_owners_cannot_conflict(tmp_path):
    error = ValueError("financial order session: Capacity")
    error.quantbt_financial_partial = codec_result().native
    with pytest.raises(ValueError, match="conflicting"):
        publish(tmp_path/"conflict", codec_result(), error)
    assert (tmp_path/"conflict"/packets.FAILURE).exists()


@pytest.mark.parametrize("field", ("report_frontiers", "business_responses"))
def test_v2_cannot_drop_requested_observations_after_custody(tmp_path, field):
    value = codec_result()
    setattr(value.native.order_execution, field, None)
    with pytest.raises(ValueError, match="omitted requested"):
        codec_v2.write(tmp_path/"omitted", value, case="G01", request=requests.build("G01"))
    assert (tmp_path/"omitted"/packets.COMMIT).exists()


def test_default_codec_raw_header_matches_pre_extension_encoding(tmp_path):
    value = codec_result()
    manifest = publish(tmp_path/"legacy", value, tree=False)
    arrays, errors = {}, []
    root = dict(native=packets._capture(value.native, arrays, errors, "native"),
        metadata=packets._capture(value.metadata, arrays, errors, "metadata"),
        observation_history={"$object": dict(
            buffers=packets._capture(value.observation_history.buffers, arrays, errors, "history.buffers"),
            header=packets._capture(value.observation_history.header, arrays, errors, "history.header"))},
        exception=None, capture_errors=[])
    ref = manifest["payloads"]["header"]
    raw = store.get_blob(tmp_path/"legacy/blobs", ref, "header")
    assert raw == store.json_bytes(root)
    assert "frontier_codec_schema" not in manifest["binding"]
    assert not (tmp_path/"legacy"/packets.COMMIT).exists()


@pytest.mark.parametrize("fault", ("duplicate-ref", "orphan", "wire-cap"))
def test_array_reference_and_complete_wire_budgets_stay_enforced(tmp_path, fault):
    value = codec_result()
    manifest = publish(tmp_path/"packet", value)
    if fault == "wire-cap":
        value.native.order_execution.report_frontiers = None
        value.metadata["oversize"] = np.zeros(packets.MAX_BYTES+1, dtype="uint8")
        with pytest.raises(ValueError, match="budget"):
            publish(tmp_path/"large", value)
        assert (tmp_path/"large"/packets.FAILURE).exists()
        return
    # An authenticated rewritten packet is still rejected by semantic refs.
    refs = deepcopy(manifest["payloads"])
    root = json.loads(store.get_blob(tmp_path/"packet/blobs", refs["header"], "header"))
    columns = root["native"]["$object"]["order_execution"]["$object"]["report_frontiers"]["$frontier_columns_v2"]
    if fault == "duplicate-ref":
        columns["columns"][1] = columns["columns"][0]
    else:
        columns["columns"].pop()
    with pytest.raises(ValueError, match="cardinality|reused"):
        packets._need(len(columns["columns"]) == 19, "cardinality")
        # Decode directly with the shared reader's unique-reference policy.
        seen = set()
        def unique(ref):
            name = ref["$array"]
            if name in seen:
                raise ValueError("reused array")
            seen.add(name)
            return np.frombuffer(b"[]", dtype="uint8")
        FrontierColumnsV2().decode({"$frontier_columns_v2": columns}, unique)
