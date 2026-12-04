"""Cold packet sentinels only; no endpoint, account creation or financial oracle."""
from hashlib import sha256
import io
from pathlib import Path
import zipfile

import numpy as np
import pytest

from quantbt.backends.financial_observations import FinancialObservationHistory
from tools.q121_runtime import campaign164_packet as packet, campaign164_store as store
from tools.q121_runtime import spot164_packet_gate as gate


@pytest.fixture(params=(3, 4), ids=("triangle", "basket"))
def sealed(request, tmp_path):
    count = request.param
    original = gate.hand_result(count)
    entry, policy = gate.hand_metadata(count)
    output, blobs = tmp_path / "packet", tmp_path / "blobs"
    packet.write_packet(output, original, store_dir=blobs, entry=entry, policy=policy,
                        max_store_bytes=256 * 1024)
    return output, blobs, original, entry, policy


def assert_array(before, after):
    assert isinstance(after, np.ndarray)
    assert after.dtype.str == before.dtype.str
    assert after.shape == before.shape
    assert after.flags.c_contiguous == before.flags.c_contiguous
    assert after.flags.f_contiguous == before.flags.f_contiguous
    assert after.tobytes(order="A") == before.tobytes(order="A")


def replace_payload(output, blobs, role, raw):
    manifest, _ = store.read_bundle(output)
    manifest["blobs"][role] = store.put_blob(blobs, raw, role)
    path = output / store.MANIFEST
    path.chmod(0o600)
    path.write_bytes(store.json_bytes(manifest))


