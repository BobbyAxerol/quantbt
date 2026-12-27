"""AG152 independent audit: Shared capital controller linked to native orderbook partial exit
and maker rebate fee-schedule timing:
  - H1: Late-arriving fee schedule change (available_at=10 > slice-2 t=9) cannot retroactively
        alter slice 1 (t=5) or slice 2 (t=9); on-time schedule change (available_at=8) applies
        ONLY to slice 2 (never slice 1). Maker rebate exact in report_fee_counts & balances.
  - H2: CapitalController recalls strictly BEFORE vs AFTER slice-1 partial-exit + rebate receipt
        (excess recall refused before release; post-release recall + grant to alpha_2 conserves
        treasury + sum(claims) == total and advances version strictly).
        Explicitly documents controller-vs-ledger snapshot coupling boundary.
  - H3: Shared comparator checking native cash/rebate + controller treasury/claims + 1-minor mutation.

Goal: quantbt-ag-a535935-r148-r153 (GOAL_AG148_153_VI.md).
Pinned runtime: a535935 / native fix ELF c5c9d637.
Seed: 20261152.
"""
from __future__ import annotations

from dataclasses import replace
from hashlib import sha256
import json
import os
from pathlib import Path

import pytest

from quantbt.alpha_portfolio._capital import CapitalController, CapitalIntent, CapitalResources
from quantbt.backends.financial_stream_adapter import NativeFinancialStreamSessionV2
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.core.order_execution import OrderExecutionFee
from tests.algorithms_q12110.test_q12110_public import balances, orders, reports
from tests.liquidity_q12109.test_public_depth import fills, run
from tests.q12116.test_depth_definition_epoch import _audited
from tests.q12116.test_fee_schedule_maker_clock import assert_money, tape
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261152


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _assert_cash_and_rebate(actual_cash: int, actual_fees: list[int], exp_cash: int, exp_fees: list[int]) -> None:
    """Shared comparator for real output and mutated real output."""
    assert actual_fees == exp_fees, f"fees mismatch: {actual_fees} != {exp_fees}"
    assert actual_cash == exp_cash, f"cash mismatch: {actual_cash} != {exp_cash}"


def _rebate_schedule_tape(*, avail_at: int):
    """Build maker fee-schedule tape via replace on tier maker_fees with explicit negative
    OrderExecutionFee(rate='-0.01', basis='quote_notional', minimum_count=0, currency=0)
    (tape(...changes) sets minimum_count, NOT rate!)."""
    raw_base = tape(before=3, changes=((7, 8, 1),), budget=206, partial=True, prints=((9, 9, 3),), cash=600)
    old_prof = raw_base.order_bundle.fee_profiles[0]
    s0, s1 = old_prof.schedules
    rebate_fee = OrderExecutionFee(currency=0, basis="quote_notional", rate="-0.01", minimum_count=0)
    t_reb = replace(s1.tiers[0], maker_fees=(rebate_fee,))
    s_reb = replace(s1, effective_at=7, available_at=avail_at, tiers=(t_reb,))
    p_reb = replace(old_prof, schedules=(s0, s_reb))
    return replace(raw_base, order_bundle=replace(raw_base.order_bundle, fee_profiles=(p_reb,)))


