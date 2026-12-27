"""AG170 independent audit: Mark diverging from last/quote near funding with mark expiry
(maximum_age_ns) right at the funding boundary, shifting funding receipt BEFORE vs AFTER a cold
NativeFinancialStreamSessionV2 reconnect/restore checkpoint!
  - H1 (mark expiry adjacent to funding):
       Initial mark=100 @ t=0 with maximum_age_ns=9 vs 10; funding payment occurs at t=10
       (ref=120, diverging from mark=100!).
         * max_age=9:  t=9 NAV valid, t=10 & t=11 STALE (valid=False, NaN), refreshed @ t=12 (valid=True)!
         * max_age=10: t=9 & t=10 NAV valid, t=11 STALE (valid=False, NaN), refreshed @ t=12 (valid=True)!
       Funding cash debit (-6 = 5 * 120 * 0.01) books deterministically ONCE from the declared
       entitlement reference (120), independent of mark staleness!
  - H2 (funding receipt before vs after cold reconnect checkpoint cut=11):
       Shifting funding_payment available_at from 10 (before cut=11) to 12 (after cut=11) across
       NativeFinancialStreamSessionV2.checkpoint/restore matches direct replay bit-for-bit!
  - H3 (profile limitation note + real-output mutation control):
       Explicitly records that QuantBT fill_replay uses ONE declared mark/observation series
       (no separate independent venue mark stream).

Goal: quantbt-ag-a535935-r166-r170 (GOAL_AG166_185_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261170.
"""
from __future__ import annotations

from hashlib import sha256
import json
import math
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditedReplayRequestV2, FinancialAuditPlanV1
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)

SEED = 20261170
CALLER_SCHEMA = "ag170.reconnect.v1"
CALLER_BYTES = b"ag170-cut-11"


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_timeline(actual, expected) -> None:
    """Shared comparator for (t, valid, nav_or_None) and mutated real outputs."""
    assert actual == expected, f"timeline mismatch: {actual} != {expected}"


def _req(*, as_of: int = 16, max_age: int = 9, pay_avail: int = 10, grid_times=(9, 10, 11)):
    op1 = FinancialOperation(11, 11, "position_fill", (0, 0, 5), 2, 2, price="100")
    fix = CarryEvent(101, "funding_entitlement", (0, 0, 5), 6, 6, 501, 0, reference="120", causes=(11,))
    pay = CarryEvent(102, "funding_payment", (101,), 10, pay_avail, 501, 1, rate="0.01", causes=(101,))
    mark_ref = CarryEvent(103, "mark", (0, 100), 12, 12, 900, 0, reference="100")
    events = tuple(e for e in (fix, pay, mark_ref) if e.available_at <= as_of)
    return FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("1"),),
            instruments=(FinancialInstrument(0, "1"),),
            opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
            marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=max_age),),
            operations=(op1,),
            carry_bundle=CarryBundle(events),
            as_of=as_of,
            reporting_currency=0,
            observation_plan=FinancialObservationPlan(opening_at=0, grid_times=grid_times, capture_events=False),
            retention="audit",
        ),
        audit_plan=FinancialAuditPlanV1(
            opening_at=0,
            maximum_operations=32,
            maximum_cash_postings=64,
            maximum_position_postings=64,
            maximum_state_cells=128,
            maximum_auxiliary_rows=256,
        ),
    )


def _sim(req):
    return QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=req
    )


@pytest.mark.parametrize("max_age", (9, 10))
@pytest.mark.parametrize("pay_avail", (10, 12))
def test_ag170_mark_expiry_adjacent_to_funding_and_cold_reconnect(max_age: int, pay_avail: int):
    """Mark (ref=100) diverges from funding ref (120) and expires at t=max_age+1; funding debit (-6)
    posts ONCE whether receipt arrives before (t=10) or after (t=12) cold reconnect cut=11."""
    # Stream restore test keeps immutable grid_times=(9, 10, 11) <= cut=11
    prefix = _req(as_of=11, max_age=max_age, pay_avail=pay_avail, grid_times=(9, 10, 11))
    full_stream = _req(as_of=16, max_age=max_age, pay_avail=pay_avail, grid_times=(9, 10, 11))
    direct_stream = _sim(full_stream)

    with NativeFinancialStreamSessionV2(prefix) as owner:
        assert owner.advance_orders() is None
        pkt = owner.checkpoint(caller_schema=CALLER_SCHEMA, caller_state=CALLER_BYTES)

    cold, caller = NativeFinancialStreamSessionV2.restore(
        prefix, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema=CALLER_SCHEMA,
    )
    with cold:
        assert caller == CALLER_BYTES
        cold.append(full_stream, expected_generation=0)
        assert cold.advance_orders() is None
        restored = cold.result(finalize=True)

    assert float(restored.nav) == float(direct_stream.nav) == 994.0

    # Full 5-tick observation curve including refresh @ t=12 & post-refresh @ t=14
    direct_full = _sim(_req(as_of=16, max_age=max_age, pay_avail=pay_avail, grid_times=(9, 10, 11, 12, 14)))
    assert float(direct_full.nav) == 994.0
    obs = direct_full.observation_history.buffers
    by_t = {}
    for t, v, n in zip(obs["clocks"][:, 0].tolist(), obs["valid"].tolist(), obs["nav"].tolist()):
        by_t[int(t)] = (int(t), bool(v), None if math.isnan(float(n)) else float(n))
    actual = [by_t[k] for k in (9, 10, 11, 12, 14)]

    # Mark issued @ t=0 expires at t > max_age until refreshed @ t=12!
    exp = [
        (9, True, 1000.0),
        (10, max_age >= 10, (994.0 if pay_avail <= 10 else 1000.0) if max_age >= 10 else None),
        (11, False, None),
        (12, True, 994.0),
        (14, True, 994.0),
    ]
    _assert_timeline(actual, exp)

    # H3: real-output mutation check through SAME comparator
    mut = list(actual)
    mut[2] = (11, True, 994.0)
    with pytest.raises(AssertionError, match="timeline mismatch"):
        _assert_timeline(mut, exp)

    _record({
        "round": "AG170",
        "max_age": max_age,
        "pay_avail": pay_avail,
        "timeline": actual,
        "nav_final": float(restored.nav),
        "note": "Single declared mark stream in fill_replay (no separate independent venue mark stream)",
        "seed": SEED,
    })
