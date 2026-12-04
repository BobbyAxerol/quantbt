"""Source inventory only; reuse lowering/oracle, never match or certify output."""
from collections import Counter

from ..campaign164_store import json_bytes, require
from .adapter import lower
from .checkpoint_inventory import digest
from .checkpoint_reader import CheckpointBootstrap, CheckpointRows, decimal_text
from .fx_lowering import SOURCE_INVALIDATION_V1
from .progress import _validate_rows
from .source_audit import SourceEvent, SourcePolicy, _Prefix
from .units import I64, MS

KEY_CAP = 65_536
OUTPUT_CAP = 2 * 1024**2


def _case(window, case):
    require(type(case) is dict and len(json_bytes(case)) <= 64 * 1024
            and case.get("window_id") == window["window_id"]
            and type(case.get("case_id")) is str and 0 < len(case["case_id"]) <= 100
            and case.get("scenario") in {"BASE", "COMPETE", "GAP"}
            and type(case.get("probe_slots")) is list and len(case["probe_slots"]) <= 4,
            "CHECKPOINT_SCAN_CASE")
    slots, ids = case["probe_slots"], {k: set() for k in ("slot", "probe_id", "order_id", "command_id")}
    last = -1
    for slot in slots:
        require(type(slot) is dict and all(type(slot.get(k)) is int and 0 < slot[k] <= I64
                for k in ("slot", "probe_id", "order_id", "command_id", "reference_level"))
                and slot["reference_level"] <= 400 and type(slot.get("decision_offset_ms")) is int
                and last <= slot["decision_offset_ms"] < window["end_exclusive_ms"] - window["start_ms"]
                and slot["decision_offset_ms"] >= 0 and type(slot.get("quote_fee_inclusive_cap_usdt")) is str,
                "CHECKPOINT_SCAN_SLOT")
        last = slot["decision_offset_ms"]
        decimal_text(slot["quote_fee_inclusive_cap_usdt"])
        require(last + 2 < window["end_exclusive_ms"] - window["start_ms"], "CHECKPOINT_SCAN_SLOT_HORIZON")
        for key, seen in ids.items():
            require(slot[key] not in seen, "CHECKPOINT_SCAN_DUPLICATE_SLOT")
            seen.add(slot[key])


def _arrival(prefix, slot, count):
    at = slot["arrival_at"]
    reason, eligible = None, []
    if not prefix.valid:
        reason = "GAP_OR_UNCONFIRMED"
    elif not 0 <= at - prefix.at <= prefix.policy.global_age_ns:
        reason = "GLOBAL_BOOK_STALE"
    else:
        for price in prefix.ranked(-1)[:prefix.policy.maximum_levels]:
            shown, consumed, touched = prefix.levels[-1, price]
            if price <= slot["price_ticks"] and touched is not None and 0 <= at - touched <= prefix.policy.maximum_age_ns:
                eligible.append([price, shown - consumed, touched, prefix.origins[-1, price]])
    return dict(probe_id=slot["probe_id"], at=at, closed_source_prefix=count,
                source_row=None if prefix.last is None else prefix.last.source_row,
                unavailable_reason=reason, eligible_displayed_levels=eligible,
                displayed_lots_upper=sum(v[1] for v in eligible),
                fill_depth_upper=len(eligible), shared_consumption="NOT_SIMULATED_NOT_ADDITIVE")


