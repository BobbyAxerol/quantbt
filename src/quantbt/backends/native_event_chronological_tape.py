"""Pre-account binding of prepared commands to a chronological window."""
from __future__ import annotations

import hashlib
import json

import numpy as np

from ..core.event_chronology_contract import expiry_ns
from ..core.order_compiler import (
    CompiledOrderCommandArrays, _timestamp_ns, command_tape_fingerprint, compile_order_commands,
    validate_v4_effective_labels,
)
from ..core.orders import OrderAction, OrderCommand
from ..core.schema import OrderSide
from .native_event_chronology_orders import validate_native_scopes


def _digest(identity):
    return hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def _timing_identity(chronology, compiled, idx, expiries):
    closes = idx.as_unit("ns").asi8.astype("<i8", copy=False)
    return _digest(dict(
        schema="chronological-command-timing-v2",
        primitive=compiled.tape_fingerprint,
        chronology=chronology.fingerprint,
        close_clock_sha256=hashlib.sha256(closes.tobytes()).hexdigest(),
        submitted_ns=[_timestamp_ns(command.timestamp) for _, command in compiled.sorted_commands],
        expiry_ns=expiries,
    ))


def callback_tape_provenance(*, chronology, idx, symbols, commands, batches, producer):
    """Bind the chronology's own emission batches to their observed closes.

    Each batch names a half-open row range in the scheduled command tape, the
    callback's context cutoff and the effective bar close label. The source is
    the engine's callback driver. Arbitrary external strategy inputs are not
    part of this producer's execution evidence.
    """
    compiled = compile_order_commands(idx, commands, {symbol: i for i, symbol in enumerate(symbols)})
    expiries = [None if row.expires_at is None else int(expiry_ns(row.expires_at))
                for _, row in compiled.sorted_commands]
    identity = dict(
        schema="quantbt.chronological-command-provenance.v1",
        source="engine_callback_emission",
        producer=producer,
        tape_population="scheduled_before_quantity_preflight",
        tape_fingerprint=_timing_identity(chronology, compiled, idx, expiries),
        batches=tuple(batches),
    )
    return {**identity, "fingerprint": _digest(identity)}


def bind_commands(*, chronology, compiled, idx, commands=None):
    """Validate source/primitive agreement and identify exact timing, not PnL.

    The legacy primitive fingerprint coarsens expiry to a bar. Keep it frozen;
    the separate timing identity below includes the exact boundary. Neither is
    advertised as a complete WFO/account request or a metadata cache key.
    """
    if not isinstance(compiled, CompiledOrderCommandArrays):
        raise TypeError("chronological score requires CompiledOrderCommandArrays")
    count = compiled.n_commands
    rows = compiled.sorted_commands
    if (len(rows) != count or sorted(original for original, _ in rows) != list(range(count))
        or any(not isinstance(command, OrderCommand) for _, command in rows)):
        raise ValueError("chronological compiled source rows must be a complete command permutation")
    if any(command.side is not None and type(command.side) is not OrderSide for _, command in rows):
        raise TypeError('V4/V5 chronological commands require canonical OrderSide enum values')
    if commands is None:
        source = [None] * count
        for original, command in rows:
            source[original] = command
    else:
        source = commands
    if len(source) != count or any(source[original] is not command for original, command in rows):
        raise ValueError("chronological compiled preparation must own the exact command objects")
    validate_v4_effective_labels(chronology, idx, source)
    if not compiled.tape_fingerprint or command_tape_fingerprint(compiled) != compiled.tape_fingerprint:
        raise ValueError("chronological compiled primitives do not match source commands/calendar")
    for name in ("command_qty", "command_price", "command_trigger_price"):
        if not np.isfinite(getattr(compiled, name)).all():
            raise ValueError("chronological compiled prices/quantities must be finite")
    # This is admission work, once per call, never another financial execution.
    # Recompilation also catches manually replaced/read-write primitive buffers.
    expected = compile_order_commands(idx, source, {s: j for j, s in enumerate(compiled.symbols)})
    if compiled.tape_fingerprint != expected.tape_fingerprint:
        raise ValueError("chronological compiled primitives do not match source commands/calendar")
    seen, timing = set(), []
    for row, (_, command) in enumerate(rows):
        chronology.validate_expiry(idx, command)
        if int(compiled.command_bar[row]) <= 0:
            raise ValueError("chronological commands must follow the opening observation")
        if command.action in {OrderAction.PLACE, OrderAction.REPLACE} and command.order_id:
            if command.order_id in seen:
                raise ValueError("chronological order IDs must be unique; use amend or replacement with a new ID")
            seen.add(command.order_id)
        timing.append(None if command.expires_at is None else int(expiry_ns(command.expires_at)))
    return tuple(command for _, command in rows), _timing_identity(chronology, compiled, idx, timing)
