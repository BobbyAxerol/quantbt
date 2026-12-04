"""Gate an existing Mode 4 proposal on a completed daily market prefix."""

from dataclasses import dataclass, replace
from math import isfinite
import re
from types import MappingProxyType

import pandas as pd

from ...core.trend_efficiency import classify_efficiency
from .common import MetaRecordError, digest, utc, wire


_DAY_NS = 86_400_000_000_000
_LOOKBACK = 20
_SCHEMA = "quantbt.ri.mode4_calendar_efficiency_gate.v1"
RULE = MappingProxyType(dict(lookback=_LOOKBACK, chop_at_or_below=.2, efficient_at_or_above=.8,
            frequency_ns=_DAY_NS, exclude_cutoff_bar=True))


@dataclass(frozen=True, slots=True)
class Mode4EfficiencyGateV1:
    """Apply the QMS proposal in EFFICIENT state, and otherwise use the IS anchor."""

    registration_sha256: str

    def __post_init__(self):
        if type(self.registration_sha256) is not str or not re.fullmatch(r"[0-9a-f]{64}", self.registration_sha256):
            raise MetaRecordError("RI_REGISTRATION_REQUIRED: exact preregistration SHA-256")

    def metadata(self):
        return dict(schema=_SCHEMA, registration_sha256=self.registration_sha256, rule=dict(RULE),
                    inactive_states_use="CURRENT_IS_NATIVE_ANCHOR", regime_aware_states=["EFFICIENT"])

    def validate_route(self, config, *, timeframe):
        if (timeframe != "1D" or config.optimization_mode != "mode_4_is_only_robust" or config.target_mode != "order_commands"
                or config.optimization_schedule != "per_fold_causal" or config.fold_account_policy != "carry_position"
                or config.meta_selection.mode != "active" or not config.meta_selection.label_observer):
            raise MetaRecordError("RI_REGIME_POLICY_UNSUPPORTED: requires active Mode 4 carried order commands with observer")

    def state_at(self, data, cutoff):
        cutoff = utc(cutoff)
        if (not isinstance(data, pd.DataFrame) or not isinstance(data.index, pd.DatetimeIndex)
                or data.index.tz is None or not data.index.is_monotonic_increasing or not data.index.is_unique):
            raise MetaRecordError("RI_REGIME_MARKET_UNSUPPORTED: one exact OHLC frame required")
        # The timestamp labels the bar. Its close arrives by the next daily
        # boundary, so the row stamped at cutoff is excluded.
        start = cutoff - pd.Timedelta(days=_LOOKBACK + 1)
        begin, end = data.index.searchsorted([start, cutoff])
        prefix = data["close"].iloc[begin:end]
        clock = prefix.index.as_unit("ns").asi8.tolist()
        values = [float(value) for value in prefix]
        expected = [(start.value + step * _DAY_NS) for step in range(_LOOKBACK + 1)]
        valid = all(isfinite(value) and value > 0 for value in values)
        if clock != expected or not valid:
            label, reason, score = "UNKNOWN", "INCOMPLETE_COMPLETED_CLOSE_PREFIX", None
        else:
            label, reason, score = classify_efficiency(values, chop_at_or_below=RULE["chop_at_or_below"],
                                                       efficient_at_or_above=RULE["efficient_at_or_above"])
        return dict(schema=_SCHEMA, label=label, reason=reason, efficiency=score,
                    cutoff_ns=cutoff.value, last_close_bar_ns=clock[-1] if clock else None,
                    sample_count=len(clock), prefix_id=digest(list(zip(clock, values))) if valid else None)

    def apply(self, task, proposal, state):
        allowed = state["label"] == "EFFICIENT"
        selected = proposal if allowed else replace(
            proposal, proposed_evaluation_id=task.anchor.evaluation_id,
            proposed_params=dict(task.anchor.effective_params), status="RI_REGIME_ANCHOR_FALLBACK",
            predictions=(), tie_set=(), ranked_ids=(), guard={"unfiltered_proposal_id": proposal.decision_id},
        )
        witness = dict(state, registration_sha256=self.registration_sha256,
                       unfiltered_proposal=wire(proposal), unfiltered_proposal_id=proposal.decision_id,
                       disposition="PROPOSAL_ALLOWED" if allowed else "NATIVE_ANCHOR_FALLBACK")
        return selected, witness
