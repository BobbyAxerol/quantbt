"""Keep a modeled venue decision tied to the command and execution inputs."""

from __future__ import annotations

from dataclasses import fields
from decimal import Decimal
from functools import cached_property

import pandas as pd

from ..contracts._shared import content_digest
from .constraints import _instrument_map
from .schema import MarginMode, OmsMode

MAPPING = "venue_execution_mapping_v1"
BINDING = "venue_modeled_execution_binding_v2"


def venue_digest(command) -> str:
    """Bind only adapter-owned metadata, leaving user report annotations free."""
    body = {f.name: getattr(command, f.name) for f in fields(command)
            if f.name not in ("metadata", "venue_digest")}
    for key in ("timestamp", "expires_at"):
        if body[key] is not None:
            stamp = pd.Timestamp(body[key])
            if stamp.tzinfo is None or pd.isna(stamp):
                raise ValueError("venue command requires an aware clock")
            body[key] = int(stamp.value)
    return content_digest(dict(command=body, mapping=command.metadata[MAPPING],
                               binding=command.metadata[BINDING]))


def bound(command):
    metadata = command.metadata or {}
    return command.venue_digest is not None or MAPPING in metadata or BINDING in metadata


def check_identity(command):
    if not bound(command):
        return
    try:
        if command.venue_digest == venue_digest(command):
            return
    except (TypeError, KeyError, ValueError, OverflowError):
        pass
    raise ValueError("venue command or mapping changed. Lower the original typed order again")


def calendar_digest(index, chronology):
    return content_digest(dict(closing_ns=list(map(int, index.as_unit("ns").asi8)),
                               opening_ns=list(map(int, chronology.opening_ns))))


class VenueExecutionCheck:
    """Validate only mapped commands. Cache the calendar once per run."""

    def __init__(self, index, chronology, account, execution, symbols, sizes, constraints,
                 *, ticks=None, instruments=None):
        self.index = index
        self.chronology = chronology
        self.account = account
        self.execution = execution
        self.symbols = symbols
        self.sizes = sizes
        self.constraints = constraints
        self.ticks = ticks
        self.instruments = instruments

    @cached_property
    def calendar(self):
        return calendar_digest(self.index, self.chronology)

    @cached_property
    def policy(self):
        return self.chronology.fingerprint

    @cached_property
    def specs(self):
        return _instrument_map(self.instruments)

    def validate(self, commands, *, effective_bar=None):
        for cmd in commands:
            if bound(cmd):
                self._validate(cmd, effective_bar)

    def _validate(self, cmd, effective_bar):
        from .event_chronology_contract import ChronologicalOHLCV1

        check_identity(cmd)
        binding = cmd.metadata[BINDING]
        if (type(self.chronology) is not ChronologicalOHLCV1
                or self.policy != binding["execution_policy_fingerprint"]
                or self.calendar != binding["calendar_fingerprint"]
                or effective_bar is not None and effective_bar != binding["bar_index"]):
            raise ValueError("venue execution requires the original V4 calendar, policy and opening")
        if (self.account.base_currency != binding["currency"]
                or self.account.margin_mode is not MarginMode.CROSS
                or self.account.oms_mode is not OmsMode.NETTING
                or cmd.symbol not in self.symbols):
            raise ValueError("venue command account or instrument changed")
        col = self.symbols.index(cmd.symbol)
        if self.ticks is None:
            spec = self.specs.get(cmd.symbol)
            if spec is None or spec.contract_size != float(binding["multiplier"]):
                raise ValueError("venue command requires the original instrument and contract size")
            tick = spec.tick_size
        else:
            tick = self.ticks[col]
        step = float(binding["quantity_quantum"])
        minimum_qty = float(binding["minimum_lots"] * Decimal(binding["quantity_quantum"]))
        minimum = max(self.constraints.min_notional[col], self.execution.min_order_notional)
        if (self.sizes[col] != float(binding["multiplier"])
                or tick != float(binding["price_quantum"])
                or self.constraints.qty_step[col] != step
                or self.constraints.min_qty[col] != minimum_qty
                or minimum != float(binding["minimum_notional"])):
            raise ValueError("venue command multiplier, instrument grid or minimum changed")


def snapshot_metadata(command):
    """Detach nested venue records without copying unrelated strategy objects."""
    if command.venue_digest is None:
        return command.metadata
    from copy import deepcopy
    return {**command.metadata, MAPPING: deepcopy(command.metadata[MAPPING]),
            BINDING: deepcopy(command.metadata[BINDING])}
