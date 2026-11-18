"""Versioned, immutable modeled-path request for corrected event chronology."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from numbers import Integral

import numpy as np
import pandas as pd


EVENT_LIFECYCLE_V4_CHRONOLOGICAL = "event_lifecycle_v4_chronological"


def chronology_clock_spec():
    """An additive bundle; never rewrite the frozen native V2/V3 registry."""
    return dict(contract_id=EVENT_LIFECYCLE_V4_CHRONOLOGICAL, contract_code=4,
        contract_version=4, classification="OPT_IN_MODELED_PYTHON",
        bar_timestamp_semantics="close_label_with_explicit_opening_clock",
        observation_phase="post_execution_bar_close", command_activation_phase="next_bar_open",
        phase_sequence=("MARK_TO_OPEN", "OPEN_EXPIRY", "OPEN_MAINTENANCE", "COMMANDS",
            "MATCH_OPEN", "ORDERED_PATH_FIRST_CROSSINGS", "CLOSE_PRICE_MAINTENANCE",
            "CLOSE_EXPIRY", "FUNDING_AT_CLOSE", "FUNDING_MAINTENANCE", "MATCH_CLOSE", "SNAPSHOT"),
        last_bar_policy="commands_outside_tape",
        fill_policy=dict(market="current_point_slippage_v1", limit="current_point_limit_capped_v1",
            stop_market="trigger_then_current_point_market_v1", stop_limit="trigger_then_working_limit_v1",
            ambiguity="explicit_joint_ohlc_or_olhc_v1", contingent_priority="remaining_suffix_append_v1",
            minimum_notional="resolved_fill_price_v1", margin_admission="post_fill_equity_current_point_im_v1"))


CHRONOLOGY_BUNDLE_FINGERPRINT = hashlib.sha256(
    json.dumps(chronology_clock_spec(), sort_keys=True, separators=(",", ":")).encode("ascii")
).hexdigest()


@dataclass(frozen=True, slots=True)
class ChronologicalOHLCV1:
    opening_ns: tuple[int, ...]
    path: str
    risk_source: str = "last"
    funding_settlement: str = "close"

    def __post_init__(self):
        if self.path not in {"OHLC", "OLHC"}:
            raise ValueError("chronology requires an explicit joint OHLC or OLHC path")
        if self.risk_source != "last" or self.funding_settlement != "close":
            raise ValueError("chronology supports last risk and modeled close settlement only")
        if not isinstance(self.opening_ns, tuple) or not self.opening_ns:
            raise ValueError("opening_ns requires a nonempty immutable tuple")
        if any(isinstance(value, bool) or not isinstance(value, Integral) for value in self.opening_ns):
            raise TypeError("opening_ns requires integer UTC nanoseconds")

    @property
    def fingerprint(self):
        body = dict(contract_id=EVENT_LIFECYCLE_V4_CHRONOLOGICAL,
            bundle=CHRONOLOGY_BUNDLE_FINGERPRINT, path=self.path,
            opening_ns=[int(value) for value in self.opening_ns],
            risk_source=self.risk_source, funding_settlement=self.funding_settlement)
        return hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()

    def to_metadata(self):
        return dict(schema_version="chronological-ohlc-profile-v1",
            contract_id=EVENT_LIFECYCLE_V4_CHRONOLOGICAL, fingerprint=self.fingerprint,
            bundle_fingerprint=CHRONOLOGY_BUNDLE_FINGERPRINT, path=self.path,
            opening_ns=[int(value) for value in self.opening_ns], risk_source=self.risk_source,
            funding_settlement=self.funding_settlement, observed_path=False,
            command_timestamp_semantics="effective_bar_close_label",
            capacity_model="full_eligible_quantity_no_book", account_model="gross_cross_netting",
            liquidation_model="zero_equity_terminal_allocation", trigger_source="last")

    def validate_source(self, idx, symbols, closes, highs, lows, opens):
        for name, mapping in (("closes", closes), ("highs", highs), ("lows", lows), ("opens", opens)):
            _validate_observations(idx, symbols, mapping, name)

    def validate_open_source(self, idx, symbols, opens):
        _validate_observations(idx, symbols, opens, "opens")

    def validate_market(self, idx, market, opens):
        if not market.idx.equals(idx):
            raise ValueError("chronology prepared market must use the full exact reporting calendar")
        closes = idx.as_unit("ns").asi8
        if idx.tz is None or len(closes) != len(self.opening_ns):
            raise ValueError("chronology requires aligned explicit UTC opening/closing clocks")
        previous = None
        for opening, closing in zip(self.opening_ns, closes):
            if opening <= np.iinfo(np.int64).min or opening >= closing or (previous is not None and opening < previous):
                raise ValueError("chronology opening/closing intervals overlap or are invalid")
            previous = closing
        arrays = [np.asarray(value) for value in (opens, market.highs, market.lows, market.closes)]
        shape = (len(idx), len(market.symbols))
        if any(value.shape != shape or not np.isfinite(value).all() or np.any(value <= 0) for value in arrays):
            raise ValueError("chronology requires aligned finite positive OHLC arrays")
        if (np.shape(market.funding) != shape or not np.isfinite(market.funding).all()
            or np.shape(market.is_funding_bar) != (len(idx),)):
            raise ValueError("chronology requires aligned finite close-settlement rates")
        opening, high, low, close = arrays
        if np.any(high < np.maximum(opening, close)) or np.any(low > np.minimum(opening, close)) or np.any(low > high):
            raise ValueError("chronology requires a valid OHLC envelope")

    def validate_expiry(self, idx, command):
        if command.expires_at is None:
            return
        expiry = expiry_ns(command.expires_at)
        boundaries = {*self.opening_ns, *idx.as_unit("ns").asi8}
        if expiry not in boundaries:
            raise ValueError("chronology expiry must name an explicit opening or closing boundary")


def expiry_ns(value):
    timestamp = pd.Timestamp(value)
    if timestamp.tz is None:
        raise ValueError("chronology expiry requires an explicit timezone")
    return timestamp.as_unit("ns").value


def _validate_observations(idx, symbols, mapping, name):
    if not isinstance(mapping, dict) or any(symbol not in mapping for symbol in symbols):
        raise ValueError(f"chronology requires explicit exact {name} for every symbol")
    for symbol in symbols:
        series = mapping[symbol]
        if not isinstance(series, pd.Series) or not series.index.equals(idx):
            raise ValueError(f"chronology {name} must use the exact reporting calendar")
        values = series.to_numpy()
        if (not np.issubdtype(values.dtype, np.number) or np.issubdtype(values.dtype, np.bool_)
            or not np.isfinite(values).all() or np.any(values <= 0)):
            raise ValueError(f"chronology {name} requires finite positive numeric observations")
