"""Clock contracts for legacy bar funding, not a financial event runtime."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


LEGACY_FUNDING_STEP_NS = 8 * 3_600_000_000_000
LEGACY_PORTFOLIO_FUNDING_RATE = 0.0001


@dataclass(frozen=True)
class FundingEventRates:
    """Explicit settled decimal rates on the legacy UTC 00/08/16 schedule.

    Pass through ``funding_rate`` directly or as a per-symbol dictionary value.
    Unlike a bare Series of observations, each row is applied once, without
    forward filling. Version 1 requires a reporting timestamp for every event
    and uses the caller's existing entitlement phase and reference-price law.
    Coarse event projection, other schedules, event-specific marks and rounding
    require an event-capable caller, not this compatibility API. Bare Series
    retain the separate legacy observation/close-proxy aggregation contract.
    """

    rates: pd.Series
    contract_version: str = "settled_events_exact_v1"
    rate_unit: str = "decimal_per_event"
    data_role: str = "settled"


def funding_index(value, *, name: str) -> pd.DatetimeIndex:
    """Normalize physical instants without dropping or reordering input rows."""
    index = pd.DatetimeIndex(value)
    index = index.tz_localize("UTC") if index.tz is None else index.tz_convert("UTC")
    index = index.as_unit("ns")
    if index.hasnans:
        raise ValueError(f"{name} must not contain NaT")
    ns = index.asi8
    if len(ns) > 1 and np.any(ns[1:] <= ns[:-1]):
        raise ValueError(f"{name} must be unique and increasing")
    return index


def funding_mask(index: pd.DatetimeIndex) -> np.ndarray:
    index = funding_index(index, name="funding calendar")
    windows = index.asi8 // LEGACY_FUNDING_STEP_NS
    mask = np.zeros(len(index), dtype=np.bool_)
    mask[1:] = windows[1:] != windows[:-1]
    return mask


def default_funding_events(index: pd.DatetimeIndex) -> tuple[pd.DatetimeIndex, np.ndarray]:
    """Map every legacy settlement in (first, last] to its carried interval."""
    index = funding_index(index, name="funding calendar")
    ns = index.asi8
    if len(ns) < 2:
        events = np.empty(0, dtype=np.int64)
    else:
        # Work in eight-hour windows, avoiding subtraction overflow on long spans.
        windows = np.arange(
            int(ns[0]) // LEGACY_FUNDING_STEP_NS + 1,
            int(ns[-1]) // LEGACY_FUNDING_STEP_NS + 1,
            dtype=np.int64,
        )
        events = windows * LEGACY_FUNDING_STEP_NS
    return pd.to_datetime(events, utc=True), np.searchsorted(ns, events, side="left")
