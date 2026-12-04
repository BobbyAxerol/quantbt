"""Hand transport controls only, NOT financial/native parity; no pilot execution."""
from hashlib import sha256
import io
from pathlib import Path
import zipfile

import numpy as np
import pytest

from quantbt.backends.financial_observations import FinancialObservationHistory
from tools.q121_runtime import campaign164_packet as packet, campaign164_store as store
from tools.q121_runtime import spot164_packet_gate as gate, stage2164_packet as stage


@pytest.fixture(params=stage.FAMILIES)
def sealed(request, tmp_path):
    family = request.param
    original = stage.hand_result(family)
    entry, policy = stage.hand_metadata(family)
    output, blobs = tmp_path / "packet", tmp_path / "blobs"
    packet.write_packet(output, original, store_dir=blobs, entry=entry, policy=policy,
                        max_store_bytes=stage.MAX_BLOB_STORE_BYTES)
    return family, output, blobs, original, entry, policy


def replace_payload(output, blobs, role, raw):
    manifest, _ = store.read_bundle(output)
    manifest["blobs"][role] = store.BlobStore(blobs, max_store_bytes=stage.MAX_BLOB_STORE_BYTES).put(
        raw, encoding="gzip+npz" if role == "arrays" else "gzip")
    path = output / store.MANIFEST
    path.chmod(0o600)
    path.write_bytes(store.json_bytes(manifest))


