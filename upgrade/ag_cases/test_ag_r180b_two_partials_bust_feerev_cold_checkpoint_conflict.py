"""AG180 amendment (attempt-002): Closes Codex REVIEW AG180 (2026-12-19T17:14:06Z).
Preserves sealed r180/attempt-001 untouched!
Tests GENUINE 2-partial fills (+4 @ 100, +6 @ 100), bust/correction reducing partial 2 (6 -> 4),
fee revision (10 -> 6), cold NativeFinancialStreamSessionV2 checkpoint/restore across cut=10,
exact duplicate idempotent replay, AND DuplicateConflict payload mismatch guard!

Goal: quantbt-ag-a535935-r176-r180 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261180.
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditedReplayRequestV2, FinancialAuditPlanV1
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.financial_stream_binding import FinancialInputClockV2
from tests.q12116.test_oma_joint_funding_risk import _rows

SEED = 20261180
CALLER_SCHEMA = "ag180b.bust.v1"
CALLER_BYTES = b"ag180b-cut-10"


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _req(*, as_of: int = 20, dup_exact: bool = False, dup_conflict: bool = False):
    p1 = FinancialOperation(1, 1, "position_fill", (0, 0, 4), 2, 2, price="100", fees=((0, 10, 9301),))
    p2 = FinancialOperation(2, 2, "position_fill", (0, 0, 6), 4, 4, price="100", fees=((0, 15, 9301),))
    bust2 = FinancialOperation(3, 2, "correction", (2,), 12, 12, revision=1,
                               replacement=replace(p2, available_at=12, revision=1, payload=(0, 0, 4)))
    feerev1 = FinancialOperation(4, 1, "correction", (1,), 14, 14, revision=1,
                                 replacement=replace(p1, available_at=14, revision=1, fees=((0, 6, 9301),)))
    ops = [o for o in (p1, p2, bust2, feerev1) if o.available_at <= as_of]
    if dup_exact and as_of >= 14:
        ops.append(feerev1)
    if dup_conflict and as_of >= 14:
        ops.append(replace(feerev1, replacement=replace(p1, available_at=14, revision=1, fees=((0, 99, 9301),))))
    return FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,), currencies=(FinancialCurrency("1"),), instruments=(FinancialInstrument(0, "1"),),
            opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
            marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=100),),
            operations=tuple(ops), carry_bundle=CarryBundle(()), as_of=as_of, reporting_currency=0,
            observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(4, 10), capture_events=False),
            retention="audit",
        ),
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=32, maximum_cash_postings=64,
            maximum_position_postings=64, maximum_state_cells=128, maximum_auxiliary_rows=256,
        ),
    )


def _sim(req):
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=req)


def test_ag180b_two_partials_bust_feerev_cold_restore_and_conflict():
    """Opening 1000; p1 +4 (fee 10) + p2 +6 (fee 15) -> cut=10 cash=975, pos=10.
    Bust p2 (6->4) + fee rev p1 (10->6) -> cash=979, pos=8! Cold restore matches direct;
    exact dup idempotent; conflicting dup raises DuplicateConflict."""
    prefix = _req(as_of=10)
    full = _req(as_of=20)
    direct = _sim(full)

    with NativeFinancialStreamSessionV2(prefix) as owner:
        assert owner.advance_orders() is None
        pre = owner.result()
        assert float(pre.nav) == 975.0
        pkt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)

    cold, caller = NativeFinancialStreamSessionV2.restore(
        prefix, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema=CALLER_SCHEMA,
    )
    with cold:
        assert caller == CALLER_BYTES
        clocks = (
            FinancialInputClockV2(operation_id=3, source_id=2, source_sequence=0),
            FinancialInputClockV2(operation_id=4, source_id=1, source_sequence=0),
        )
        cold.append(full, expected_generation=0, financial_clocks=clocks)
        assert cold.advance_orders() is None
        restored = cold.result(finalize=True)

    assert float(restored.nav) == float(direct.nav) == 979.0
    lots = sum(int(r["lots"]) for r in _rows(restored, "account.terminal_positions"))
    assert lots == 8
    assert float(_sim(_req(as_of=20, dup_exact=True)).nav) == 979.0
    with pytest.raises(ValueError, match="DuplicateConflict"):
        _sim(_req(as_of=20, dup_conflict=True))
    _record({"round": "AG180", "attempt": "002", "pre_nav": 975.0, "final_nav": 979.0, "lots": lots, "conflict_guard": "DuplicateConflict", "seed": SEED})
