"""AG239 independent audit: Fee schedule changes between post-only GTC entry
(rev 1, fee=3) and maker fill (rev 2, fee=1 at effective=7, available=8).
  1. Shift partial fill across cutoff (at in (6, 7, 8, 9)) across restore (cut in (5, 7, 8, 9)).
  2. Size-shrinking AMEND while resting across cutoff (preserves FIFO & releases cash reserve).
  3. Verify exact per-fill (currency, count) fee, report_fee_counts, fee_volume_counts (turnover),
     available, reserved, and NAV via independent integer oracle!
  4. Probe negative fee rebate guard on OrderExecutionFeeSchedule and document exact contract.

Tags: H1 [ENGINE], H2 [ENGINE], H3 [GUARD].
Seed: 20261239.
Route: NativeFinancialStreamSessionV2 via tests.q12116.test_fee_schedule_maker_clock.
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt.core.order_execution_rules import OrderExecutionFeeSchedule
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import book_event, fills, place
from tests.q12116.test_fee_schedule_maker_clock import tape, tier
from tests.q12116.test_spot_liability_frontier import replay

SEED = 20261239


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _compare_money(out, exp_seq: list[tuple[int, int, int, int]], *, cash: int = 600, held: int = 0):
    assert fills(out) == [(oid, 100, n) for oid, _, n, _ in exp_seq]
    rows = [r for r in reports(out) if r["fill_delta_lots"]]
    assert [(int(r["economic_at"]), int(r["received_at"])) for r in rows] == [(t, t + 4) for _, t, _, _ in exp_seq]
    count = sum(n for _, _, n, _ in exp_seq)
    exp_fees = [(0, f) for _, _, _, f in exp_seq]
    got_fees = [(int(r["currency"]), int(r["count"])) for r in out.financial_audit_page("account.fees", 0)["rows"]]
    assert got_fees == exp_fees, (got_fees, exp_fees)
    native = out.native.order_execution
    assert native.report_fee_counts.tolist() == [f for _, _, _, f in exp_seq]
    assert int(native.fee_volume_counts.sum()) == 100 * count
    w = balances(out)
    assert w[(0, 0)][:2] == (cash - count * 100 - sum(f for _, f in exp_fees) - held, held)
    assert w[(0, 1)][:2] == (count, 0)
    assert float(out.nav) == pytest.approx(float(cash - sum(f for _, f in exp_fees)), abs=1e-9)


@pytest.mark.parametrize("at", [6, 7, 8, 9])
@pytest.mark.parametrize("cut", [5, 7, 8, 9])
def test_ag239_h1_fee_schedule_cutoff_partial_maker_shift_restore(at: int, cut: int):
    raw = tape(changes=((7, 8, 1),), prints=((at, at, 2),))
    out = replay(raw, cut)
    # First fill at t=5 pays rev-1 fee=3 (1@100). Second fill at t=at pays rev-2 fee=1 only when at >= max(7,8)=8!
    ready = at >= 8
    exp = [(10, 5, 1, 3)] + ([(10, at, 1, 1)] if ready else [])
    _compare_money(out, exp)
    assert int(orders(out)[0]["working"]) == (0 if ready else 101)
    with pytest.raises(AssertionError):
        _compare_money(out, [(10, 5, 1, 3), (10, at, 1, 99)])
    _record({"round": "AG239", "tag": "ENGINE", "case": "cutoff_shift", "at": at, "cut": cut, "ready": ready})


def test_ag239_h2_amend_shrink_resting_maker_preserves_fifo_and_releases_reserve():
    # Budget=204 (quote_fee_inclusive) -> shrink to 103 releases full 101 reserve after 1@100 fill (fee=1 -> bal=(499, 0))!
    raw = tape(changes=((7, 8, 1),), budget=204, partial=False, prints=((9, 9, 2),))
    b = raw.order_bundle
    shrink = place(20, 6, action="amend", order_id=10, revision_id=2, demand_unit="quote_fee_inclusive", demand_count=103, price_ticks=100)
    raw = replace(raw, order_bundle=replace(b, scheduled_commands=(*b.scheduled_commands, shrink)))
    out = replay(raw, 7)
    _compare_money(out, [(10, 9, 1, 1)], cash=600, held=0)
    assert int(orders(out)[0]["working"]) == 2
    assert any(r["report_kind"] == 9 for r in reports(out))

    # Guard: changing demand_unit mid-life is rejected with ORDER_DEMAND_UNIT_CHANGE_UNSUPPORTED, preserving reserve 101.
    raw_bad_unit = tape(changes=((7, 8, 1),), budget=204, partial=False, prints=((9, 9, 2),))
    bu = raw_bad_unit.order_bundle
    bad_u = place(20, 6, action="amend", order_id=10, revision_id=2, demand_unit="lots", demand_count=1, price_ticks=100)
    out_bu = replay(replace(raw_bad_unit, order_bundle=replace(bu, scheduled_commands=(*bu.scheduled_commands, bad_u))), 7)
    assert any(r["reason"] == "ORDER_DEMAND_UNIT_CHANGE_UNSUPPORTED" for r in reports(out_bu))
    _compare_money(out_bu, [(10, 9, 1, 1)], cash=600, held=101)
    _record({"round": "AG239", "tag": "ENGINE+GUARD", "case": "amend_shrink", "fills": fills(out), "nav": float(out.nav)})


def test_ag239_h3_negative_rebate_schedule_contract_or_guard():
    # Check whether negative flat fee (maker rebate) is accepted or rejected by OrderExecutionFeeSchedule.
    try:
        raw = tape(changes=((7, 8, -1),), prints=((9, 9, 2),))
        out = replay(raw, 5)
        got_fees = [(int(r["currency"]), int(r["count"])) for r in out.financial_audit_page("account.fees", 0)["rows"]]
        # If supported, second maker fill earns rebate (-1) -> total fee = 3 + (-1) = 2!
        assert got_fees == [(0, 3), (0, -1)], got_fees
        assert float(out.nav) == pytest.approx(598.0, abs=1e-9)
        _record({"round": "AG239", "tag": "ENGINE", "case": "rebate_supported", "fees": got_fees, "nav": float(out.nav)})
    except ValueError as exc:
        # Document explicit guard rejection if negative rebates are disallowed.
        assert "fee" in str(exc).lower() or "negative" in str(exc).lower() or "nonnegative" in str(exc).lower() or "minimum" in str(exc).lower(), str(exc)
        _record({"round": "AG239", "tag": "GUARD", "case": "rebate_rejected", "error": str(exc)})
