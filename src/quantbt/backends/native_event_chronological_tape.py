"""Pre-account binding of prepared commands to a chronological window."""
from __future__ import annotations

import hashlib
import json

import numpy as np

from ..core.event_chronology_contract import expiry_ns
from ..core.order_compiler import (
    CompiledOrderCommandArrays, command_tape_fingerprint, compile_order_commands,
)
from ..core.orders import OrderAction, OrderCommand
from ..core.schema import OrderSide
from .native_event_chronology_orders import validate_native_scopes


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
    # This is admission work, once per call, never another financial execution.
    # Recompilation also catches manually replaced/read-write primitive buffers.
    expected = compile_order_commands(idx, source, {s: j for j, s in enumerate(compiled.symbols)})
    if not compiled.tape_fingerprint or not (
        command_tape_fingerprint(compiled) == compiled.tape_fingerprint == expected.tape_fingerprint
    ):
        raise ValueError("chronological compiled primitives do not match source commands/calendar")
    for name in ("command_qty", "command_price", "command_trigger_price"):
        if not np.isfinite(getattr(compiled, name)).all():
            raise ValueError("chronological compiled prices/quantities must be finite")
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
    identity = dict(schema="chronological-command-timing-v1", primitive=compiled.tape_fingerprint,
        chronology=chronology.fingerprint, expiry_ns=timing)
    fingerprint = hashlib.sha256(json.dumps(identity, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()
    return tuple(command for _, command in rows), fingerprint
