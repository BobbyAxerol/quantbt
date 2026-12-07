"""Resolve a funding fixing against the original native dispatch sidecar."""

from dataclasses import dataclass

from .financial_actual_clock import require
from .outcome_source import OutcomeUnavailable


@dataclass(frozen=True, slots=True)
class FixingDispatch:
    economic_at: int
    available_at: int
    ordinal: int
    anchor_ordinal: int | None

    @property
    def includes_economic_tick(self):
        return self.economic_at == self.available_at or self.anchor_ordinal is not None

    def observed(self, available_at, ordinal):
        if ordinal >= self.ordinal:
            return False
        if self.anchor_ordinal is None:
            return True
        return available_at < self.economic_at or (
            available_at == self.economic_at and ordinal <= self.anchor_ordinal
        )


class FundingDispatch:
    def __init__(self, clock):
        self.events = {row['event_id']: row for row in clock.events()}
        self.ordinals = {row['operation_id']: row['dispatch_ordinal'] for row in clock.roots()}
        anchors = getattr(clock, 'funding_anchors', None)
        self.anchors = None if anchors is None else dict(anchors)

    def fixing(self, boundary, *, same_tick):
        event_id = boundary['event_id']
        event = self.events.get(event_id)
        require(event is not None and event['role'] == 'funding_entitlement'
                and event['actor'] == 'Exchange' and event['phase'] == 'FundingBoundary'
                and event['economic_at'] == boundary['economic_at']
                and event['available_at'] == boundary['available_at'],
                'funding boundary lacks its actual native dispatch')
        late = event['economic_at'] < event['available_at']
        if late and same_tick and self.anchors is None:
            raise OutcomeUnavailable('late funding needs its native same-clock fixing proof')
        anchor = self.anchors.get(event_id) if self.anchors is not None else None
        return FixingDispatch(event['economic_at'], event['available_at'], event['dispatch_ordinal'],
                              self.events[anchor]['dispatch_ordinal'] if anchor is not None else None)