def scan_checkpoint(decoded, bootstrap, case):
    require(type(decoded) is CheckpointRows and type(bootstrap) is CheckpointBootstrap,
            "CHECKPOINT_SCAN_DECODED_REQUIRED")
    record = decoded.plan.record()
    require(bootstrap.plan_sha256 == digest(record), "CHECKPOINT_SCAN_BOOTSTRAP_IDENTITY")
    window, rows = record["identity"]["window"], decoded.rows
    _validate_rows(rows, window)
    _case(window, case)
    # A union including zero updates bounds retained rows, not just executable depth.
    keys = {(side, price) for side, price, _ in bootstrap.levels}
    require(len(keys) <= KEY_CAP, "CHECKPOINT_SCAN_KEY_BOUND")
    zeros = 0
    for row in rows:
        for side, price, lots in row.levels:
            keys.add((side, price)); zeros += int(lots == 0)
            require(len(keys) <= KEY_CAP, "CHECKPOINT_SCAN_KEY_BOUND")
    descriptor = lower(window, rows, case, bootstrap=bootstrap.levels, fx_lowering=SOURCE_INVALIDATION_V1)
    book, fx = descriptor["liquidity"], descriptor["fx"]
    origins = {r["native_event_id"]: r["source_row"] for r in descriptor["lineage"] if r["native_event_id"] is not None}
    prefix = _Prefix(SourcePolicy(0, 0, descriptor["end"]))
    events = tuple(SourceEvent(i, e["available_at"], e["epoch"], e["sequence"], e["kind"], tuple(e["levels"]),
                              e["previous_sequence"], e["reset"], True, origins.get(e["event_id"]))
                   for i, e in enumerate(book))
    cursor, max_retained, arrivals = 0, 0, []
    for slot in sorted((s for s in descriptor["slots"] if s["disposition"] == "COMMAND_PREPARED_NOT_RUN"),
                       key=lambda s: (s["arrival_at"], s["probe_id"])):
        while cursor < len(events) and events[cursor].at <= slot["arrival_at"]:
            prefix.apply(events[cursor]); cursor += 1
            max_retained = max(max_retained, len(prefix.levels))
            require(max_retained <= KEY_CAP, "CHECKPOINT_SCAN_KEY_BOUND")
        arrivals.append(_arrival(prefix, slot, cursor))
    while cursor < len(events):
        prefix.apply(events[cursor]); cursor += 1
        max_retained = max(max_retained, len(prefix.levels))
        require(max_retained <= KEY_CAP, "CHECKPOINT_SCAN_KEY_BOUND")
    groups = Counter(row.at for row in rows)
    density = Counter(e["available_at"] for e in book + fx)
    for slot in descriptor["slots"]:
        if slot["disposition"] == "COMMAND_PREPARED_NOT_RUN":
            for at in (slot["decision_at"], slot["arrival_at"], slot["arrival_at"] + MS):
                density[at] += 1
    invalid = [dict(event_id=e["event_id"], at=e["available_at"], reason_code=e["payload"][1], causes=e["causes"])
               for e in fx if e["kind"] == "fx_invalidate"]
    result = dict(schema="quantbt.q121165.checkpoint_scan.v1", status="SOURCE_INVENTORY_ONLY_NOT_EXECUTION",
        window_id=window["window_id"], case_id=case["case_id"], plan_sha256=digest(record),
        lowered_descriptor_sha256=digest(descriptor), rows=len(rows), timestamp_groups=len(groups),
        maximum_source_rows_per_timestamp=max(groups.values()),
        source_retained_key_union_upper=len(keys), source_key_sha256=digest(sorted(keys)), zero_updates=zeros,
        maximum_lowered_retained_keys_including_tombstones=max_retained,
        terminal_lowered_retained_keys=len(prefix.levels),
        terminal_zero_or_tombstone_keys=sum(q == 0 for q, _, _ in prefix.levels.values()),
        bootstrap_individual_ages="UNKNOWN_NOT_REFRESHED", bootstrap_missing=bootstrap.missing,
        source_events=len(book), fx_events=len(fx), invalidation_dependencies=invalid,
        emitted_fx_dependency_columns=("event_id", "available_at", "kind", "causes"),
        emitted_fx_dependencies=[(e["event_id"], e["available_at"], e["kind"], e["causes"]) for e in fx],
        fx_evidence_dispositions=dict(Counter(e["disposition"] for e in descriptor["fx_invalidation_evidence"])),
        slots=descriptor["slots"], arrivals=arrivals,
        projected_input_and_command_clock_density_max=max(density.values(), default=0),
        shifted_internal_scheduler_fanout=None, actual_getter_counts_and_encoded_bytes=None,
        full_output_bound="UNKNOWN_HOLD", financial_execution="NOT_RUN", actual_source_certified=False)
    require(len(json_bytes(result)) <= OUTPUT_CAP, "CHECKPOINT_SCAN_OUTPUT_BOUND")
    return result
