"""Cold public scalar adaptation of validated facts; no metric/account replay."""
from collections.abc import Mapping

from .native_chronology_prepared_columns import (
    COUNTS, PUBLIC_SCORE_FIELD, PUBLIC_SCORE_FLOATS, PUBLIC_SCORE_INTS, PUBLIC_SCORE_WORK_FIELDS,
)
from .native_chronology_prepared_output import ChronologicalPreparedSnapshotV2


def consume_chronological_public_score(snapshot, *, metadata=None):
    """Project the shared public metrics and actual accounting into a scalar result."""
    if not isinstance(snapshot, ChronologicalPreparedSnapshotV2):
        raise TypeError("public scalar consumer requires an immutable chronological snapshot")
    if metadata is not None and (not isinstance(metadata, Mapping)
                                or any(type(name) is not str for name in metadata)):
        raise ValueError("public scalar metadata requires named fields")
    packet = snapshot.as_dict()
    if snapshot.public_event_score_v1 is None:
        raise ValueError("chronological snapshot has no admitted public scalar score")
    score = packet[PUBLIC_SCORE_FIELD]
    metrics = {name: score["score_" + name] for name in (*PUBLIC_SCORE_FLOATS, *PUBLIC_SCORE_INTS)}
    metrics.update({name: packet[name] for name in ("total_fee", "total_funding", "total_turnover", "liquidated")})
    # Caller annotations cannot replace the identities or facts of this snapshot.
    result_metadata = {
        **({} if metadata is None else metadata),
        "backend": "native_event",
        "score_scalar": True,
        "schema": snapshot.schema,
        "request_schema": packet["request_schema"],
        "request_fingerprint": snapshot.request_fingerprint,
        "template_fingerprint": snapshot.template_fingerprint,
        "policy_fingerprint": snapshot.policy_fingerprint,
        "execution_policy_fingerprint": snapshot.policy_fingerprint,
        "public_score_fingerprint": snapshot.public_score_fingerprint,
        "public_score_policy": dict(snapshot.public_score_policy),
        "output_profile": packet["output_profile"],
        "trading_days": score["trading_days"],
        "lifecycle_counters": {name: packet[name] for name in COUNTS},
        "reducer_work": {name: score["reducer_" + name] for name in PUBLIC_SCORE_WORK_FIELDS},
        "trade_count_definition": "legacy_position_activity_including_initial_symbol_states",
        "hitrate_definition": "legacy_per_symbol_bar_activity_not_closed_trade_win_rate",
        **{name: packet[name] for name in ("total_fee", "total_funding", "total_turnover", "liquidation_reason")},
    }
    from ..core.results import NativeEventScalarScoreResult

    return NativeEventScalarScoreResult(
        final_equity=packet["final_equity"], final_positions=packet["final_positions"],
        fill_count=packet["fill_count"], rejection_count=packet["rejected_count"],
        cancellation_count=packet["canceled_count"], liquidated=packet["liquidated"],
        liquidation_bar=packet["liquidation_bar"], metrics=metrics, metadata=result_metadata)


__all__ = ["consume_chronological_public_score"]
