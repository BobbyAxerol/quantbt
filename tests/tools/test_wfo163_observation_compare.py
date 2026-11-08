from dataclasses import dataclass
from enum import Enum
from types import MappingProxyType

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
