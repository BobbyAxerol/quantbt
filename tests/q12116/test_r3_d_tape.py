"""Chronological tapes preserve the complete calendar and producer cutoff."""

from dataclasses import replace

import pandas as pd
import pytest

from quantbt import ChronologicalOHLCV1, CloseIngressOHLCV1, OrderAction, OrderType, QuantBTEndpoint
from quantbt.backends.native_event_chronological_tape import bind_commands
from quantbt.core.order_compiler import compile_order_commands
from .test_r3_b_chronology import FLAT, _command, _market, _run


@pytest.mark.parametrize("version", (4, 5))
def test_clock_identity_cannot_alias_an_interior_close_or_command_timestamp(version):
    frame = _market(FLAT, FLAT, FLAT, FLAT)
    # Non-overlapping opens that leave a gap after each interior close.
    opens = (int(frame.index[0].value) - 30, int(frame.index[0].value) + 30, int(frame.index[1].value) + 30,
             int(frame.index[2].value) + 30)
    profile = ChronologicalOHLCV1 if version == 4 else CloseIngressOHLCV1
    chronology = profile(opens, "OHLC")
    command = _command(frame, 1, "entry")
    close_mutated = pd.DatetimeIndex((frame.index[0], frame.index[1] + pd.Timedelta(nanoseconds=1),
                                      frame.index[2], frame.index[3]))

    def bind(index, order):
        compiled = compile_order_commands(index, (order,), {"X": 0})
        _, identity = bind_commands(chronology=chronology, compiled=compiled, idx=index)
        return compiled, identity

    compiled, before = bind(frame.index, command)
    aligned = replace(command, timestamp=close_mutated[1]) if version == 4 else command
    altered, after = bind(close_mutated, aligned)
    assert compiled.command_bar.tolist() == altered.command_bar.tolist() == [1]
    assert before != after
    moved = replace(
        command, timestamp=command.timestamp - pd.Timedelta(nanoseconds=1),
    )
    if version == 4:
        for index, wrong_clock in ((close_mutated, command), (frame.index, moved)):
            with pytest.raises(ValueError, match="exact effective close label"):
                bind(index, wrong_clock)
        return
    compiled_moved, command_time_changed = bind(frame.index, moved)
    assert compiled_moved.command_bar.tolist() == [1]
    assert len({before, after, command_time_changed}) == 3


def test_compiler_does_not_let_callers_make_a_primitive_buffer_writable_again():
    frame = _market(FLAT, FLAT)
    compiled = compile_order_commands(frame.index, (_command(frame, 1, "entry"),), {"X": 0})
    for array in (compiled.command_qty, compiled.command_ptr, compiled.original_index):
        with pytest.raises(ValueError, match="WRITEABLE"):
            array.setflags(write=True)


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
def test_equal_clock_keeps_tape_order_and_first_fill_priority(backend, version):
    frame = _market(FLAT, FLAT)
    first, second = (_command(frame, 1, name) for name in ("first", "second"))
    left = _run(frame, (first, second), version, backend, capacity=(0, 1))
    right = _run(frame, (second, first), version, backend, capacity=(0, 1))
    assert [fill.order_id for fill in left.fills] == ["first"]
    assert [fill.order_id for fill in right.fills] == ["second"]
    assert left.equity.equals(right.equity)
    key = "chronological_command_timing_fingerprint"
    assert left.metadata[key] != right.metadata[key]


class CloseActor:
    def on_bar_close(self, context):
        if context.bar_index == 0:
            return (
                _command_on_context(context, "waiting", kind=OrderType.LIMIT, price=98.),
                _command_on_context(context, "enter"),
            )
        if context.bar_index == 1:
            return (_command_on_context(context, None, action=OrderAction.CANCEL, target_order_id="waiting"),)
        return ()


def _command_on_context(context, order_id, *, action=OrderAction.PLACE, kind=OrderType.MARKET, **fields):
    from quantbt import OrderCommand, OrderSide
    if action is OrderAction.CANCEL:
        return OrderCommand(context.timestamp, action=action, **fields)
    return OrderCommand(context.timestamp, symbol="X", side=OrderSide.BUY,
                        order_type=kind, qty=1., order_id=order_id, **fields)


@pytest.mark.parametrize("backend", ["python", "rust"])
def test_audit_records_engine_owned_cutoffs_for_actual_callback_batches(backend):
    frame = _market(FLAT, FLAT, (100, 100, 90, 90))
    openings = tuple((frame.index - pd.Timedelta(hours=4)).asi8.tolist())
    endpoint = QuantBTEndpoint.event_driven_chronological(
        chronology=ChronologicalOHLCV1(openings, "OHLC"), input_mode="strategy",
        backend=backend, profile="audit", initial_capital=1000., slippage_bps=0.,
        use_funding=False, qty_step=1.,
    )
    result = endpoint.simulate(data=frame, symbols=["X"], strategy=CloseActor())
    proof = result.metadata["chronological_command_provenance_v1"]
    assert proof["source"] == "engine_callback_emission"
    assert proof["batches"] == (
        ("on_bar_close", frame.index[0].value, frame.index[1].value, 0, 2),
        ("on_bar_close", frame.index[1].value, frame.index[2].value, 2, 3),
    )
    assert len(proof["tape_fingerprint"]) == len(proof["fingerprint"]) == 64
    assert len(result.metadata["emitted_command_tape"]) == 3
    assert [(fill.order_id, fill.price) for fill in result.fills] == [("enter", 100.)]
    revised = frame.copy()
    revised.loc[revised.index[-1], ["low", "close"]] = [70., 80.]
    other = endpoint.simulate(data=revised, symbols=["X"], strategy=CloseActor())
    assert other.metadata["chronological_command_provenance_v1"] == proof
    assert other.equity.iloc[-1] == result.equity.iloc[-1] - 10.