def forbid_numpy_load(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("numpy.load reached before corrupt/missing payload rejection")
    monkeypatch.setattr(packet.np, "load", forbidden)


def test_roundtrip_every_array_scalar_schema_and_header(sealed):
    output, _, original, entry, policy = sealed
    restored = packet.read_packet(output)
    for name in packet.NATIVE_ARRAYS:
        assert_array(getattr(original.native, name), getattr(restored.native, name))
    groups = ((original.native, restored.native, packet.NATIVE_FIELDS),
        (original.native.order_execution, restored.native.order_execution, packet.ORDER_FIELDS),
        (original.native.order_execution.packages, restored.native.order_execution.packages, packet.PACKAGE_FIELDS))
    for before, after, fields in groups:
        for name in fields:
            assert type(getattr(before, name)) is type(getattr(after, name))
            assert getattr(before, name) == getattr(after, name)
    for before, after, _ in groups[1:]:
        assert after.array_schema == [[n, dtype, width, list(columns)] for n, dtype, width, columns in before.array_schema]
        for name, *_ in before.array_schema:
            assert_array(getattr(before, name), getattr(after, name))
    history = restored.observation_history
    assert set(history.buffers) == set(packet.HISTORY_ARRAYS)
    assert len(history.buffers) == 24
    for name, before in original.observation_history.buffers.items():
        assert_array(before, history.buffers[name])
    assert history.header == original.observation_history.header
    assert packet.read_entry(output) == entry
    assert packet.read_policy(output) == policy
    assert len(gate.compare_packet(original, restored)) == (
        len(packet.NATIVE_ARRAYS) + 24 + len(groups[1][0].array_schema) + len(groups[2][0].array_schema))


def test_wallets_empty_derivatives_and_lossless_sentinels(sealed):
    output, _, _, entry, _ = sealed
    restored = packet.read_packet(output)
    count = entry["currencies"]
    assert restored.native.balance_keys.shape == (2 * count,)
    assert restored.native.balance_keys.dtype.str == ">u4"
    assert restored.native.balance_counts.reshape(count, 7)[0, 0] == 2**53 + 17
    history = restored.observation_history.buffers
    assert history["wallet_counts"].shape == (2 * count, 7)
    assert history["wallet_offsets"].tolist() == [0, count, 2 * count]
    for name, dtype in (("position_keys", "uint32"), ("position_lots", "int64"),
                        ("position_basis", "float64"), ("position_realized_counts", "int64")):
        assert getattr(restored.native, name).shape == (0,)
        assert getattr(restored.native, name).dtype == np.dtype(dtype)
    assert history["position_offsets"].tolist() == [0, 0, 0]
    assert history["position_keys"].shape == (0, 2)
    for name in ("position_lots", "position_basis", "position_value", "position_valid"):
        assert history[name].shape == (0,)
    risk = restored.native.order_execution.packages.package_risk
    assert risk.flags.f_contiguous and not risk.flags.c_contiguous
    assert np.signbit(risk[0, 0])
    assert risk[0, 1:2].view(np.uint64)[0] == 0x7FF8000000000164
    if count == 3:
        assert restored.native.nav is None
        assert history["nav"].view(np.uint64)[1] == 0x7FF8000000000164
    else:
        assert type(restored.native.nav) is float and restored.native.nav == 20000.125
        assert history["nav"][1] == 20000.125
    assert restored.native.order_execution.order_ids.tolist() == [2**63 + 1, 2**64 - 1]


def test_history_cannot_be_mutated_or_reenabled(sealed):
    history = packet.read_packet(sealed[0]).observation_history
    for array in history.buffers.values():
        assert not array.flags.writeable
        with pytest.raises(ValueError):
            array.setflags(write=True)
        if array.size:
            with pytest.raises(ValueError):
                array.flat[0] = 0
    with pytest.raises(TypeError):
        history.buffers["nav"] = np.zeros(2)
    with pytest.raises(TypeError):
        history.header["complete"] = False
    with pytest.raises(TypeError):
        history.header["issues"][1] = ("CHANGED",)


def test_original_request_bytes_and_policy_hashes(sealed):
    output, _, _, entry, policy = sealed
    manifest, payloads = store.read_bundle(output)
    expected = {"request": entry["request"].encode("utf-8"), "policy": store.json_bytes(policy)}
    for role, raw in expected.items():
        assert payloads[role] == raw
        assert manifest["blobs"][role]["raw_sha256"] == sha256(raw).hexdigest()
    assert payloads["request"].startswith(b' { "fixture":')
    assert b'1.00' in payloads["request"] and b'\\u00e9' in payloads["request"]
    assert payloads["request"].endswith(b"\n")


@pytest.mark.parametrize("name", packet.HISTORY_ARRAYS)
def test_writer_rejects_every_missing_history_buffer(tmp_path, name):
    original = gate.hand_result(3)
    buffers = dict(original.observation_history.buffers)
    del buffers[name]
    original.observation_history = FinancialObservationHistory(buffers=buffers, header=original.observation_history.header)
    with pytest.raises(ValueError, match="missing or unknown native/history arrays"):
        packet.write_packet(tmp_path / "packet", original, store_dir=tmp_path / "blobs", entry={"request": "{}"}, policy={})
    assert not (tmp_path / "packet").exists()


@pytest.mark.parametrize("name", [row[0] for row in gate.hand_result(3).native.order_execution.packages.array_schema])
def test_writer_rejects_every_missing_requested_package_array(tmp_path, name):
    original = gate.hand_result(3)
    setattr(original.native.order_execution.packages, name, None)
    with pytest.raises(ValueError, match="missing requested audit package arrays"):
        packet.write_packet(tmp_path / "packet", original, store_dir=tmp_path / "blobs", entry={"request": "{}"}, policy={})
    assert not (tmp_path / "packet").exists()


@pytest.mark.parametrize("member", ["native__balance_counts", "history__wallet_counts", "orders__report_values", "packages__trace_values"])
def test_reader_rejects_lost_requested_arrays_even_with_rehashed_payload(sealed, monkeypatch, member):
    output, blobs, _, _, _ = sealed
    _, payloads = store.read_bundle(output)
    stream = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(payloads["arrays"])) as source, zipfile.ZipFile(stream, "w") as target:
        for name in source.namelist():
            if name != member + ".npy":
                target.writestr(name, source.read(name))
    replace_payload(output, blobs, "arrays", stream.getvalue())
    forbid_numpy_load(monkeypatch)
    with pytest.raises(ValueError, match="NPZ members differ from manifest"):
        packet.read_packet(output)


