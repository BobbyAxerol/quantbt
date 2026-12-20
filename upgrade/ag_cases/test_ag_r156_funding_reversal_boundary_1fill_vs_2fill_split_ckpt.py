"""AG156 independent audit: Funding fixing right across a position-reversal boundary (+5 -> -3)
on the same instrument:
  - H1: Reversal in 1 fill (-8, fee=5) vs 2 fills through zero (-5 fee=3, -3 fee=2) yields
        BIT-IDENTICAL position (-3), realized PnL (+2000 minor), total fees (10 minor),
        entitlement, payment & terminal cash; inspects account.fees journal (3+2 split with
        source_ids 9402/9403) and account.operations clocks explicitly.
  - H2: Shifting funding_entitlement economic_at across the reversal boundary (t=9, t=10 vs t=11)
        while delayed available_at=20 & payment_at=21 flips long bill (-520 -> 101_470) to short
        receipt (+312 -> 102_302), verifying the 3rd entitlement field (requested_lots=5) and
        position episode split (closed long +5->0 vs open short 0->-3).
  - H3: Cold NativeFinancialStreamSessionV2 checkpoint cut BEFORE t=20 (appending late carry at
        t=20/21) matches warm bit-for-bit; real-output 1-minor mutation check.

Goal: quantbt-ag-a535935-r154-r159 (GOAL_AG154_159_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261156.
"""
from __future__ import annotations

from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_position_episodes import FinancialPositionFillV1, project_financial_position_episodes
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261156


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_funding_case(actual_bal: int, actual_pay: int, actual_pos: int, exp_bal: int, exp_pay: int, exp_pos: int) -> None:
    """Shared comparator for real funding reversal output and mutated real output."""
    assert actual_pos == exp_pos, f"position mismatch: {actual_pos} != {exp_pos}"
    assert actual_pay == exp_pay, f"payment mismatch: {actual_pay} != {exp_pay}"
    assert actual_bal == exp_bal, f"balance mismatch: {actual_bal} != {exp_bal}"


def _rev_req(*, two_fill: bool, fix_at: int, include_carry: bool = True, as_of: int = 30):
    ops = [FinancialOperation(1, 1, "position_fill", (0, 0, 5), 2, 2, price="100", fees=((0, 5, 9401),))]
    if two_fill:
        # Odd split across zero: 3 + 2 = 5 minor total fee (matches 1-fill fee=5!)
        ops.append(FinancialOperation(2, 2, "position_fill", (0, 0, -5), 10, 10, price="104", fees=((0, 3, 9402),)))
        ops.append(FinancialOperation(3, 3, "position_fill", (0, 0, -3), 10, 10, price="104", fees=((0, 2, 9403),)))
    else:
        ops.append(FinancialOperation(2, 2, "position_fill", (0, 0, -8), 10, 10, price="104", fees=((0, 5, 9402),)))
    events = ()
    if include_carry:
        # payload=(account=0, instrument=0, requested_lots=5)
        events = (
            CarryEvent(601, "funding_entitlement", (0, 0, 5), fix_at, 20, 900, 0, reference="104"),
            CarryEvent(602, "funding_payment", (601,), 21, 21, 900, 1, rate="0.01", causes=(601,)),
        )
    return FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,), currencies=(FinancialCurrency("0.01"),), instruments=(FinancialInstrument(0, "1"),),
            operations=tuple(ops), opening_balances=((0, 0, (100_000, 0, 0, 0, 0, 0, 0)),),
            as_of=as_of, reporting_currency=0,
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=1000),),
            marks=(FinancialPrice(104.0, 0, 0, maximum_age_ns=1000),),
            carry_bundle=CarryBundle(events),
            observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(5, 10, 15), capture_events=False),
            retention="audit", admission="recorded_fact",
        ),
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=64, maximum_cash_postings=128,
            maximum_position_postings=64, maximum_state_cells=128, maximum_auxiliary_rows=256,
        ),
    )


