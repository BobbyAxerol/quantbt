"""Immutable economic-event inputs for the shared native financial authority.

No provider I/O, strategy execution or financial calculation occurs here.
Payload units/kinds are versioned in docs/upgrades/q121-05/carry_contracts.md.
"""
from dataclasses import dataclass, field


BAR1M_INTRAMINUTE_FUNDING_CAPABILITY = "bar1m_intraminute_funding_v1"
BAR1M_MULTI_MINUTE_FUNDING_CAPABILITY = "bar1m_multi_minute_funding_v1"
BAR1M_FUNDING_EPISODE_CUSTODY_CAPABILITY = "bar1m_funding_episode_custody_v1"
BAR1M_FUNDING_FIXING_RECEIPT_CAPABILITY = "bar1m_funding_fixing_receipt_v1"
FUNDING_PAIR_KINDS = frozenset(("funding_entitlement", "funding_payment"))


@dataclass(frozen=True, slots=True)
class CarryEvent:
    event_id: int
    kind: str
    payload: tuple[int, ...]
    economic_at: int
    available_at: int
    source_id: int
    source_sequence: int
    rate: str = "0"
    reference: str = "0"
    law: str = "per_period"
    received_at: int | None = None
    microstep: int = 0
    revision: int = 0
    causes: tuple[int, ...] = ()
    fees: tuple[tuple[int, int, int], ...] = ()


@dataclass(frozen=True, slots=True)
class CarryBundle:
    events: tuple[CarryEvent, ...]
    maximum_events: int = 100_000
    max_events_per_timestamp: int = 1024
    max_microstep: int = 64
    correction_policy: str = "retain_observed_entitlement_v1"
    schema_version: int = field(default=1, init=False)


def requires_historical_funding(carry_bundle):
    """Cold capability requirement for exogenous entitlement input events."""
    events = () if carry_bundle is None else carry_bundle.events
    return any(event.kind == "funding_entitlement" and event.available_at > event.economic_at for event in events)


ORDER_QUOTA_LAW_PREFIX = "order_quota_per_period:"
ORDER_QUOTA_CAPABILITY = "financial_order_quota_borrow_v1"


def order_quota_capabilities(carry_bundle):
    events = () if carry_bundle is None else carry_bundle.events
    if any(event.kind == "borrow_terms" and event.law.startswith(ORDER_QUOTA_LAW_PREFIX) for event in events):
        return (ORDER_QUOTA_CAPABILITY,)
    return ()