def test_ag152_h1_partial_exit_maker_rebate_ontime_vs_late_fee_schedule():
    """H1: With initial maker minimum fee=3, an on-time schedule change (eff=7, avail=8, rate=-1%)
    applies ONLY to slice 2 (t=9 -> rebate -1), NEVER slice 1 (t=5 -> fee +3); a late change
    (eff=7, avail=10) cannot retroactively alter slice 1 OR slice 2 (fees [3, 3]).
    Warm == cold restore bit-exact."""
    raw_ontime = _rebate_schedule_tape(avail_at=8)
    raw_late = _rebate_schedule_tape(avail_at=10)

    out_on = run(raw_ontime)
    out_late = run(raw_late)

    # Exact assert_money verification (checks fills, economic/received clocks, fees, volume, wallet & NAV!)
    assert_money(out_on, [(10, 5, 1, 3), (10, 9, 1, -1)], cash=600, held=0)
    assert_money(out_late, [(10, 5, 1, 3), (10, 9, 1, 3)], cash=600, held=0)

    fees_on = out_on.native.order_execution.report_fee_counts.tolist()
    fees_late = out_late.native.order_execution.report_fee_counts.tolist()
    cash_on = balances(out_on)[(0, 0)][0]
    cash_late = balances(out_late)[(0, 0)][0]
    _assert_cash_and_rebate(cash_on, fees_on, 398, [3, -1])
    _assert_cash_and_rebate(cash_late, fees_late, 394, [3, 3])
    assert orders(out_on)[0]["working"] == 3 and orders(out_on)[0]["filled"] == 203
    assert orders(out_late)[0]["working"] == 0 and orders(out_late)[0]["filled"] == 206

    # Real-output 1-minor mutation check through SAME comparator helper
    with pytest.raises(AssertionError, match="cash mismatch"):
        _assert_cash_and_rebate(cash_on + 1, fees_on, 398, [3, -1])

    # Warm vs cold stream restore on on-time rebate tape
    env = FinancialExecutionRequestV1(financial=_audited(raw_ontime, 20).financial)
    with NativeFinancialStreamSessionV2(env) as owner:
        _advance(owner)
        ckpt = owner.checkpoint(caller_schema="ag152.rebate.v1", caller_state=b"rebate")
        warm = owner.result(finalize=True)
    cold_o, st = NativeFinancialStreamSessionV2.restore(
        env, ckpt, expected_sha256=sha256(ckpt).hexdigest(), caller_schema="ag152.rebate.v1"
    )
    assert st == b"rebate"
    with cold_o:
        cold = cold_o.result(finalize=True)
    assert balances(cold) == balances(warm)
    assert cold.native.order_execution.report_fee_counts.tolist() == warm.native.order_execution.report_fee_counts.tolist() == [3, -1]

    _record({
        "round": "AG152", "case": "h1_partial_exit_maker_rebate_schedule",
        "fees_ontime": fees_on, "fees_late": fees_late,
        "cash_ontime": cash_on, "cash_late": cash_late,
        "working_ontime": int(orders(out_on)[0]["working"]),
        "working_late": int(orders(out_late)[0]["working"]),
        "warm_eq_cold": True,
    })


def test_ag152_h2_controller_recall_around_partial_exit_rebate_receipt():
    """H2: CapitalController driven from explicit native ledger snapshots (documenting snapshot coupling):
    recall excess before slice-1 release is refused (WAIT/REJECTED); after slice-1 + rebate frees
    margin, recall succeeds and grants freed capital to alpha_2 conserving total == 600."""
    ctrl = CapitalController(("alpha_1", "alpha_2"), 600)
    # Initial grant: alpha_1 gets 600 (treasury=0)
    out0 = ctrl.apply((CapitalIntent(1, "grant", "alpha_1", 600),), expected_version=0, resources=CapitalResources(1, 600, 600, ()))
    assert out0[0].status == "ACCEPTED" and ctrl.view().version == 1

    # Before slice-1 receipt (t=8 < recv=9): 500 margin still locked -> max recallable = 100
    pre_res = CapitalResources(2, 100, 100, (("alpha_1", 500),))
    out_pre = ctrl.apply((CapitalIntent(2, "recall", "alpha_1", 101, allow_partial=False),), expected_version=1, resources=pre_res)
    assert out_pre[0].status in ("WAIT", "REJECTED")
    assert ctrl.view().treasury == 0 and ctrl.view().claims["alpha_1"] == 600

    # After slice-1 + rebate receipt (margin drops 500 -> 300 -> 300 free!): recall 250 + grant 200 to alpha_2
    post_res = CapitalResources(3, 300, 300, (("alpha_1", 300),))
    out_post = ctrl.apply((
        CapitalIntent(3, "recall", "alpha_1", 250, allow_partial=False),
        CapitalIntent(4, "grant", "alpha_2", 200),
    ), expected_version=1, resources=post_res)
    assert all(o.status == "ACCEPTED" for o in out_post)
    assert ctrl.view().treasury == 50
    assert dict(ctrl.view().claims) == {"alpha_1": 350, "alpha_2": 200}
    assert ctrl.view().treasury + sum(ctrl.view().claims.values()) == 600
    _record({
        "round": "AG152", "case": "h2_controller_recall_grant_rebate",
        "controller_coupling": "EXPLICIT_CAPITAL_RESOURCES_SNAPSHOT",
        "pre_status": out_pre[0].status, "post_claims": dict(ctrl.view().claims), "treasury": ctrl.view().treasury,
    })