def forbid_numpy_load(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("numpy.load reached before invalid cold payload rejection")
    monkeypatch.setattr(packet.np, "load", forbidden)


def test_roundtrip_all_arrays_headers_and_metadata(sealed):
    family, output, _, original, entry, policy = sealed
    restored = packet.read_packet(output)
    witnesses = gate.compare_packet(original, restored)
    stage._check_fixture(restored, family)
    order = original.native.order_execution
    assert len(witnesses) == len(packet.NATIVE_ARRAYS) + 24 + len(order.array_schema) + len(order.packages.array_schema)
    for name, array in original.observation_history.buffers.items():
        witness = witnesses["history__" + name]
        assert witness["shape"] == list(array.shape)
        assert witness["sha256"] == sha256(array.tobytes(order="A")).hexdigest()
    assert packet.read_entry(output) == entry
    assert packet.read_policy(output) == policy
    assert stage._header_bytes(original) == stage._header_bytes(restored)
    manifest, payloads = store.read_bundle(output)
    expected = dict(header=stage._header_bytes(original), request=entry["request"].encode("utf-8"),
                    entry=store.json_bytes(entry), policy=store.json_bytes(policy))
    for role, raw in expected.items():
        assert payloads[role] == raw
        assert manifest["blobs"][role]["raw_sha256"] == sha256(raw).hexdigest()
    assert b"1.00" in payloads["request"] and b"\\u00e9" in payloads["request"]
    assert payloads["request"].startswith(b' { "fixture":') and payloads["request"].endswith(b"\n")
    assert restored.native.balance_keys.dtype.str == ">u4"
    assert restored.native.balance_counts[0] == 2**53 + 17
    assert order.order_ids.tolist() == [2**63 + 1, 2**64 - 1]
    risk = restored.native.order_execution.packages.package_risk
    assert risk.flags.f_contiguous and not risk.flags.c_contiguous
    assert np.signbit(risk[0, 0])
    assert risk[0, 1:2].view(np.uint64)[0] == 0x7FF8000000000164


def test_three_currency_loan_preserves_all_seven_buckets(tmp_path):
    original = stage.hand_result("stat_arb_pair")
    entry, policy = stage.hand_metadata("stat_arb_pair")
    output = tmp_path / "loan"
    packet.write_packet(output, original, store_dir=tmp_path / "blobs", entry=entry, policy=policy,
                        max_store_bytes=stage.MAX_BLOB_STORE_BYTES)
    restored = packet.read_packet(output)
    history = restored.observation_history.buffers
    assert restored.native.balance_keys.reshape(3, 2).tolist() == [[0, 0], [0, 1], [0, 2]]
    assert history["wallet_counts"].shape == (6, 7)
    assert np.all(history["wallet_counts"] != 0)
    assert history["wallet_counts"][:3, 3:5].tolist() == [[131, 141], [132, 142], [133, 143]]
    assert history["wallet_counts"][3:, 3:5].tolist() == [[31, 41], [32, 42], [33, 43]]
    assert history["wallet_offsets"].tolist() == [0, 3, 6]
    assert history["account_offsets"].tolist() == [0, 1, 2]
    assert restored.native.nav is None and history["valid"].tolist() == [True, False]
    assert history["nav"].view(np.uint64)[1] == 0x7FF8000000000164
    assert restored.observation_history.header["issues"][1] == ("HAND_FIXTURE_UNPRICED",)
    buckets = next(row for row in restored.native.order_execution.packages.array_schema if row[0] == "balance_counts")
    assert buckets[2] == 7 and tuple(buckets[3]) == stage.WALLET_BUCKETS


def test_two_accounts_two_currencies_remain_unpooled_with_common_fx(tmp_path):
    original = stage.hand_result("cross_exchange")
    entry, policy = stage.hand_metadata("cross_exchange")
    output = tmp_path / "venue"
    packet.write_packet(output, original, store_dir=tmp_path / "blobs", entry=entry, policy=policy,
                        max_store_bytes=stage.MAX_BLOB_STORE_BYTES)
    restored = packet.read_packet(output)
    history = restored.observation_history.buffers
    keys = [[0, 0], [0, 1], [1, 0], [1, 1]]
    assert restored.native.balance_keys.reshape(4, 2).tolist() == keys
    assert history["wallet_keys"].tolist() == keys * 2
    assert history["account_ids"].tolist() == [0, 1, 0, 1]
    assert history["account_offsets"].tolist() == [0, 2, 4]
    assert history["wallet_offsets"].tolist() == [0, 4, 8]
    assert history["price_offsets"].tolist() == [0, 1, 2]
    assert history["position_offsets"].tolist() == [0, 0, 0]
    assert history["account_nav"].tolist() == [10001.25, 9998.75, 10002.5, 9997.625]
    assert history["wallet_counts"][4:, 0].tolist() == [2**53 + 17, 103, 211, 223]
    assert history["wallet_counts"][:4, 0].tolist() == [2**53 + 16, 101, 208, 219]
    assert np.all(history["wallet_counts"][:, 3:5] == 0)
    assert history["price_keys"].tolist() == [[0, 1], [0, 1]]
    assert history["price_values"].tolist() == [3.25, 3.5]
    assert history["price_clocks"].tolist() == [[10, 10, 100], [20, 20, 100]]
    order = restored.native.order_execution
    assert order.command_accounts.tolist() == [0, 1]
    assert order.packages.package_ids.reshape(2, 3)[:, 2].tolist() == [0, 1]
    assert order.packages.balance_ids.reshape(4, 3)[:, 1:].tolist() == keys
    assert entry["accounts"] == policy["accounts"] == [0, 1] and policy["common_fx"] is True


def test_histories_remain_immutable_and_derivatives_absent(sealed):
    _, output, _, _, _, _ = sealed
    restored = packet.read_packet(output)
    history = restored.observation_history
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
        history.header["issues"][0] = ("CHANGED",)
    for name in ("position_keys", "position_lots", "position_basis", "position_realized_counts"):
        assert getattr(restored.native, name).shape == (0,)
    assert history.buffers["position_keys"].shape == (0, 2)
    for name in ("position_lots", "position_basis", "position_value", "position_valid"):
        assert history.buffers[name].shape == (0,)


@pytest.mark.parametrize("family", stage.FAMILIES)
@pytest.mark.parametrize("column", range(7), ids=stage.WALLET_BUCKETS)
def test_qualifier_rejects_each_missing_bucket_column_before_writing(tmp_path, monkeypatch, family, column):
    result = stage.hand_result(family)
    buffers = dict(result.observation_history.buffers)
    buffers["wallet_counts"] = np.delete(buffers["wallet_counts"], column, axis=1)
    result.observation_history = FinancialObservationHistory(buffers=buffers, header=result.observation_history.header)
    monkeypatch.setattr(stage, "FAMILIES", (family,))
    monkeypatch.setattr(stage, "hand_result", lambda _: result)
    output = tmp_path / "witnesses"
    with pytest.raises(ValueError, match="missing wallet bucket column"):
        stage.qualify_packets(output)
    assert not (output / family).exists() and not (output / "blobs").exists()


@pytest.mark.parametrize("column", range(7), ids=stage.WALLET_BUCKETS)
def test_qualifier_rejects_self_consistent_missing_package_column(tmp_path, monkeypatch, column):
    result = stage.hand_result("stat_arb_pair")
    packages = result.native.order_execution.packages
    packages.balance_counts = np.delete(packages.balance_counts.reshape(3, 7), column, axis=1).ravel()
    packages.array_schema = tuple((name, dtype, 6, tuple(c for i, c in enumerate(columns) if i != column))
        if name == "balance_counts" else (name, dtype, width, columns)
        for name, dtype, width, columns in packages.array_schema)
    monkeypatch.setattr(stage, "hand_result", lambda _: result)
    with pytest.raises(ValueError, match="missing or changed wallet bucket column"):
        stage.qualify_packets(tmp_path / "witnesses")


@pytest.mark.parametrize("mutation", ["account_ids", "account_offsets", "wallet_keys", "package_accounts", "command_accounts", "common_fx"])
def test_qualifier_rejects_pooled_rosters_or_account_local_fx(tmp_path, monkeypatch, mutation):
    result = stage.hand_result("cross_exchange")
    buffers = dict(result.observation_history.buffers)
    if mutation == "account_ids":
        buffers["account_ids"] = np.zeros(4, dtype=np.uint32)
    elif mutation == "account_offsets":
        buffers["account_offsets"] = np.array([0, 1, 4], dtype=np.int64)
    elif mutation == "wallet_keys":
        buffers["wallet_keys"] = buffers["wallet_keys"].copy()
        buffers["wallet_keys"][:, 0] = 0
    elif mutation == "package_accounts":
        result.native.order_execution.packages.package_ids[5] = 0
    elif mutation == "command_accounts":
        result.native.order_execution.command_accounts[:] = 0
    else:
        buffers["price_offsets"] = np.array([0, 2, 4], dtype=np.int64)
        for name in ("price_keys", "price_values", "price_revisions", "price_clocks"):
            buffers[name] = np.repeat(buffers[name], 2, axis=0)
    result.observation_history = FinancialObservationHistory(buffers=buffers, header=result.observation_history.header)
    monkeypatch.setattr(stage, "FAMILIES", ("cross_exchange",))
    monkeypatch.setattr(stage, "hand_result", lambda _: result)
    with pytest.raises(ValueError, match="unpooled|common FX"):
        stage.qualify_packets(tmp_path / "witnesses")


@pytest.mark.parametrize("member", ["native__balance_counts", "history__wallet_counts", "orders__command_accounts", "packages__balance_counts"])
def test_missing_rehashed_array_rejected_before_numpy_load(sealed, monkeypatch, member):
    _, output, blobs, _, _, _ = sealed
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
def test_corrupt_blob_rejected_by_all_readers_before_numpy(sealed, monkeypatch, role, reader):
    _, output, blobs, _, _, _ = sealed
    manifest, _ = store.read_bundle(output)
    path = blobs / (manifest["blobs"][role]["encoded_sha256"] + ".blob")
    raw = bytearray(path.read_bytes())
    raw[len(raw) // 2] ^= 1
    path.chmod(0o600)
    path.write_bytes(raw)
    forbid_numpy_load(monkeypatch)
    with pytest.raises(ValueError, match="encoded payload hash/length mismatch"):
        reader(output)


@pytest.mark.parametrize("role", ["entry", "policy"])
def test_qualifier_rejects_resealed_changed_metadata(tmp_path, monkeypatch, role):
    write = packet.write_packet

    def changed(output, result, *, store_dir, entry, policy, max_store_bytes):
        if role == "entry":
            entry = {**entry, "accounts": [99]}
        else:
            policy = {**policy, "native_output_claim": True}
        write(output, result, store_dir=store_dir, entry=entry, policy=policy, max_store_bytes=max_store_bytes)

    monkeypatch.setattr(packet, "write_packet", changed)
    with pytest.raises(ValueError, match="packet request/entry/policy changed"):
        stage.qualify_packets(tmp_path / "witnesses")


def test_qualifier_returns_bounded_shapes_status_and_custody_without_overwrite(tmp_path):
    root = tmp_path / "witnesses"
    summary = stage.qualify_packets(root)
    assert summary["schema"] == "quantbt.q121164.stage2_packet_gate.v1"
    assert summary["status"] == stage.STATUS
    assert summary["packet_count"] == summary["maximum_packets"] == 2
    assert [r["family"] for r in summary["packet_refs"]] == list(stage.FAMILIES)
    blobs = list((root / "blobs").glob("*.blob"))
    assert len(blobs) == summary["blob_count"] <= summary["maximum_blobs"] == 10
    assert sum(p.stat().st_size for p in blobs) == summary["blob_bytes"] <= stage.MAX_BLOB_STORE_BYTES
    retained = sum(p.stat().st_size for p in root.rglob("*") if p.is_file())
    assert retained == summary["retained_packet_bytes"]
    assert retained + len(store.json_bytes(summary)) < summary["maximum_witness_bytes"] == 1024**2
    assert {p.name for p in root.iterdir()} == {*stage.FAMILIES, "blobs"}
    for row in summary["packet_refs"]:
        output = Path(row["packet_dir"])
        assert output.is_absolute() and output.parent == root
        assert row["status"] == stage.STATUS and row["wallet_bucket_width"] == 7
        assert row["history_buffer_count"] == 24 and row["derivative_position_count"] == 0
        assert row["snapshot_count"] == 2
        assert row["wallet_buckets"] == list(stage.WALLET_BUCKETS)
        manifest, payloads = store.read_bundle(output)
        assert row["blobs"] == manifest["blobs"]
        assert sha256(Path(row["manifest"]).read_bytes()).hexdigest() == row["manifest_sha256"]
        assert sum(map(len, payloads.values())) <= summary["maximum_packet_decoded_bytes"]
        for role in ("header", "request", "entry", "policy"):
            assert row[role + "_sha256"] == manifest["blobs"][role]["raw_sha256"]
        restored = packet.read_packet(output)
        assert row["arrays"] == gate.compare_packet(stage.hand_result(row["family"]), restored)
        expected = (1, 3, [0, 1, 2], [0, 3, 6]) if row["family"] == "stat_arb_pair" else (2, 2, [0, 2, 4], [0, 4, 8])
        assert (row["account_count"], row["currency_count"], row["offsets"]["account_offsets"], row["offsets"]["wallet_offsets"]) == expected
    assert "NOT actual financial/native parity" in summary["limitations"][0]
    for name in ("new_financial_accounts", "new_native_sessions", "native_imports", "native_restorations",
                 "network_requests", "builds", "actual_native_output_packets"):
        assert summary[name] == 0
    before = {str(p): p.read_bytes() for p in root.rglob("*") if p.is_file()}
    with pytest.raises(ValueError, match="fresh packet witness directory"):
        stage.qualify_packets(root)
    assert before == {str(p): p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.mark.parametrize("bound", ["MAX_BLOB_STORE_BYTES", "MAX_PACKET_DECODED_BYTES", "MAX_WITNESS_BYTES", "MAX_BLOBS"])
def test_qualifier_fails_closed_on_byte_and_blob_caps(tmp_path, monkeypatch, bound):
    monkeypatch.setattr(stage, bound, 1)
    with pytest.raises(ValueError, match="budget exceeded"):
        stage.qualify_packets(tmp_path / "witnesses")


def test_unknown_family_cannot_create_an_unregistered_packet():
    with pytest.raises(ValueError, match="unknown Stage2 hand packet family"):
        stage.hand_result("triangular")
