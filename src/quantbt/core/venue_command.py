"""Keep a modeled venue decision tied to the command and execution inputs."""

from __future__ import annotations

from dataclasses import dataclass, fields
from decimal import Decimal
from functools import cached_property

import pandas as pd

from ..contracts._shared import ContractError, content_digest
from ..contracts.numeric import DecimalQuantumV1
from .constraints import _instrument_map
from .orders import OrderAction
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


@dataclass(frozen=True, slots=True)
class _RevisionGrid:
    symbol: str
    price: DecimalQuantumV1
    quantity: DecimalQuantumV1
    minimum_lots: int
    valid_until_ns: int | None

    @classmethod
    def from_placement(cls, cmd):
        binding = cmd.metadata[BINDING]
        return cls(cmd.symbol, DecimalQuantumV1(binding["price_quantum"]),
                   DecimalQuantumV1(binding["quantity_quantum"]), binding["minimum_lots"],
                   binding.get("valid_until_ns"))

    def validate(self, cmd):
        from ..contracts.legacy_validation import _grid_value

        if cmd.symbol is not None and cmd.symbol != self.symbol:
            raise ValueError("venue revision cannot change the target instrument")
        for field in ("price", "trigger_price"):
            value = getattr(cmd, field)
            if value is not None:
                _grid_value(self.price, value, "venue revision " + field)
        if cmd.qty is not None:
            quantity = _grid_value(self.quantity, cmd.qty, "venue revision qty")
            if quantity < self.quantity.amount(self.minimum_lots):
                raise ContractError("MIN_QTY", "venue revision qty", "below the instrument minimum")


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
        self._grids: dict[str, _RevisionGrid] = {}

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
        revisions = []
        for cmd in commands:
            if bound(cmd):
                self._validate(cmd, effective_bar)
                revisions.append(cmd)
            elif cmd.action in (OrderAction.AMEND, OrderAction.REPLACE):
                revisions.append(cmd)
        if effective_bar is None and any(cmd.venue_digest is not None for cmd in revisions):
            # Static input may arrive out of order. Keep equal-time source order.
            self.validate_revisions(sorted(revisions, key=lambda cmd: pd.Timestamp(cmd.timestamp).value))

    def validate_revisions(self, commands):
        """Retain only the immutable grid, never working lots or fill state."""
        for cmd in commands:
            if cmd.venue_digest is not None and cmd.order_id:
                self._grids[cmd.order_id] = _RevisionGrid.from_placement(cmd)
            elif cmd.action in (OrderAction.AMEND, OrderAction.REPLACE):
                grid = self._grids.get(cmd.target_order_id)
                if grid is not None:
                    if grid.valid_until_ns is not None:
                        bar = self.index.get_indexer([pd.Timestamp(cmd.timestamp)])[0]
                        if bar < 0 or self.chronology.opening_ns[bar] >= grid.valid_until_ns:
                            raise ValueError("venue revision requires a current instrument and profile")
                    grid.validate(cmd)
                    if cmd.action is OrderAction.REPLACE and cmd.order_id:
                        self._grids[cmd.order_id] = grid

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
