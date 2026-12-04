"""Source-only FX authority; no valuation, inventory or native execution."""
from decimal import Decimal

from .units import MS


SOURCE_INVALIDATION_V1 = "source_invalidation_v1"
SCHEMA = "quantbt.q121165.source_fx_lowering.v1"
AGE = 250 * MS


def reference(mid):
    return str(Decimal(mid.numerator) / Decimal(mid.denominator))


def reason_code(view, at, reason):
    if reason in {"LABELED_GAP_QUARANTINE", "CURSOR_CLOCK_OR_INTERVAL_GAP",
                  "NATIVE_CURSOR_CLOCK_OR_INTERVAL_GAP"}:
        return 3
    if view.blocked:
        return 4
    if view.last is not None and at - view.last > view.age:
        return 2
    for side in (1, -1):
        prices = view._prices[side]
        if prices:
            price = prices[-1] if side == 1 else prices[0]
            touched = view.levels[side, price][1]
            if touched is not None and at - touched > view.age:
                return 2
    return 1


class SourceFxLowering:
    def __init__(self, events):
        self.events = events
        self.evidence = []
        self.seen = {}
        self.group = None
        self.expiry = None
        self.invalid = None

    def _record(self, at, cause, group, trigger, *, mid=None, oldest=None,
                code=None, reason=None):
        witness = dict(at=at, cause=cause, closed_group=group, trigger=trigger,
                       reference=None if mid is None else reference(mid),
                       oldest_source_at=oldest, reason_code=code, reason=reason)
        key = (at, cause, trigger)
        if key in self.seen:
            if self.seen[key] != witness:
                raise ValueError("CONFLICTING_FX_SOURCE_WITNESS")
            return False
        previous = self.events[-1] if self.events else None
        if previous is not None and at < previous["available_at"]:
            raise ValueError("RETROGRADE_FX_AVAILABLE_CLOCK")
        disposition = "EMITTED"
        if code is None and previous is not None:
            if self.invalid is not None and oldest <= previous["economic_at"]:
                disposition = "WITHHELD_OLD_ECONOMIC_WITNESS"
            elif oldest < previous["economic_at"]:
                code, reason = 4, "RETROGRADE_POSITIVE_ECONOMIC_WITNESS"
        if code is not None and code == self.invalid:
            disposition = "SAME_INVALID_STATE"
        if disposition == "EMITTED":
            sequence = len(self.events)
            if sequence >= 100_000:
                raise ValueError("FX_EVENT_NAMESPACE_CAP")
            causes = (cause,)
            if trigger == "age_expiry":
                causes += (previous["event_id"],)
            self.events.append(dict(
                event_id=100_000 + sequence, source_id=72,
                source_sequence=sequence, revision=sequence, microstep=0,
                kind="fx" if code is None else "fx_invalidate",
                payload=(1, AGE if code is None else code),
                economic_at=oldest if code is None else at,
                available_at=at, received_at=at, causes=causes,
                reference=reference(mid) if code is None else "0",
                rate="0", law="per_period", fees=()))
            self.invalid = code
            self.expiry = oldest + AGE + 1 if code is None else None
        self.seen[key] = witness
        self.evidence.append(dict(witness, disposition=disposition,
                                  event_id=self.events[-1]["event_id"],
                                  emitted_reason=reason))
        return True

    def close_group(self, at, lineage, tail, view, *, mid=None, oldest=None, reason=None):
        group = dict(at=at, rows=tuple(dict(row) for row in lineage),
                     tail_event_id=tail["event_id"], source_id=tail["source_id"],
                     source_sequence=tail["source_sequence"])
        if self._record(at, tail["event_id"], group, "closed_source_group",
                        mid=mid, oldest=oldest,
                        code=None if reason is None else reason_code(view, at, reason),
                        reason=reason):
            self.group = group

    def gap(self, at, tail, reason):
        self._record(at, tail["event_id"], self.group, "labeled_gap",
                     code=3, reason=reason)

    def advance(self, cutoff):
        if self.expiry is not None and self.expiry <= cutoff:
            self._record(self.expiry, self.group["tail_event_id"], self.group,
                         "age_expiry", code=2, reason="SOURCE_FX_AGE_EXPIRED")
