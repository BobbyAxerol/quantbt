"""Pure IPC work admission boundaries; no execution or subprocess."""
from __future__ import annotations

from copy import deepcopy

import pytest

from .test_reactive_native_work import cold
from .test_reactive_process_work import packet


def nested(depth):
    result = None
    for _ in range(depth):
        result = [result]
    return result


@pytest.mark.parametrize("payload,reason", [
    ({str(i): 0 for i in range(65)}, "exact JSON scalars"),
    ("x" * 2049, "exact JSON scalars"),
    (nested(9), "node/depth"),
    ([[0] * 8 for _ in range(64)], "node/depth"),
    ({str(i): "x" * 2048 for i in range(64)}, "encoded bound"),
    ({str(i): "\u00e9" * 1024 for i in range(64)}, "encoded bound"),
])
def test_independent_work_packet_bounds(cold, payload, reason):
    with pytest.raises(ValueError, match=reason):
        cold.process.detach_process_work_candidate(payload)


def test_work_packet_clone_is_lossless_detached_and_uint64_exact(cold):
    value = packet(cold)
    value["capture"]["native_work"]["physical"].update(commands=(1 << 64) - 1, committed_fills=(1 << 53) + 1)
    original = deepcopy(value)
    detached = cold.process.detach_process_work_candidate(value)
    assert detached == original and detached is not value
    detached["capture"]["native_work"]["physical"]["commands"] = 0
    assert value == original
