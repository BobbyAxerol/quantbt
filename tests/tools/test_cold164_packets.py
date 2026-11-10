import io
from pathlib import Path
import zipfile

import numpy as np
import pytest

from tools.q121_runtime.cold164.boundary import ColdBoundary, ColdViolation, forbidden
from tools.q121_runtime.cold164.packets import decode_arrays, freeze, read_packet
from tools.q121_runtime import campaign164_store as store


def archive(array=None, name="history__nav"):
    array = np.array([100., np.nan]) if array is None else array
    stream = io.BytesIO();np.savez_compressed(stream, **{name: array})
    spec = {name: {"dtype": array.dtype.str, "shape": list(array.shape), "fortran_order": False}}
    return stream.getvalue(), spec


def test_numeric_decode_is_owned_readonly_and_nan_preserving():
    raw, specs = archive();result = decode_arrays(raw, specs)
    assert result["history__nav"][0] == 100. and np.isnan(result["history__nav"][1])
    with pytest.raises(ValueError):
        result["history__nav"].setflags(write=True)
    with pytest.raises(TypeError):
        result["another"] = None


@pytest.mark.parametrize("array", [np.array([object()], dtype=object), np.array(["x"]), np.array([1j])])
def test_non_numeric_or_pickle_arrays_reject(array):
    raw, specs = archive(array)
    with pytest.raises(ValueError):
        decode_arrays(raw, specs)


@pytest.mark.parametrize("name", ["../secret", "history__nav/child", "unknown__nav"])
def test_archive_path_or_unknown_group_reject(name):
    raw, specs = archive(name=name)
    with pytest.raises(ValueError):
        decode_arrays(raw, specs)


def test_mismatched_dimensions_duplicate_members_and_expansion_reject():
    raw, specs = archive();specs["history__nav"]["shape"] = [10**8]
    with pytest.raises(ValueError, match="descriptor"):
        decode_arrays(raw, specs)
    source = zipfile.ZipFile(io.BytesIO(raw));data = source.read(source.namelist()[0]);stream = io.BytesIO()
    with pytest.warns(UserWarning):
        with zipfile.ZipFile(stream, "w") as out:
            out.writestr("history__nav.npy", data);out.writestr("history__nav.npy", data)
    with pytest.raises(ValueError):
        decode_arrays(stream.getvalue(), specs)
    raw, specs = archive(np.zeros(600000))
    with pytest.raises(ValueError, match="expanded budget"):
        decode_arrays(raw, specs)


def test_manifest_hash_must_be_pinned_before_reading_any_blob(tmp_path):
    (tmp_path / "packet-manifest.json").write_bytes(b"{}")
    (tmp_path / "stage3-native-extra.json").write_bytes(b"{}")
    with pytest.raises(ValueError, match="pin mismatch"):
        read_packet(tmp_path, manifest_sha256="0" * 64, extra_sha256="0" * 64, allowed_store_root=tmp_path)


def test_no_symlink_packet_path(tmp_path):
    (tmp_path / "link").symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError):
        read_packet(tmp_path / "link", manifest_sha256="0" * 64, extra_sha256="0" * 64, allowed_store_root=tmp_path)


def test_recursive_metadata_freeze():
    value = freeze({"rows": [{"id": 1}]})
    with pytest.raises(TypeError):
        value["rows"][0]["id"] = 2


@pytest.mark.parametrize("array", [np.asfortranarray(np.array([[1., 2.], [3., 4.]])),
                                    np.array([1, 2], dtype=">i8")])
def test_fortran_and_endian_semantics_survive_without_copying_into_writable_storage(array):
    raw, specs = archive(array)
    specs["history__nav"]["fortran_order"] = bool(array.flags.f_contiguous and not array.flags.c_contiguous)
    new = decode_arrays(raw, specs)["history__nav"]
    assert np.array_equal(new, array) and new.dtype == array.dtype
    with pytest.raises(ValueError):
        new.setflags(write=True)


def sealed_packet(tmp_path):
    root, blobs = tmp_path / "packet", tmp_path / "blobs"
    raw, specs = archive()
    payloads = {role: b"{}" for role in store.ROLES}
    payloads["arrays"] = raw
    store.seal(root, blobs, payloads, specs)
    extra_raw, extra_specs = archive(np.array([99.]), name="native__account_nav")
    refs = store.BlobStore(blobs).put_many({"arrays": (extra_raw, "gzip+npz"), "header": (b"{}", "gzip")})
    extra = {"schema": "quantbt.q121164.stage3.native_extra.v1", "store": str(blobs), "blobs": refs,
             "arrays": extra_specs, "legacy_reservation_view": "UNSIGNED_CANONICAL_IDS_PRESERVED_SIGNED_ALIAS_NOT_REQUIRED"}
    store.write_file(root, "stage3-native-extra.json", store.json_bytes(extra))
    return root, blobs


def read_sealed(root, allowed):
    return read_packet(root, manifest_sha256=store.digest((root / store.MANIFEST).read_bytes()),
                       extra_sha256=store.digest((root / "stage3-native-extra.json").read_bytes()),
                       allowed_store_root=allowed)


def test_full_cold_blob_decode_checks_both_manifests_and_preserves_exact_bytes(tmp_path):
    root, _ = sealed_packet(tmp_path);new = read_sealed(root, tmp_path)
    assert set(new.arrays) == {"history__nav", "native__account_nav"}
    assert new.arrays["native__account_nav"][0] == 99.
    assert new.payload_digests["request"] == store.digest(b"{}")
    assert len(new.payload_digests) == 7


def test_blob_corruption_and_outside_store_are_rejected(tmp_path):
    root, blobs = sealed_packet(tmp_path)
    with pytest.raises(ValueError):
        read_sealed(root, tmp_path / "different-root")
    manifest = store.json_object((root / store.MANIFEST).read_bytes())
    ref = manifest["blobs"]["arrays"];path = blobs / (ref["encoded_sha256"] + ".blob")
    path.chmod(0o600);path.write_bytes(b"x" * ref["encoded_bytes"])
    with pytest.raises(ValueError, match="hash/length mismatch"):
        read_sealed(root, tmp_path)


@pytest.mark.parametrize("name", ["_quantbt_native", "quantbt", "quantbt.core.engine", "quantbt.backends.native_portfolio"])
def test_cold_import_denial_is_fail_sticky_even_if_caught(name):
    guard = ColdBoundary()
    assert forbidden(name)
    with pytest.raises(ColdViolation):
        guard.find_spec(name)
    assert guard.violations == [name]


@pytest.mark.parametrize("event,args", [("socket.connect", ()), ("subprocess.Popen", ()),
                                        ("os.fork", ()), ("ctypes.dlopen", ("native.so",))])
def test_cold_audit_denies_process_network_and_dynamic_native(event, args):
    guard = ColdBoundary()
    with pytest.raises(ColdViolation):
        guard.audit(event, args)
    assert guard.violations
