"""Literal source/dispatch ties, with no account or native execution."""
from dataclasses import replace
from types import SimpleNamespace as NS

import numpy as np
import pytest

from quantbt.core.carry import CarryBundle, CarryEvent
from tools.q121_runtime.joint166_accounting import AccountingMismatch, UnsupportedAccounting, _a
from tools.q121_runtime.joint166_price_order import source_prices


def array(value, dtype="int64"):
    result = np.asarray(value, dtype=dtype).reshape(-1)
    result.setflags(write=False)
    return result


def fixture():
    close = CarryEvent(1, "fx", (1, 100), 10, 10, 7, 1, reference="100", received_at=10)
    opening = replace(close, event_id=2, source_sequence=2, reference="101")
    request = NS(as_of=20, carry_bundle=CarryBundle((opening, close)),
                 observation_plan=NS(capture_events=True))
    history = NS(schema_version=1, complete=True, clocks=array([[10]*4, [10]*4]),
        identities=array([[1, 7, 1], [2, 7, 2]], "uint64"), kinds=array([1, 1], "uint8"))
    return request, NS(observation_history=history), close, opening


def test_tied_price_vintages_use_committed_order_not_request_append_order():
    request, native, close, opening = fixture()
    assert source_prices(request, native, read_array=_a) == [close, opening]
    assert request.carry_bundle.events == (opening, close)


@pytest.mark.parametrize("part", ("missing", "duplicate", "clock", "source", "kind", "incomplete"))
def test_missing_or_forged_dispatch_evidence_never_selects_a_guessed_price(part):
    request, native, _, _ = fixture()
    h = native.observation_history
    if part == "missing": h.identities = array([[1, 7, 1], [3, 7, 2]], "uint64")
    if part == "duplicate": h.identities = array([[1, 7, 1], [1, 7, 1]], "uint64")
    if part == "clock": h.clocks = array([[10]*4, [10, 10, 11, 11]])
    if part == "source": h.identities = array([[1, 7, 1], [2, 8, 2]], "uint64")
    if part == "kind": h.kinds = array([1, 4], "uint8")
    if part == "incomplete": h.complete = False
    with pytest.raises((AccountingMismatch, UnsupportedAccounting)):
        source_prices(request, native, read_array=_a)


def test_ties_without_event_history_are_unsupported_not_last_write_wins():
    request, _, _, _ = fixture()
    with pytest.raises(UnsupportedAccounting, match="committed event history"):
        source_prices(request, read_array=_a)


def test_unique_available_times_do_not_require_unrequested_event_history():
    request, _, first, second = fixture()
    second = replace(second, economic_at=11, available_at=11, received_at=11)
    request.carry_bundle = CarryBundle((second, first))
    assert source_prices(request, read_array=_a) == [first, second]