@pytest.mark.parametrize("role", sorted(store.ROLES))
@pytest.mark.parametrize("reader", [packet.read_packet, packet.read_entry, packet.read_policy])
def test_all_readers_reject_bit_corruption_before_numpy(sealed, monkeypatch, role, reader):
    output, blobs, _, _, _ = sealed
    manifest, _ = store.read_bundle(output)
    path = blobs / (manifest["blobs"][role]["encoded_sha256"] + ".blob")
    raw = bytearray(path.read_bytes())
    raw[len(raw) // 2] ^= 1
    path.chmod(0o600)
    path.write_bytes(raw)
    forbid_numpy_load(monkeypatch)
    with pytest.raises(ValueError, match="encoded payload hash/length mismatch"):
        reader(output)


@pytest.mark.parametrize("reader", [packet.read_packet, packet.read_entry, packet.read_policy])
def test_rehashed_request_still_must_match_entry(sealed, monkeypatch, reader):
    output, blobs, _, _, _ = sealed
    replace_payload(output, blobs, "request", b'{"fixture":"CHANGED"}\n')
    forbid_numpy_load(monkeypatch)
    with pytest.raises(ValueError, match="request bytes differ"):
        reader(output)


def test_optional_unrequested_order_buffers_remain_none(tmp_path):
    original = gate.hand_result(3)
    order = original.native.order_execution
    order.reports_available = False
    order.report_codes = order.report_values = order.report_values_valid = None
    output = tmp_path / "packet"
    packet.write_packet(output, original, store_dir=tmp_path / "blobs", entry={"request": "{}"}, policy={})
    restored = packet.read_packet(output)
    assert restored.native.order_execution.report_values is None
    gate.compare_packet(original, restored)


@pytest.mark.parametrize("mutation", ["native_scalar", "order_scalar", "package_header", "dtype", "shape", "bits", "history_header"])
def test_independent_comparison_rejects_changes(sealed, mutation):
    output, _, original, _, _ = sealed
    restored = packet.read_packet(output)
    if mutation == "native_scalar":
        restored.native.carry_pending_events = True
    elif mutation == "order_scalar":
        restored.native.order_execution.report_count += 1
    elif mutation == "package_header":
        restored.native.order_execution.packages.reasons = ["CHANGED"]
    elif mutation == "dtype":
        restored.native.balance_keys = restored.native.balance_keys.astype("uint32")
    elif mutation == "shape":
        restored.native.balance_counts = restored.native.balance_counts.reshape(-1, 7)
    elif mutation == "bits":
        restored.native.order_execution.packages.package_risk[0, 0] = 0.0
    else:
        header = {**restored.observation_history.header, "complete": False}
        restored.observation_history = FinancialObservationHistory(buffers=restored.observation_history.buffers, header=header)
    with pytest.raises(ValueError, match="differs|differ"):
        gate.compare_packet(original, restored)


def test_qualifier_returns_persisted_hand_packet_refs_with_total_sub_mib_bound(tmp_path):
    output = tmp_path / "witnesses"
    summary = gate.qualify_packets(output)
    assert summary["status"] == "PASS_COLD_HAND_PACKET_FIDELITY_ONLY"
    assert {row["family"] for row in summary["packet_refs"]} == {"triangular", "index_basket"}
    retained = sum(path.stat().st_size for path in output.rglob("*") if path.is_file())
    assert retained == summary["retained_packet_bytes"]
    assert retained + len(store.json_bytes(summary)) < 1024**2
    assert {path.name for path in output.iterdir()} == {"triangular", "index_basket", "blobs"}
    for row in summary["packet_refs"]:
        target = Path(row["packet_dir"])
        assert target.is_absolute() and target.parent == output
        assert sha256(Path(row["manifest"]).read_bytes()).hexdigest() == row["manifest_sha256"]
        manifest, _ = store.read_bundle(target)
        assert row["blobs"] == manifest["blobs"]
        assert row["request_sha256"] == manifest["blobs"]["request"]["raw_sha256"]
        assert row["policy_sha256"] == manifest["blobs"]["policy"]["raw_sha256"]
        restored = packet.read_packet(target)
        assert row["arrays"] == gate.compare_packet(gate.hand_result(row["currency_count"]), restored)
        assert row["wallet_bucket_width"] == 7 and row["history_buffer_count"] == 24
        assert row["derivative_position_count"] == 0
    for name in ("new_financial_accounts", "new_native_sessions", "native_imports", "native_restorations",
                 "network_requests", "builds", "actual_native_output_packets"):
        assert summary[name] == 0
    before = {str(path): path.read_bytes() for path in output.rglob("*") if path.is_file()}
    with pytest.raises(ValueError, match="fresh packet witness directory"):
        gate.qualify_packets(output)
    assert before == {str(path): path.read_bytes() for path in output.rglob("*") if path.is_file()}


@pytest.mark.parametrize("role", ("entry", "policy"))
def test_qualifier_rejects_changed_metadata_even_when_packet_hashes_are_valid(tmp_path, monkeypatch, role):
    write = packet.write_packet

    def changed(output, result, *, store_dir, entry, policy, max_store_bytes):
        if role == "entry":
            entry = {**entry, "request": '{"fixture":"CHANGED"}\n'}
        else:
            policy = {**policy, "commands": ["CHANGED"]}
        write(output, result, store_dir=store_dir, entry=entry, policy=policy, max_store_bytes=max_store_bytes)

    monkeypatch.setattr(packet, "write_packet", changed)
    with pytest.raises(ValueError, match="packet request/entry/policy changed"):
        gate.qualify_packets(tmp_path / "witnesses")
