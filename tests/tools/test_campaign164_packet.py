"""Pure small-buffer controls; no native account, market input or network."""
import io
from types import SimpleNamespace
import zipfile

import numpy as np
import pytest

from quantbt.backends.financial_observations import FinancialObservationHistory
from tools.q121_runtime import campaign164_packet as packet, campaign164_store as store
from tools.q121_runtime import pilot164_packet as pilot


def result():
    native = SimpleNamespace(**{n: 0 for n in pilot.NATIVE_FIELDS})
    for name in pilot.NATIVE_ARRAYS:
        setattr(native, name, np.arange(4, dtype=np.int64))
    native.nav, native.status, native.lifecycle_status = 20000., "VALID", "COMPLETE"
    native.position_basis = np.asfortranarray(np.array([[1., -0.], [np.nan, 4.]]))
    native.balance_keys = np.array([1, 2], dtype=">u4")
    order = SimpleNamespace(**{n: 0 for n in pilot.ORDER_FIELDS})
    order.reports_available = True
    order.array_schema = (("report_codes", "uint8", 2, ("kind", "detail")),
                          ("report_values", "int64", 1, ("count",)))
    order.report_codes = np.array([3, 0], dtype=np.uint8)
    order.report_values = None
    packages = SimpleNamespace(**{n: [] for n in packet.PACKAGE_FIELDS})
    packages.schema_version, packages.audit_available = 1, True
    packages.array_schema = (("trace_values", "int64", 2, ("at", "count")),)
    packages.trace_values = np.array([10, 1000], dtype=np.int64)
    order.packages, native.order_execution = packages, order
    buffers = {n: np.array([], dtype=np.int64) for n in packet.HISTORY_ARRAYS}
    buffers.update(nav=np.array([20000., np.nan]), valid=np.array([True, False]))
    history = FinancialObservationHistory(buffers=buffers,
        header=dict(schema_version=1, complete=True, issues=((), ("MISSING_SOURCE",))))
    return SimpleNamespace(native=native, observation_history=history)


@pytest.fixture
def sealed(tmp_path):
    output, blobs = tmp_path / "run", tmp_path / "blobs"
    entry = dict(key="small-family", facade="family", source_pins={"fixture": "exact"},
                 request=' { "unicode": "\\u00e9", "amount": 1.00 }\n')
    policy = dict(view={"cutoff": 10}, decisions=[dict(status="RETAINED")], commands=[])
    original = result()
    packet.write_packet(output, original, store_dir=blobs, entry=entry, policy=policy)
    return output, blobs, original, entry, policy


def manifest(output):
    return store.json_object((output / store.MANIFEST).read_bytes())


def change_manifest(output, value):
    target = output / store.MANIFEST
    target.chmod(0o600)
    target.write_bytes(store.json_bytes(value))


def replace_payload(output, blobs, role, raw):
    value = manifest(output)
    value["blobs"][role] = store.put_blob(blobs, raw, role)
    change_manifest(output, value)


