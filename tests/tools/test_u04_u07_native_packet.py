"""Literal-output transport controls, never native/account execution."""
from types import MappingProxyType, SimpleNamespace as NS
import numpy as np
import pytest

from tools.q121_runtime.pilot164.packet import encode, write_packet, read_packet


def fixture():
    return NS(native=NS(nav=None, status="INVALID", risk_summary={"actual": None},
        position_lots=np.array([-1], dtype="i8"),
        observation_history=NS(valid=np.array([False]), nav=np.array([0.])),
        order_execution=NS(reports_available=True, report_reasons=[None, "risk"],
            report_ids=np.array([2**64-1], dtype="u8"), packages=None)),
        metadata=MappingProxyType({"scope": "literal", "units": ((0, "0.01"),)}),
        observation_history=NS(buffers=MappingProxyType({"nav": np.array([0., 4.75]),
            "valid": np.array([False, True])}), header=MappingProxyType({"complete": True,
            "issues": (("missing",), ())})))


def test_roundtrip_keeps_all_nested_fields_masks_ids_reasons_and_immutable_arrays(tmp_path):
    result = fixture(); output = tmp_path / "out"; store = tmp_path / "store"
    manifest = write_packet(output, result, store_root=store, binding={"request": "fixed"})
    assert len(manifest["arrays"]) == 6
    cold = read_packet(output, store_root=store, binding={"request": "fixed"})
    assert cold.native.nav is None and cold.native.risk_summary == {"actual": None}
    assert cold.native.order_execution.report_reasons == [None, "risk"]
    assert cold.native.order_execution.report_ids.tolist() == [2**64-1]
    assert cold.observation_history.header["issues"] == [["missing"], []]
    np.testing.assert_array_equal(cold.observation_history.buffers["valid"], [False, True])
    with pytest.raises(ValueError):
        cold.native.position_lots.setflags(write=True)
    with pytest.raises(FileExistsError):
        write_packet(output, result, store_root=store, binding={"request": "fixed"})
    with pytest.raises(ValueError, match="binding"):
        read_packet(output, store_root=store, binding={"request": "changed"})


@pytest.mark.parametrize("array", [np.array([object()], dtype=object),
    np.ma.array([1], mask=[False]), np.array(["secret"])])
def test_bad_array_is_rejected_before_any_publication(tmp_path, array):
    result = fixture(); result.native.position_lots = array
    with pytest.raises(ValueError):
        write_packet(tmp_path / "out", result, store_root=tmp_path / "store", binding={})
    assert not (tmp_path / "out").exists() and not (tmp_path / "store").exists()


def test_corrupt_blob_does_not_get_treated_as_valid_or_trigger_execution(tmp_path):
    output = tmp_path / "out"; store = tmp_path / "store"
    write_packet(output, fixture(), store_root=store, binding={})
    blob = next(store.glob("*.blob")); blob.chmod(0o600)
    blob.write_bytes(b"corrupt")
    with pytest.raises(ValueError):
        read_packet(output, store_root=store, binding={})


def test_scalar_nonfinite_unknown_objects_and_excessive_tree_fail_closed():
    for value in (float("nan"), object(), {"$array": "spoof"}):
        result = fixture(); result.native.nav = value
        with pytest.raises((ValueError, TypeError)):
            encode(result)


@pytest.mark.parametrize("origin", [None, "/tmp/quantbt/__init__.py", "namespace"])
def test_wrong_core_origin_blocks_before_any_native_import(monkeypatch, origin):
    from tools.q121_runtime.pilot164 import worker
    monkeypatch.setattr(worker.importlib.util, "find_spec", lambda name: NS(origin=origin))
    with pytest.raises(ValueError, match="before native import"):
        worker.require_core_origin()


def test_exact_candidate_source_origin_is_explicit(monkeypatch):
    from tools.q121_runtime.pilot164 import worker
    origin = str(worker.c.ROOT / "src/quantbt/__init__.py")
    monkeypatch.setattr(worker.importlib.util, "find_spec", lambda name: NS(origin=origin))
    assert worker.require_core_origin() == origin