@pytest.mark.parametrize("fix_at,exp_lots,exp_pay,exp_bal", [
    # Realized PnL = 5*(104-100)*100 = +2000; fees = 10; pre-funding = 101_990.
    # t=9 or t=10: entitled to +5 long -> pays 5*104*0.01*100 = -520 -> 101_470.
    # t=11: entitled to -3 short -> receives 3*104*0.01*100 = +312 -> 102_302.
    (9, 5, -520, 101_470),
    (10, 5, -520, 101_470),
    (11, -3, 312, 102_302),
])
def test_ag156_h1_h2_1fill_vs_2fill_reversal_across_fixing_boundary(fix_at: int, exp_lots: int, exp_pay: int, exp_bal: int):
    """H1/H2: 1-fill (-8) == 2-fill (-5,-3) through zero at every economic_at boundary (9, 10, 11).
    Checks account.fees journal (3+2 split), account.operations clocks, and entitlement 3rd field."""
    ep = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    r1 = ep.simulate(financial_request=_rev_req(two_fill=False, fix_at=fix_at))
    r2 = ep.simulate(financial_request=_rev_req(two_fill=True, fix_at=fix_at))

    # Inspect journal fees explicitly (1-fill: [5, 5]; 2-fill: [5, 3, 2])
    fees1 = [(int(r["count"]), int(r["source_id"])) for r in r1.financial_audit_page("account.fees", 0)["rows"]]
    fees2 = [(int(r["count"]), int(r["source_id"])) for r in r2.financial_audit_page("account.fees", 0)["rows"]]
    assert fees1 == [(5, 9401), (5, 9402)]
    assert fees2 == [(5, 9401), (3, 9402), (2, 9403)]
    assert sum(c for c, _ in fees1) == sum(c for c, _ in fees2) == 10

    for res in (r1, r2):
        bal = int(res.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"])
        ent = res.financial_audit_page("carry.entitlements", 0)["rows"][0]
        pay = int(res.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"])
        pos = int(res.native.position_lots[0])
        assert int(ent["requested_lots"]) == 5 and int(ent["lots"]) == exp_lots
        assert int(ent["account"]) == 0 and int(ent["instrument"]) == 0
        assert ent["paid"] is True
        _assert_funding_case(bal, pay, pos, exp_bal, exp_pay, -3)

    # Confirm 2-fill operations clocks explicitly (op 1 @ t=2, op 2 & 3 @ t=10, funding cashflow @ t=21)
    ops2 = [(o["kind"], int(o["economic_at"]), int(o["available_at"])) for o in r2.financial_audit_page("account.operations", 0)["rows"]]
    assert ops2 == [("PositionFill", 2, 2), ("PositionFill", 10, 10), ("PositionFill", 10, 10), ("SettledCashflow", 21, 21)]

    # Verify independent episode projection: BOTH 2-fill (+5/-5/-3, fees 5/3/2) AND 1-fill (+5/-8, fees 5/5)!
    proj2 = project_financial_position_episodes((
        FinancialPositionFillV1(
            operation_id=1, source_event_id=1, account=0, instrument=0, currency=0,
            economic_at=2, available_at=2, before_lots=0, after_lots=5,
            before_realized_count=0, after_realized_count=0, fees=((0, 5, 9401),),
        ),
        FinancialPositionFillV1(
            operation_id=2, source_event_id=2, account=0, instrument=0, currency=0,
            economic_at=10, available_at=10, before_lots=5, after_lots=0,
            before_realized_count=0, after_realized_count=2000, fees=((0, 3, 9402),),
        ),
        FinancialPositionFillV1(
            operation_id=3, source_event_id=3, account=0, instrument=0, currency=0,
            economic_at=10, available_at=10, before_lots=0, after_lots=-3,
            before_realized_count=2000, after_realized_count=2000, fees=((0, 2, 9403),),
        ),
    ), currency=0, opening_ns=0, closing_ns=30)
    assert len(proj2.episodes) == 2
    assert (proj2.episodes[0].side, proj2.episodes[0].close_transition, proj2.episodes[0].remaining_lots, proj2.episodes[0].gross_count, proj2.episodes[0].fee_count) == ("long", "FLAT", 0, 2000, Fraction(8, 1))
    assert (proj2.episodes[1].side, proj2.episodes[1].close_transition, proj2.episodes[1].remaining_lots, proj2.episodes[1].fee_count) == ("short", None, -3, Fraction(2, 1))
    assert (proj2.fee_count, proj2.gross_count, proj2.net_count, proj2.terminal_positions) == (10, 2000, 1990, ((0, 0, -3, 2000),))

    proj1 = project_financial_position_episodes((
        FinancialPositionFillV1(
            operation_id=1, source_event_id=1, account=0, instrument=0, currency=0,
            economic_at=2, available_at=2, before_lots=0, after_lots=5,
            before_realized_count=0, after_realized_count=0, fees=((0, 5, 9401),),
        ),
        FinancialPositionFillV1(
            operation_id=2, source_event_id=2, account=0, instrument=0, currency=0,
            economic_at=10, available_at=10, before_lots=5, after_lots=-3,
            before_realized_count=0, after_realized_count=2000, fees=((0, 5, 9402),),
        ),
    ), currency=0, opening_ns=0, closing_ns=30)
    assert len(proj1.episodes) == 2
    assert (proj1.episodes[0].side, proj1.episodes[0].close_transition, proj1.episodes[0].remaining_lots, proj1.episodes[0].gross_count, proj1.episodes[0].fee_count) == ("long", "REVERSAL", 0, 2000, Fraction(65, 8))
    assert (proj1.episodes[1].side, proj1.episodes[1].close_transition, proj1.episodes[1].remaining_lots, proj1.episodes[1].fee_count) == ("short", None, -3, Fraction(15, 8))
    assert (proj1.fee_count, proj1.gross_count, proj1.net_count, proj1.terminal_positions) == (10, 2000, 1990, ((0, 0, -3, 2000),))

    # Real-output 1-minor mutation check through SAME comparator helper
    b1 = int(r1.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"])
    p1 = int(r1.financial_audit_page("carry.funding_payments", 0)["rows"][0]["amount"])
    with pytest.raises(AssertionError, match="balance mismatch"):
        _assert_funding_case(b1 + 1, p1, -3, exp_bal, exp_pay, -3)

    _record({"round": "AG156", "case": f"h1_h2_fix_at_{fix_at}", "ent_lots": exp_lots, "requested_lots": 5, "pay": exp_pay, "bal": exp_bal, "fees_split": fees2, "one_eq_two": True})


def test_ag156_h3_checkpoint_before_delayed_funding_receipt_warm_eq_cold():
    """H3: Checkpoint strictly after reversal (t=15, pre-funding available=101_990) and BEFORE delayed
    funding receipt (t=20/21); append full carry request and confirm warm == cold bit-exact."""
    pre = FinancialExecutionRequestV1(financial=_rev_req(two_fill=True, fix_at=10, include_carry=False, as_of=15))
    full = FinancialExecutionRequestV1(financial=_rev_req(two_fill=True, fix_at=10, include_carry=True, as_of=30))
    schema = "ag156.rev.v1"
    with NativeFinancialStreamSessionV2(pre) as owner:
        _advance(owner)
        assert int(owner.result().financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"]) == 101_990
        pkt = owner.checkpoint(caller_schema=schema, caller_state=b"pre-fund")
        owner.append(full, expected_generation=0)
        _advance(owner)
        warm = owner.result(finalize=True)

    cold_o, st = NativeFinancialStreamSessionV2.restore(pre, pkt, expected_sha256=sha256(pkt).hexdigest(), caller_schema=schema)
    assert st == b"pre-fund"
    with cold_o:
        cold_o.append(full, expected_generation=0)
        _advance(cold_o)
        cold = cold_o.result(finalize=True)

    for sec in ("account.terminal_balances", "carry.entitlements", "carry.funding_payments"):
        assert cold.financial_audit_page(sec, 0)["rows"] == warm.financial_audit_page(sec, 0)["rows"]
    assert int(warm.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"]) == 101_470
    _record({"round": "AG156", "case": "h3_ckpt_before_delayed_funding", "pre_cash": 101_990, "post_cash": 101_470, "warm_eq_cold": True})
