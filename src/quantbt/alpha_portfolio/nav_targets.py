"""Signed notional targets, resolved only at a delivered decision frontier."""
from dataclasses import dataclass
from fractions import Fraction
from math import isfinite

from ..contracts._shared import ContractError, require_identifier, timestamp_ns
from ..contracts.numeric import checked_count


@dataclass(frozen=True, slots=True, kw_only=True)
class NettedNavBatchV1:
    """Signed basis points of one received NAV, rounded toward zero in lots."""

    decision_at: int
    expires_at: int
    reference_ticks: int
    reference_received_at: int
    maximum_age_ns: int
    limit_ticks: int
    weights_bps: tuple[tuple[str, int], ...]

    def __post_init__(self):
        for name in ("decision_at", "expires_at", "reference_received_at"):
            timestamp_ns(getattr(self, name), name)
        if not self.reference_received_at < self.decision_at < self.expires_at:
            raise ValueError("reference must precede netting decision and expiry")
        if self.decision_at - self.reference_received_at > checked_count(self.maximum_age_ns):
            raise ValueError("stale sizing reference at the netting decision")
        if min(checked_count(self.reference_ticks), checked_count(self.limit_ticks)) <= 0:
            raise ValueError("netting prices must use positive instrument ticks")
        if type(self.weights_bps) is not tuple or not self.weights_bps:
            raise TypeError("declare immutable owner weights")
        rows = []
        for pair in self.weights_bps:
            if type(pair) is not tuple or len(pair) != 2:
                raise TypeError("each weight requires an immutable owner and signed basis points")
            rows.append((require_identifier(pair[0], "owner"), checked_count(pair[1])))
        if len(dict(rows)) != len(rows):
            raise ValueError("duplicate owner weight")
        object.__setattr__(self, "weights_bps", tuple(sorted(rows)))

    def resolve(self, received_nav, quote_per_tick_lot):
        if (received_nav is None or not isfinite(received_nav) or received_nav <= 0):
            raise ContractError("NETTING_NAV_UNAVAILABLE", "received_nav",
                                "positive received NAV required for a weighted decision")
        unit = Fraction(str(received_nav)) / (10_000 * self.reference_ticks * quote_per_tick_lot)
        return tuple((owner, checked_count(int(unit * bps))) for owner, bps in self.weights_bps)
