"""Strict detached native matcher provenance; never execution or fill inference."""
from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np

from ..core.order_ambiguity import (
    NATIVE_ORDER_AMBIGUITY_LIMIT_V1, OrderAmbiguityHistoryV1, OrderAmbiguityObservationV1,
)


_HEADER_FIELDS = frozenset(("schema", "version", "population", "identity_kind",
    "source_start_bar", "source_end_bar", "executed_end_bar", "complete",
    "capture_limit", "record_count"))


def _integer(value, name, *, minimum=0, maximum=2**63-1):
    if type(value) is not int or not minimum <= value <= maximum:
        raise ValueError(f"native ambiguity {name} requires an exact bounded integer")
    return value


@dataclass(frozen=True, slots=True)
class NativeOrderAmbiguityV1:
    history: OrderAmbiguityHistoryV1
    command_indices: tuple[int, ...]
    native_order_ids: tuple[int, ...]
    capture_limit: int
    source_end_bar: int
    complete: bool

    def __post_init__(self):
        if (type(self.history) is not OrderAmbiguityHistoryV1
                or self.history.status != "AVAILABLE"
                or self.history.identity_kind != "native_creation_sequence"
                or self.history.source != "native_primary_matcher_archive_v1"):
            raise ValueError("native ambiguity requires typed native creation observations")
        count = len(self.history.records)
        if tuple(r.order_instance for r in self.history.records) != tuple(range(count)):
            raise ValueError("native ambiguity instances require a complete creation sequence")
        if count and self.history.start_bar == self.history.end_bar:
            raise ValueError("native accepted creations require committed execution support")
        for name, values in (("command index", self.command_indices), ("external ID", self.native_order_ids)):
            if type(values) is not tuple or len(values) != count:
                raise ValueError("native ambiguity identity columns must be complete immutable tuples")
            for value in values:
                _integer(value, name, minimum=-(2**63) if name == "external ID" else -1)
        resolved = {}
        for identity, record in zip(self.native_order_ids, self.history.records, strict=True):
            if identity < 0:
                if record.order_id is not None:
                    raise ValueError("negative native external IDs cannot claim a resolved alias")
            elif identity in resolved and resolved[identity] != record.order_id:
                raise ValueError("one native external ID cannot have conflicting source aliases")
            else:
                resolved[identity] = record.order_id
        _integer(self.capture_limit, "capture limit", minimum=1, maximum=NATIVE_ORDER_AMBIGUITY_LIMIT_V1)
        _integer(self.source_end_bar, "source end", minimum=self.history.end_bar)
        if count > self.capture_limit or type(self.complete) is not bool:
            raise ValueError("native ambiguity capture limit or completion flag is invalid")
        if self.complete and self.source_end_bar != self.history.end_bar:
            raise ValueError("native ambiguity complete history does not cover its source window")

    def metadata(self):
        value = self.history.metadata()
        value.update(population="ACCEPTED_NATIVE_ORDER_CREATIONS",
            native_command_indices=self.command_indices, native_order_ids=self.native_order_ids,
            capture_limit=self.capture_limit, source_end_bar=self.source_end_bar, complete=self.complete)
        return value


def native_history_from_snapshot(payload, *, order_ids, capability):
    """Read exact versioned columns and explicit IDs; copy to immutable values."""
    if type(capability) is not bool:
        raise ValueError("exact native ambiguity capability flag required")
    if payload is None:
        return None
    if not capability:
        raise ValueError("native ambiguity payload requires its supported capability")
    if not isinstance(payload, Mapping) or set(payload) != {"header", "integers"}:
        raise ValueError("complete native ambiguity header/integers payload required")
    header = payload["header"]
    if not isinstance(header, Mapping) or set(header) != _HEADER_FIELDS:
        raise ValueError("complete exact native ambiguity header schema required")
    if (type(header["schema"]) is not str or header["schema"] != "quantbt.native_event.order_ambiguity.v1"
            or type(header["version"]) is not int or header["version"] != 1
            or type(header["population"]) is not str or header["population"] != "ACCEPTED_NATIVE_ORDER_CREATIONS"
            or type(header["identity_kind"]) is not str or header["identity_kind"] != "native_creation_sequence"):
        raise ValueError("unsupported native ambiguity schema, version or population")
    start = _integer(header["source_start_bar"], "source start")
    end = _integer(header["source_end_bar"], "source end", minimum=start)
    executed = _integer(header["executed_end_bar"], "executed end", maximum=end-start)
    limit = _integer(header["capture_limit"], "capture limit", minimum=1, maximum=NATIVE_ORDER_AMBIGUITY_LIMIT_V1)
    count = _integer(header["record_count"], "record count", maximum=limit)
    if type(header["complete"]) is not bool or (header["complete"] and executed != end-start):
        raise ValueError("native ambiguity completion exceeds committed window support")
    values = payload["integers"]
    if (type(values) is not np.ndarray or values.dtype != np.dtype("int64")
            or values.ndim != 2 or values.shape != (count, 6) or not values.flags.c_contiguous):
        raise ValueError("exact C-contiguous int64 native ambiguity matrix shape required")
    values = values.copy(order="C")
    if not np.array_equal(values[:, 0], np.arange(count, dtype=np.int64)):
        raise ValueError("native creation sequences must cover the accepted instance population")
    if count and executed == 0:
        raise ValueError("native accepted creations cannot precede any committed execution")
    if not isinstance(order_ids, Mapping):
        raise ValueError("explicit native external-ID mapping required")
    identities = dict(order_ids)
    for key, value in identities.items():
        _integer(key, "external-ID mapping key")
        if value is not None and (type(value) is not str or not value):
            raise ValueError("native external-ID mapping requires optional nonempty strings")
    records, commands, native_ids = [], [], []
    for sequence, command, external, observed, bar, code in values:
        sequence, command, external, observed, bar, code = map(int, (sequence, command, external, observed, bar, code))
        _integer(command, "command index", minimum=-1)
        _integer(external, "external ID", minimum=-(2**63))
        if external >= 0 and external not in identities:
            raise ValueError("native ambiguity external ID is missing from the explicit source mapping")
        if observed not in (0, 1) or code not in (0, 1, 2):
            raise ValueError("native ambiguity observed flag or code is invalid")
        if (not observed and (bar != -1 or code != 0)) or (code == 0 and bar != -1):
            raise ValueError("native ambiguity unknown/zero sentinels are invalid")
        if code != 0 and not 0 <= bar < executed:
            raise ValueError("native ambiguity first observation exceeds committed support")
        records.append(OrderAmbiguityObservationV1(sequence, None if external < 0 else identities[external],
            bool(observed), None if bar == -1 else start+bar, code if observed else None))
        commands.append(command)
        native_ids.append(external)
    history = OrderAmbiguityHistoryV1("AVAILABLE", "native_primary_matcher_archive_v1",
        "native_creation_sequence", start, start+executed, tuple(records))
    return NativeOrderAmbiguityV1(history, tuple(commands), tuple(native_ids), limit, end, header["complete"])
