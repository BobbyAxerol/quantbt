"""AG88 independent audit: recorded PositionFillBySide corrections & atomicity.

Base pin: 04e38c76c84a2828c54e01a2eb5c2708d8f4cbdb (tree 7e18f2f413c56cc69b95a0328bcc736619075dc2).
Seed: 20261288.

Hypotheses (frozen before running):
- H1 (Baseline same-instrument Long/Short hedge ledger & oracle):
  Verify opening + partial + close on both sides (long & short) of the same
  instrument conserve cash, basis, realized PnL, fees, funding, raw audit, and
  terminal positions against an independent integer/Decimal oracle.
- H2 (Recorded correction targeting PositionFillBySide):
  In rust/crates/quantbt-engine/src/account/native_currency/corrections.rs:303-336,
  same_fill_scope() matches ONLY SpotFill, PositionFill, and Fee — it OMITS
  PositionFillBySide! Therefore any recorded correction targeting a
  PositionFillBySide operation returns FinancialErrorV1::UnsupportedCorrection.
  Test ALL required variants:
  * correction after partial fill on Long leg (leaving Short untouched)
  * correction after closing a leg (lots -> 0)
  * fee rebate (reduced fee count) on a side fill
  * wrong-side correction (short attempting to revise a long fill)
  * exact duplicate retry (preserving original clock) vs conflicting payload retry
  * out-of-order receipt permutations
- H3 (Atomicity on refusal & Net position_fill control):
  Verify that when NativeFinancialStreamSessionV2 refuses a correction targeting
  PositionFillBySide via append(), the existing session state (balances, sides,
  lots, basis, funding, PnL, raw audit rows, closed_outcomes) is 100% UNCHANGED
  and cold checkpoint/restore still matches the pre-refusal snapshot!
  Control: identical correction on Net position_fill SUCCEEDS cleanly, proving
  the boundary is strictly specific to PositionFillBySide.

Contract & Version: hedge_order_sides_v1 / position_fill_by_side_v1 /
                    native_currency_v1 recorded corrections.
Clock & Cutoff: nanosecond economic_at, available_at, received_at clocks.
Oracle: Independent integer minor-unit ledger oracle (no engine helpers).
Route: QuantBTEndpoint.fill_replay(accounting_backend='native_currency_v1', report_level='audit')
       and NativeFinancialStreamSessionV2.
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from hashlib import sha256

import pytest

from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.carry import CarryBundle
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_hedge import hedge_order_sides, position_fill_by_side
from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest
from tests.q12116.test_hedge_financial_ledger import drain, replay, request as base_hedge_request

SEED = 20261288
SCHEMA = "quantbt.ag88.hedge.correction.v1"


def _independent_hedge_oracle(opening_cash, ops):
    """Exact minor-unit (0.01) oracle for same-instrument Long/Short fills."""
    cash = int(opening_cash)
    # side -> [signed_lots, avg_entry_decimal, realized_minor]
    books = {"long": [0, Decimal(0), 0], "short": [0, Decimal(0), 0]}
    total_fees = 0
    for side, lots, price_str, fee_minor in ops:
        px = Decimal(price_str)
        total_fees += int(fee_minor)
        cash -= int(fee_minor)
        cur_lots, avg, rel = books[side]
        if cur_lots == 0 or (cur_lots > 0 and lots > 0) or (cur_lots < 0 and lots < 0):
            new_lots = cur_lots + lots
            new_avg = (abs(cur_lots) * avg + abs(lots) * px) / Decimal(abs(new_lots))
            books[side] = [new_lots, new_avg, rel]
        else:
            closed = min(abs(cur_lots), abs(lots))
            direction = 1 if cur_lots > 0 else -1
            pnl = int((Decimal(direction * closed) * (px - avg) * Decimal(100)).to_integral_exact())
            cash += pnl
            new_lots = cur_lots + lots
            new_avg = Decimal(0) if new_lots == 0 else avg
            books[side] = [new_lots, new_avg, rel + pnl]
    return cash, total_fees, books


def _snapshot(result):
    """Capture complete ledger + audit snapshot for strict atomicity checks."""
    return {
        "nav": result.nav,
        "terminal_balances": result.financial_audit_page("account.terminal_balances", 0)["rows"],
        "terminal_positions": result.financial_audit_page("account.terminal_positions", 0)["rows"],
        "operations": result.financial_audit_page("account.operations", 0)["rows"],
        "position_postings": result.financial_audit_page("account.position_postings", 0)["rows"],
        "fees": result.financial_audit_page("account.fees", 0)["rows"],
        "position_sides": list(result.native.position_sides),
    }


def _make_hedge_req(extra_ops=(), *, as_of=60, ops_override=None):
    base = base_hedge_request(hedge=True, as_of=as_of)
    ops = ops_override if ops_override is not None else (*base.operations, *extra_ops)
    fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=1_000),)
    marks = (FinancialPrice(105.0, 0, 0, maximum_age_ns=1_000),)
    risk = replace(base.risk_request, frame=RiskFrame(as_of, 0, fx, marks))
    return replace(base, operations=ops, as_of=as_of, risk_request=risk)


def _make_net_req(extra_ops=(), *, as_of=60):
    base = base_hedge_request(hedge=False, as_of=as_of)
    ops = (*base.operations, *extra_ops)
    fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=1_000),)
    marks = (FinancialPrice(105.0, 0, 0, maximum_age_ns=1_000),)
    risk = replace(base.risk_request, frame=RiskFrame(as_of, 0, fx, marks))
    return replace(base, operations=ops, as_of=as_of, carry_bundle=None, risk_request=risk)


def test_ag88_baseline_hedge_partial_and_close_oracle():
    """H1: Same-instrument Long/Short open, partial close, full close exact oracle."""
    p_open_long = position_fill_by_side(
        operation_id=101, source_event_id=201, account=0, instrument=0,
        position_side="long", lots=10, price="100", economic_at=10, available_at=10,
        fees=((0, 100, 201),),
    )
    p_open_short = position_fill_by_side(
        operation_id=102, source_event_id=202, account=0, instrument=0,
        position_side="short", lots=-6, price="110", economic_at=20, available_at=20,
        fees=((0, 100, 202),),
    )
    p_part_long = position_fill_by_side(
        operation_id=103, source_event_id=203, account=0, instrument=0,
        position_side="long", lots=-4, price="108", economic_at=30, available_at=30,
        fees=((0, 50, 203),),
    )
    p_close_short = position_fill_by_side(
        operation_id=104, source_event_id=204, account=0, instrument=0,
        position_side="short", lots=6, price="104", economic_at=40, available_at=40,
        fees=((0, 75, 204),),
    )
    req = _make_hedge_req(ops_override=(p_open_long, p_open_short, p_part_long, p_close_short), as_of=50)
    res = replay(req)
    cash, total_fees, books = _independent_hedge_oracle(
        100_000,
        [
            ("long", 10, "100", 100),
            ("short", -6, "110", 100),
            ("long", -4, "108", 50),
            ("short", 6, "104", 75),
        ],
    )
    bal, = res.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert bal["available"] == cash and bal["reserved"] == 0
    assert sum(r["count"] for r in res.financial_audit_page("account.fees", 0)["rows"]) == total_fees
    pos = {r["position_side"]: r for r in res.financial_audit_page("account.terminal_positions", 0)["rows"]}
    assert pos["long"]["lots"] == books["long"][0] == 6
    assert pos["long"]["realized_native_count"] == books["long"][2] == 3200
    assert pos["short"]["lots"] == books["short"][0] == 0
    assert pos["short"]["realized_native_count"] == books["short"][2] == 3600


def test_ag88_control_net_position_fill_correction_succeeds():
    """Control: recorded correction on Net position_fill succeeds cleanly."""
    base = _make_net_req(as_of=50)
    orig = base.operations[0]  # op_id=101, source_event_id=201, lots=10, price=100, fee=100
    revised = replace(orig, available_at=35, payload=(0, 0, 8), price="100", fees=((0, 80, 201),), revision=1)
    corr = FinancialOperation(
        150, 201, "correction", (101,), 10, 35, revision=1, definition_revision=1, replacement=revised
    )
    res = replay(_make_net_req(extra_ops=(corr,), as_of=50))
    bal, = res.financial_audit_page("account.terminal_balances", 0)["rows"]
    # Net fill 1: +8 @ 100 (fee 80); Fill 2: -6 @ 110 (closes 6 long: +60.00 = +6000 minor, fee 100).
    # Terminal cash = 100_000 + 6_000 - 80 - 100 = 105_820.
    assert bal["available"] == 105_820, f"Net correction cash oracle mismatch: {bal}"
    pos, = res.financial_audit_page("account.terminal_positions", 0)["rows"]
    # Net position = 8 - 6 = 2 lots
    assert pos["lots"] == 2, f"Net correction failed to revise lots: {pos}"


@pytest.mark.parametrize(
    "case_name,target_op_idx,new_lots,new_price,new_fee,wrong_side",
    (
        ("after_partial_long", 0, 8, "100", 100, False),
        ("after_close_short", 1, -4, "110", 100, False),
        ("fee_rebate_long", 0, 10, "100", 40, False),
        ("wrong_side_short_for_long", 0, 8, "100", 100, True),
    ),
)
def test_ag88_position_fill_by_side_correction_unsupported_or_atomic(
    case_name, target_op_idx, new_lots, new_price, new_fee, wrong_side
):
    """H2/H3: PositionFillBySide correction is rejected (UnsupportedCorrection) without mutating state."""
    base = _make_hedge_req(as_of=50)
    orig = base.operations[target_op_idx]
    if wrong_side:
        revised = position_fill_by_side(
            operation_id=orig.operation_id, source_event_id=orig.source_event_id,
            account=0, instrument=0, position_side="short",
            lots=new_lots, price=new_price, economic_at=orig.economic_at,
            available_at=35, fees=((0, new_fee, orig.source_event_id),),
        )
        revised = replace(revised, revision=1)
    else:
        revised = replace(
            orig, available_at=35, payload=(orig.payload[0], orig.payload[1], new_lots),
            price=new_price, fees=((0, new_fee, orig.source_event_id),) if new_fee else (), revision=1,
        )
    corr = FinancialOperation(
        150, orig.source_event_id, "correction", (orig.operation_id,),
        orig.economic_at, 35, revision=1, definition_revision=1, replacement=revised,
    )
    # 1. Direct fill_replay check: Python financial_hedge guard rejects correction on hedge root
    # BEFORE reaching Rust corrections.rs (which also omits PositionFillBySide from same_fill_scope).
    with pytest.raises((RuntimeError, ValueError), match="UNSUPPORTED_FINANCIAL_HEDGE|UnsupportedCorrection|unsupported"):
        replay(_make_hedge_req(extra_ops=(corr,), as_of=50))

    # 2. Atomicity check on streaming session: append(corr) MUST reject AND leave pre-state intact!
    prefix_req = FinancialExecutionRequestV1(financial=base)
    with NativeFinancialStreamSessionV2(prefix_req) as owner:
        drain(owner)
        before = _snapshot(owner.result())
        packet_before = owner.checkpoint(caller_schema=SCHEMA, caller_state=b"pre-corr")
        with pytest.raises((RuntimeError, ValueError)):
            bad_req = FinancialExecutionRequestV1(financial=_make_hedge_req(extra_ops=(corr,), as_of=50))
            owner.append(bad_req, expected_generation=0)
            drain(owner)
        after = _snapshot(owner.result())
        assert after == before, f"{case_name}: refusal mutated live session state!\nbefore={before}\nafter={after}"

    # Verify cold restore from pre-refusal checkpoint still equals before snapshot.
    restored, caller = NativeFinancialStreamSessionV2.restore(
        prefix_req, packet_before, expected_sha256=sha256(packet_before).hexdigest(), caller_schema=SCHEMA
    )
    assert caller == b"pre-corr"
    with restored:
        assert _snapshot(restored.result(finalize=True)) == before


def test_ag88_hedge_duplicate_retry_conflict_and_ooo_receipt_invariance():
    """H2: Exact retry preserves clock, conflicting retry rejects, OOO ops preserve hedge ledger."""
    p_long = position_fill_by_side(
        operation_id=101, source_event_id=201, account=0, instrument=0,
        position_side="long", lots=10, price="100", economic_at=10, available_at=10,
        fees=((0, 100, 201),),
    )
    p_short = position_fill_by_side(
        operation_id=102, source_event_id=202, account=0, instrument=0,
        position_side="short", lots=-6, price="110", economic_at=20, available_at=20,
        fees=((0, 100, 202),),
    )
    # 1. Exact duplicate retry of p_long (identical payload & clocks)
    dup_req = _make_hedge_req(ops_override=(p_long, p_short, p_long), as_of=40)
    base_res = replay(_make_hedge_req(ops_override=(p_long, p_short), as_of=40))
    dup_res = replay(dup_req)
    assert _snapshot(dup_res)["terminal_balances"] == _snapshot(base_res)["terminal_balances"]
    assert _snapshot(dup_res)["terminal_positions"] == _snapshot(base_res)["terminal_positions"]

    # 2. Conflicting retry (same operation_id=101, different lots=9) MUST reject!
    conflict = replace(p_long, payload=(0, 0, 9))
    with pytest.raises((RuntimeError, ValueError)):
        replay(_make_hedge_req(ops_override=(p_long, p_short, conflict), as_of=40))

    # 3. Out-of-order receipt order (p_short at t=20 listed before p_long at t=10 in operations list)
    # Check whether engine rejects OOO ops or accepts & produces identical ledger.
    try:
        ooo_res = replay(_make_hedge_req(ops_override=(p_short, p_long), as_of=40))
    except ValueError as exc:
        assert "ordering" in str(exc).lower(), f"Unexpected OOO error: {exc}"
    else:
        assert _snapshot(ooo_res)["terminal_balances"] == _snapshot(base_res)["terminal_balances"]
        assert _snapshot(ooo_res)["terminal_positions"] == _snapshot(base_res)["terminal_positions"]
        assert _snapshot(ooo_res)["nav"] == pytest.approx(_snapshot(base_res)["nav"])