def no_numpy_load(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("numpy.load reached before full validation")
    monkeypatch.setattr(packet.np, "load", forbidden)


def test_complete_roundtrip_preserves_original_bits_widths_headers_and_metadata(sealed):
    output, _, original, entry, policy = sealed
    new = packet.read_packet(output)
    for name in pilot.NATIVE_ARRAYS:
        before, after = getattr(original.native, name), getattr(new.native, name)
        assert after.dtype == before.dtype and after.shape == before.shape
        assert after.tobytes(order="A") == before.tobytes(order="A")
    assert new.native.position_basis.flags.f_contiguous
    for name in pilot.NATIVE_FIELDS:
        assert getattr(new.native, name) == getattr(original.native, name)
    assert new.native.order_execution.report_values is None
    np.testing.assert_array_equal(new.native.order_execution.report_codes, [3, 0])
    assert new.native.order_execution.report_codes.dtype == np.dtype("uint8")
    np.testing.assert_array_equal(new.native.order_execution.packages.trace_values, [10, 1000])
    assert new.native.order_execution.packages.leg_dispositions == []
    assert set(new.observation_history.buffers) == set(original.observation_history.buffers)
    for name, before in original.observation_history.buffers.items():
        after = new.observation_history.buffers[name]
        assert before.dtype == after.dtype and before.tobytes() == after.tobytes()
        assert not after.flags.writeable
    assert new.observation_history.header == original.observation_history.header
    assert packet.read_entry(output) == entry and packet.read_policy(output) == policy
    value, payloads = store.read_bundle(output)
    assert payloads["request"] == entry["request"].encode()
    assert set(value["blobs"]) == store.ROLES


def test_migration_keeps_every_original_file_byte_and_does_not_touch_source(tmp_path):
    old, new, blobs = (tmp_path / n for n in ("old", "new", "blobs"))
    old.mkdir()
    original = result()
    pilot.write(old, original)
    entry = dict(request='{"a":1.00}\n', facade="generic", key="old")
    (old / "entry.json").write_bytes(store.json_bytes(entry))
    (old / "policy.json").write_bytes(b'{"decisions": [], "commands": []}\n')
    before = {p.name: p.read_bytes() for p in old.iterdir()}
    packet.migrate_packet(old, new, blobs, max_store_bytes=88 * 1024**2)
    _, payloads = store.read_bundle(new)
    for role, name in (("arrays", "buffers.npz"), ("header", "buffer-header.json"),
                       ("entry", "entry.json"), ("policy", "policy.json")):
        assert payloads[role] == before[name]
    assert before == {p.name: p.read_bytes() for p in old.iterdir()}
    assert packet.read_entry(new) == entry
    restored = packet.read_packet(new)
    assert restored.native.position_basis.tobytes(order="A") == original.native.position_basis.tobytes(order="A")
    failed, capped = tmp_path / "failed", tmp_path / "capped"
    with pytest.raises(ValueError, match="store byte budget"):
        packet.migrate_packet(old, failed, capped, max_store_bytes=1)
    assert (failed / store.INTENT).is_file() and not (failed / store.MANIFEST).exists()
    assert not list(capped.glob("*.blob"))
    assert before == {p.name: p.read_bytes() for p in old.iterdir()}


def test_identical_payloads_share_blobs_but_facade_entry_remains_distinct(sealed, tmp_path):
    output, blobs, original, entry, policy = sealed
    other = tmp_path / "other"
    packet.write_packet(other, original, store_dir=blobs, entry={**entry, "facade": "generic"}, policy=policy)
    first, second = manifest(output), manifest(other)
    for role in store.ROLES - {"entry"}:
        assert first["blobs"][role] == second["blobs"][role]
    assert first["blobs"]["entry"] != second["blobs"]["entry"]


def test_pre_native_request_blob_exact_shares_with_finished_packet(tmp_path):
    blobs = tmp_path / "blobs"
    entry = {"request": '{"canonical":1.00}\n'}
    custodian = store.BlobStore(blobs, max_store_bytes=88 * 1024**2)
    request_ref = custodian.put(entry["request"].encode(), encoding="gzip")
    output = tmp_path / "run"
    packet.write_packet(output, result(), store_dir=blobs, entry=entry, policy={}, max_store_bytes=88 * 1024**2)
    assert manifest(output)["blobs"]["request"] == request_ref


def test_packet_cap_failure_retains_intent_without_publishing_any_blobs(tmp_path):
    output, blobs = tmp_path / "run", tmp_path / "blobs"
    with pytest.raises(ValueError, match="store byte budget"):
        packet.write_packet(output, result(), store_dir=blobs, entry={"request": "{}"}, policy={}, max_store_bytes=1)
    assert (output / store.INTENT).is_file() and not (output / store.MANIFEST).exists()
    assert not list(blobs.glob("*.blob"))


@pytest.mark.parametrize("mutation", ["unknown", "version", "missing_role", "bad_budget", "bool_budget", "unsafe_store", "missing_array"])
def test_bad_manifest_rejected_before_numpy(sealed, monkeypatch, mutation):
    output, _, _, _, _ = sealed
    value = manifest(output)
    if mutation == "unknown": value["unregistered"] = True
    elif mutation == "version": value["version"] = True
    elif mutation == "missing_role": del value["blobs"]["policy"]
    elif mutation == "bad_budget": value["blobs"]["header"]["raw_bytes"] = store.MAX_DECODED + 1
    elif mutation == "bool_budget": value["blobs"]["header"]["encoded_bytes"] = True
    elif mutation == "unsafe_store": value["store"] += "/../escape"
    else: del value["arrays"]["native__balance_keys"]
    change_manifest(output, value)
    no_numpy_load(monkeypatch)
    with pytest.raises(ValueError): packet.read_packet(output)


@pytest.mark.parametrize("reader", [packet.read_packet, packet.read_entry, packet.read_policy])
def test_every_reader_requires_all_payloads(sealed, reader, monkeypatch):
    output, blobs, _, _, _ = sealed
    ref = manifest(output)["blobs"]["policy"]
    (blobs / (ref["encoded_sha256"] + ".blob")).unlink()
    no_numpy_load(monkeypatch)
    with pytest.raises(ValueError, match="missing payload"): reader(output)


@pytest.mark.parametrize("field", ["native", "orders", "history_header", "packages", "order_array_schema"])
def test_missing_header_fields_rejected(sealed, monkeypatch, field):
    output, blobs, _, _, _ = sealed
    _, payloads = store.read_bundle(output)
    header = store.json_object(payloads["header"])
    del header[field]
    replace_payload(output, blobs, "header", store.json_bytes(header))
    no_numpy_load(monkeypatch)
    with pytest.raises(ValueError, match="header"): packet.read_packet(output)


def test_request_bytes_must_agree_with_entry(sealed, monkeypatch):
    output, blobs, _, _, _ = sealed
    replace_payload(output, blobs, "request", b'{"changed":true}')
    no_numpy_load(monkeypatch)
    with pytest.raises(ValueError, match="request bytes"): packet.read_packet(output)


def test_writer_rejects_objects_before_creating_packet(tmp_path):
    original = result()
    original.native.position_basis = np.array([object()], dtype=object)
    with pytest.raises(TypeError, match="object arrays"):
        packet.write_packet(tmp_path / "run", original, store_dir=tmp_path / "blobs", entry={"request": "{}"}, policy={})
    assert not (tmp_path / "run").exists()


def test_requested_audit_package_array_cannot_silently_disappear(tmp_path):
    original=result()
    original.native.order_execution.packages.trace_values=None
    with pytest.raises(ValueError,match="requested audit package arrays"):
        packet.write_packet(tmp_path/"run",original,store_dir=tmp_path/"blobs",entry={"request":"{}"},policy={})
    assert not (tmp_path/"run").exists()


@pytest.mark.parametrize("mutation", ["object", "unknown", "missing", "truncated", "duplicate", "symlink", "oversize_header", "huge_shape"])
def test_npz_validation_precedes_numpy_load(sealed, monkeypatch, mutation):
    output, blobs, _, _, _ = sealed
    _, payloads = store.read_bundle(output)
    with zipfile.ZipFile(io.BytesIO(payloads["arrays"])) as archive:
        members = {n: archive.read(n) for n in archive.namelist()}
    name = "native__balance_keys.npy"
    if mutation == "object":
        stream = io.BytesIO()
        np.save(stream, np.array([None], dtype=object), allow_pickle=True)
        members[name] = stream.getvalue()
    elif mutation == "unknown": members["../../escape.npy"] = members[name]
    elif mutation == "missing": del members[name]
    elif mutation == "truncated": members[name] = members[name][:-1]
    elif mutation == "oversize_header": members[name] = b"\x93NUMPY\x02\x00" + (packet.MAX_NPY_HEADER + 1).to_bytes(4, "little")
    elif mutation == "huge_shape":
        header = repr(dict(descr="<u4", fortran_order=False, shape=(store.MAX_DECODED,))).encode() + b"\n"
        members[name] = b"\x93NUMPY\x01\x00" + len(header).to_bytes(2, "little") + header
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for member, raw in members.items():
            if mutation == "symlink" and member == name:
                info = zipfile.ZipInfo(member)
                info.create_system, info.external_attr = 3, 0o120777 << 16
                archive.writestr(info, raw)
            else: archive.writestr(member, raw)
        if mutation == "duplicate":
            with pytest.warns(UserWarning, match="Duplicate"):
                archive.writestr(name, members[name])
    replace_payload(output, blobs, "arrays", stream.getvalue())
    no_numpy_load(monkeypatch)
    with pytest.raises(ValueError): packet.read_packet(output)


def test_npz_expansion_budget_checked_without_numpy(monkeypatch):
    stream = io.BytesIO()
    np.savez_compressed(stream, native__balance_keys=np.zeros(4096, dtype=np.int64))
    monkeypatch.setattr(store, "MAX_DECODED", 4096)
    no_numpy_load(monkeypatch)
    with pytest.raises(ValueError, match="decompression budget"): packet._inspect_npz(stream.getvalue())
