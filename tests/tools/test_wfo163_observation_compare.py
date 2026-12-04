from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType
import hashlib
import zipfile

import numpy as np
import pytest

from tools.q121_runtime.wfo163_observation_compare import snapshot


def test_snapshot_preserves_bits_shape_dtype_and_status():
    class Status(str, Enum):
        VALID = "VALID"

    @dataclass(frozen=True)
    class Row:
        values: object
        status: object
        metadata: object

    row = Row(np.array([0., -0., np.nan]), Status.VALID,
        MappingProxyType({"x": np.float64(1.25)}))
    result = snapshot(row)
    assert result["status"] == "VALID"
    assert result["metadata"]["x"] == {"float_hex": float(1.25).hex()}
    assert result["values"] != snapshot(np.array([0., 0., np.nan]))
    assert result["values"] != snapshot(row.values.reshape(1, 3))
    assert result["values"] != snapshot(row.values.astype(np.float32))


def test_object_pointer_and_unknown_snapshot_types_reject():
    with pytest.raises(TypeError, match="object pointers"):
        snapshot(np.array([object()], dtype=object))
    with pytest.raises(TypeError, match="unsupported comparison"):
        snapshot(object())


def test_historical_reference_restores_exact_members_and_rejects_symlink(tmp_path, monkeypatch):
    from tools.q121_runtime import wfo163_observation_compare as tool
    lane = tmp_path / "lane"
    monkeypatch.setattr(tool, "ROOT", tmp_path)
    monkeypatch.setattr(tool, "LANE", lane)
    data = {"_quantbt_native/__init__.py": b"", "_quantbt_native/test.so": b"native-fixture"}
    with zipfile.ZipFile(tmp_path / "native.whl", "w") as archive:
        for name, value in data.items():
            archive.writestr(name, value)
    candidate = dict(wheel="native.whl", files={k: hashlib.sha256(v).hexdigest() for k, v in data.items()})
    target = lane / "scratch/native-import-v2"
    tool._stage_reference(candidate, target)
    assert all((target / k).read_bytes() == v for k, v in data.items())
    other = lane / "scratch/native-import-v4"
    other.symlink_to(target, target_is_directory=True)
    with pytest.raises(ValueError, match="unregistered"):
        tool._stage_reference(candidate, other)
