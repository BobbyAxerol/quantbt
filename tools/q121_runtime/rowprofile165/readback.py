"""Read existing source metadata only, without replaying or decoding archives."""
from __future__ import annotations

import json


def reconcile(root):
    lane = root / ".maturin/q121-16-5/attempt-001/one-day-source-01"
    facts = json.loads((root / "docs/upgrades/q121-16-5/one_day_source_result.json").read_bytes())
    result = []
    for i, cell in enumerate(facts["windows"]):
        path = lane / "normalized" / f"bootstrap-{i}.json"
        if path.stat().st_size > 1024 * 1024:
            raise ValueError("BOUNDED_METADATA_REQUIRED")
        opening = json.loads(path.read_bytes())
        if (opening["cutoff_ms"] != cell["start_ms"] or opening["source_sequence_certified"]
                or cell["status"] != "PARSED_CONDITIONAL_NOT_REPLAY_ADMITTED"):
            raise ValueError("EXISTING_SOURCE_DISPOSITION_MISMATCH")
        if i == 0:
            if opening["source_snapshot"] is not None or opening["last_source_ms"] is not None:
                raise ValueError("MIDNIGHT_BOOTSTRAP_MUST_REMAIN_MISSING")
            wait = facts["book"]["first_ts_ms"] - cell["start_ms"]
            if wait != 3:
                raise ValueError("ORIGINAL_MIDNIGHT_CLOCK_MISMATCH")
        else:
            if (opening["missing_bootstrap"] or opening["source_snapshot"]["ts_ms"] > opening["last_source_ms"]
                    or opening["last_source_ms"] > cell["start_ms"]
                    or opening["source_snapshot"]["row"] > opening["rows_processed"]):
                raise ValueError("NOON_PREFIX_OR_FUTURE_STATE_MISMATCH")
            wait = None
        result.append({"start_ms": cell["start_ms"], "end_ms_exclusive": cell["end_exclusive_ms"],
                       "source_status_unchanged": cell["status"], "bootstrap_kind": opening["kind"],
                       "source_snapshot": opening["source_snapshot"], "prefix_tail_ms": opening["last_source_ms"],
                       "prefix_rows": opening["rows_processed"], "missing_opening_ms": wait,
                       "closing_witness_excluded": cell["closing_witness"]["ts_ms"] >= cell["end_exclusive_ms"],
                       "actual_freshness_thresholds": "NOT_SELECTED_FOR_PILOT",
                       "new_prefix_digest_or_book_reconstruction": "NOT_COMPUTED"})
        if not result[-1]["closing_witness_excluded"]:
            raise ValueError("ORIGINAL_CLOSING_WITNESS_MISMATCH")
    return {"status": "EXISTING_METADATA_RECONCILED_NOT_REPLAYED", "cells": result,
            "strict_replay_admissions": 0, "additional_http": 0, "new_archive_decompression": 0,
            "financial_native_calls": 0, "empirical_calibration": "NOT_IDENTIFIABLE_WITHOUT_OWN_ORDER_TARGET"}
