"""Exact input identity joined to actual FillReplay V2 audit decisions."""

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
from typing import Literal

import numpy as np

from ..verification.canonical_trace_v2 import CanonicalEventKindV2


CAPABILITY = "fill_replay_event_receipts_v1"
SCHEMA = "quantbt.fill-replay.event-receipts.v1"
_EVENTS = {
    1: ("fill", CanonicalEventKindV2.FILL_COMMITTED),
    2: ("funding", CanonicalEventKindV2.FUNDING_APPLIED),
}
_REJECT = CanonicalEventKindV2.COMMAND_REJECTED
_INPUT_DECISIONS = {event for _, event in _EVENTS.values()} | {_REJECT}


@dataclass(frozen=True, slots=True)
class FillReplayEventReceiptV1:
    input_kind: Literal["fill", "funding"]
    event_id: int
    source_sequence: int
    trace_sequence: int
    bar_index: int
    symbol: str
    economic_at_ns: int
    accepted: bool
    reason_code: int


@dataclass(frozen=True, slots=True)
class FillReplayEventReceiptsV1:
    """Audit-only lineage. The linked V2 trace remains the economics view."""

    outcome_result_identity: str
    account_fingerprint: str
    rows: tuple[FillReplayEventReceiptV1, ...]

    def to_metadata(self) -> dict:
        rows = []
        for receipt in self.rows:
            row = asdict(receipt)
            # Transport the exact integer values through JSON readers that
            # otherwise use double precision for a number.
            for field in ("event_id", "source_sequence", "economic_at_ns"):
                row[field] = str(row[field])
            rows.append(row)
        body = dict(schema=SCHEMA, outcome_result_identity=self.outcome_result_identity,
                    account_fingerprint=self.account_fingerprint, rows=rows)
        encoded = json.dumps(body, sort_keys=True, separators=(",", ":")).encode()
        return dict(body, identity=sha256(encoded).hexdigest())

    @property
    def identity(self) -> str:
        return self.to_metadata()["identity"]


def bind_event_receipts(payload, *, trace, fills, funding, outcome_source, score):
    if type(payload) is not dict or set(payload) != {
        "schema", "input_kind", "event_id", "source_sequence", "trace_sequence",
    } or payload["schema"] != SCHEMA:
        raise RuntimeError("invalid native FillReplay event-receipt schema")

    kinds, ids, source_ordinals, trace_ordinals = (
        payload[field] for field in ("input_kind", "event_id", "source_sequence", "trace_sequence")
    )
    count = len(fills.event_id) + len(funding.event_id)
    for values, dtype in ((kinds, np.uint8), (ids, np.uint64),
                          (source_ordinals, np.uint64), (trace_ordinals, np.uint64)):
        if type(values) is not np.ndarray or values.dtype != dtype or values.shape != (count,):
            raise RuntimeError("invalid native FillReplay event-receipt arrays")

    source_tapes = {1: fills, 2: funding}
    cursors = {1: 0, 2: 0}
    accepted_counts = {1: 0, 2: 0}
    rows = []
    decisions = (row for row in trace.rows if row.event_kind in _INPUT_DECISIONS)
    for row, kind, event_id, source_ordinal, trace_ordinal in zip(
        decisions, kinds, ids, source_ordinals, trace_ordinals, strict=True,
    ):
        kind = int(kind)
        if kind not in _EVENTS:
            raise RuntimeError("unknown native FillReplay event-receipt input kind")
        name, accepted_event = _EVENTS[kind]
        source = source_tapes[kind]
        index = cursors[kind]
        accepted = row.event_kind == accepted_event
        if (index >= len(source.event_id)
                or row.event_kind not in (accepted_event, _REJECT)
                or accepted != (row.reason_code == 0)
                or row.sequence != int(trace_ordinal)
                or row.bar_index != int(source.bar_index[index])
                or row.symbol_id != int(source.symbol[index])
                or int(source_ordinal) != int(source.sequence[index])
                or int(event_id) != int(source.event_id[index])):
            raise RuntimeError("native FillReplay event receipt differs from its input or decision")
        # Rejected funding has zero quantity. A rejected fill retains the
        # attempted quantity, even when both namespaces use the same ID.
        if not accepted and row.qty != (float(fills.signed_qty[index]) if kind == 1 else 0.0):
            raise RuntimeError("native FillReplay event receipt has the wrong rejected input kind")
        cursors[kind] += 1
        accepted_counts[kind] += accepted
        rows.append(FillReplayEventReceiptV1(
            input_kind=name, event_id=int(event_id), source_sequence=int(source_ordinal),
            trace_sequence=row.sequence, bar_index=row.bar_index, symbol=outcome_source.symbols[row.symbol_id],
            economic_at_ns=row.effective_timestamp_ns, accepted=accepted,
            reason_code=row.reason_code,
        ))
    for kind, (name, _) in _EVENTS.items():
        accepted = accepted_counts[kind]
        if (accepted != score[f"accepted_{name}_count"]
                or cursors[kind] - accepted != score[f"rejected_{name}_count"]):
            raise RuntimeError("native FillReplay event receipts do not match the outcome counts")
    return FillReplayEventReceiptsV1(
        outcome_result_identity=outcome_source.result_identity,
        account_fingerprint=outcome_source.account_fingerprint, rows=tuple(rows),
    )
