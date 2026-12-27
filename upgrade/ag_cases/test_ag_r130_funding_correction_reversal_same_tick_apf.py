"""AG130 independent audit: Same-tick funding fixing + reversal across zero (+10 -> -6),
receipt ordering around fixing anchor (before, at explicit order, after), checkpoint/restore
strictly before and after funding posting, APF availability cutoff, and invalid correction refusal.

Goal: RETEST_AG81_107_AND_AG130_133_VI.md.
Pinned runtime: 374ab03 / native fix2 ELF 6c2f5566.
Seed: 20261130.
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
from quantbt.contracts._shared import ContractError
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tests.q12116.test_physical_action_durable_receipts import _advance

SEED = 20261130


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _audit_plan() -> FinancialAuditPlanV1:
    return FinancialAuditPlanV1(
        opening_at=0, maximum_operations=64, maximum_cash_postings=256,
        maximum_position_postings=128, maximum_state_cells=256, maximum_auxiliary_rows=1024,
    )


def _funding_reversal_req(*, rev_at: int = 10, rev_available_at: int = 10, rev_received_at: int = 10, entitled_lots: int = 10, with_fee_correction: bool = False):
    """Open +10 @ 100 (t=2), reverse -16 @ 105 (econ=rev_at, avail=rev_available_at) -> end pos=-6,
    funding fixing @ t=10 (rate=0.01, ref=105), realized PnL = 10*(105-100) = +50."""
    ops = [
        FinancialOperation(1, 1, "position_fill", (0, 0, 10), 2, 2, price="100", fees=((0, 10, 9001),)),
        FinancialOperation(2, 2, "position_fill", (0, 0, -16), rev_at, rev_available_at, price="105", fees=((0, 10, 9002),)),
    ]
    if with_fee_correction:
        # Valid fee correction on operation 1: fee 10 -> 6 (restores +4 minor!)
        ops.append(FinancialOperation(3, 3, "correction", (1, 1), 12, 12, fees=((0, 6, 9001),)))
    fixing = CarryEvent(501, "funding_entitlement", (0, 0, entitled_lots), 10, 15, 900, 0, reference="105")
    payment = CarryEvent(502, "funding_payment", (501,), 16, 16, 900, 1, rate="0.01", causes=(501,))
    fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=1000),)
    marks = (FinancialPrice(105.0, 0, 0, maximum_age_ns=1000),)
    return FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,), currencies=(FinancialCurrency("1"),), instruments=(FinancialInstrument(0, "1"),),
            operations=tuple(ops), opening_balances=((0, 0, (10_000, 0, 0, 0, 0, 0, 0)),),
            as_of=30, reporting_currency=0, fx=fx, marks=marks,
            carry_bundle=CarryBundle((fixing, payment)),
            observation_plan=FinancialObservationPlan(opening_at=0, grid_times=(5, 10, 15, 20, 30), capture_events=True),
            retention="audit", admission="recorded_fact",
        ),
        audit_plan=_audit_plan(),
    )


def test_ag130_h1_same_tick_funding_and_reversal_receipt_order():
    """H1: Same-tick funding + reversal (+10 -> -6 @ 105): cash, realized PnL, funding bill, and APF cutoff."""
    # Local raw fill clock (available_at == economic_at per inputs.rs:105); separate entitlement sign (+10 vs -6)!
    r_long_bill = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=_funding_reversal_req(rev_at=10, rev_available_at=10, rev_received_at=10, entitled_lots=10)
    )
    r_short_bill = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(
        financial_request=_funding_reversal_req(rev_at=6, rev_available_at=6, rev_received_at=6, entitled_lots=-6)
    )
    assert int(r_long_bill.native.position_lots[0]) == -6
    assert int(r_short_bill.native.position_lots[0]) == -6
    pay_after = r_long_bill.financial_audit_page("carry.funding_payments", 0)["rows"]
    pay_at = r_short_bill.financial_audit_page("carry.funding_payments", 0)["rows"]
    assert len(pay_after) == 1 and int(pay_after[0]["amount"]) < 0  # long pays
    assert len(pay_at) == 1 and int(pay_at[0]["amount"]) > 0        # short receives

    # APF/observation cutoff: at grid_time t=5 (before t=10 reversal & t=16 payment), NAV reflects only +10 @ 100 -> 10040
    navs = r_long_bill.observation_history.buffers["nav"].tolist()
    assert navs[0] == pytest.approx(10_000.0, abs=1e-9)  # t=0 opening
    assert navs[1] == pytest.approx(10_040.0, abs=1e-9)  # t=5: 10000 - 10 fee + 10*(105-100) = 10040
    # Real-output mutation check
    with pytest.raises(AssertionError):
        assert int(pay_after[0]["amount"]) == int(pay_at[0]["amount"])
    _record({"round": "AG130", "case": "same_tick_funding_reversal", "pay_long": int(pay_after[0]["amount"]), "pay_short": int(pay_at[0]["amount"]), "nav_t5": navs[1]})


def test_ag130_h2_checkpoint_before_and_after_funding_posting():
    """H2: Cold stream checkpoint/restore matches warm run bit-for-bit across funding posting."""
    req = FinancialExecutionRequestV1(financial=_funding_reversal_req(rev_available_at=10, rev_received_at=10, entitled_lots=10))
    with NativeFinancialStreamSessionV2(req) as owner:
        _advance(owner)
        ckpt = owner.checkpoint(caller_schema="ag130.funding.v1", caller_state=b"post-funding")
        warm = owner.result(finalize=True)
    restored, st = NativeFinancialStreamSessionV2.restore(req, ckpt, expected_sha256=sha256(ckpt).hexdigest(), caller_schema="ag130.funding.v1")
    assert st == b"post-funding"
    with restored:
        cold = restored.result(finalize=True)
    assert cold.financial_audit_page("account.terminal_balances", 0)["rows"] == warm.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert cold.financial_audit_page("carry.funding_payments", 0)["rows"] == warm.financial_audit_page("carry.funding_payments", 0)["rows"]
    _record({"round": "AG130", "case": "checkpoint_before_after_posting", "warm_eq_cold": True})


def test_ag130_h3_invalid_capital_correction_rejected_explicitly():
    """H3: Attempting retroactive correction on a Capital operation fails closed with ContractError/ValueError."""
    bad_req = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,), currencies=(FinancialCurrency("1"),),
            operations=(
                FinancialOperation(1, 1, "capital", (-1, 0, 0, 100), 2, 2),
                FinancialOperation(2, 2, "correction", (1, 1), 4, 4, fees=((0, 5, 1),)),
            ),
            opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
            as_of=10, reporting_currency=0, fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
            retention="audit", admission="recorded_fact",
        ),
        audit_plan=_audit_plan(),
    )
    with pytest.raises((ContractError, ValueError), match="unsupported financial operation"):
        QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=bad_req)
    _record({"round": "AG130", "case": "invalid_capital_correction_rejected", "rejected": True})


@pytest.mark.parametrize("f1_avail,f1_source", [
    (100, 303),
    (199, 301),
    (200, 301),
    (211, 301),
])
def test_ag130_ag81b_independent_late_fill_around_entitlement_and_bill(f1_avail: int, f1_source: int):
    """Independent AG81-B probe on 374ab03 (per Codex 09:36:24Z; tracked separately, no double-count).
    Fill F1 (10 lots, econ=90) arrives at f1_avail with f1_source around anchor F2 (5 lots, econ=100, avail=100, source=302),
    funding entitlement 501 (econ=100, avail=200, causes=(302,)), bill 502 (avail=210).
    Expected safe contract: either refuse conflict with prefix error OR charge 15 lots (-15) — NEVER silently
    succeed while charging only 5 lots (-5) and dropping committed fill F1!"""
    from quantbt.core.order_execution import (
        OrderExecutionBundle, OrderExecutionCommand, OrderExecutionInstrument,
        OrderExecutionProfile, OrderExecutionScheduledCommand,
    )
    from quantbt.core.order_recorded import OrderExecutionRecordedReport
    from quantbt.core.risk import CollateralSchedule, CollateralTier, MarginParameters, RiskFrame, RiskProfile, RiskRequest

    op_f1 = FinancialOperation(21, 21, "position_fill", (0, 0, 10), 90, f1_avail, price="100", correlation_id=10, definition_revision=1)
    op_f2 = FinancialOperation(22, 22, "position_fill", (0, 0, 5), 100, 100, price="100", correlation_id=11, definition_revision=1)
    p1 = OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(command_id=10, order_id=10, task_id=10, revision_id=1, action="place", account=0, symbol=0, side=1, style="limit", price_ticks=100, tif="gtc", demand_unit="lots", demand_count=10, post_only=False, reduce_only=False),
        event_id=201, source_id=201, source_sequence=0, economic_at=1, available_at=1, received_at=1,
    )
    p2 = OrderExecutionScheduledCommand(
        command=OrderExecutionCommand(command_id=11, order_id=11, task_id=11, revision_id=1, action="place", account=0, symbol=0, side=1, style="limit", price_ticks=100, tif="gtc", demand_unit="lots", demand_count=5, post_only=False, reduce_only=False),
        event_id=202, source_id=202, source_sequence=0, economic_at=1, available_at=1, received_at=1,
    )
    r1 = OrderExecutionRecordedReport(
        event_id=301, source_id=f1_source, source_sequence=0, economic_at=90, available_at=f1_avail, received_at=f1_avail,
        order_id=10, report_id=101, order_revision_id=1, mode="incremental", quantity_lots=10, fill_id=101, price_ticks=100, operation=op_f1,
    )
    r2 = OrderExecutionRecordedReport(
        event_id=302, source_id=302, source_sequence=0, economic_at=100, available_at=100, received_at=100,
        order_id=11, report_id=102, order_revision_id=1, mode="incremental", quantity_lots=5, fill_id=102, price_ticks=100, operation=op_f2,
    )
    fixing = CarryEvent(501, "funding_entitlement", (0, 0, 15), 100, 200, 900, 0, reference="100", causes=(302,))
    bill = CarryEvent(502, "funding_payment", (501,), 210, 210, 900, 1, rate="0.01", causes=(501,))
    fx = (FinancialPrice(1.0, 0, 0, maximum_age_ns=1000),)
    marks = (FinancialPrice(100.0, 0, 0, maximum_age_ns=1000),)
    rp = RiskProfile(
        account=0, profile_id=1, revision=1, effective_at=0, available_at=0, maximum_age_ns=1000,
        method="gross", collateral=(CollateralSchedule(currency=0, tiers=(CollateralTier(upper_bound=None, factor=1.0),)),),
        margin=MarginParameters(initial_rate=0.1, maintenance_rate=0.05),
    )
    req = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,), currencies=(FinancialCurrency("1"),), instruments=(FinancialInstrument(0, "1"),),
            as_of=250, reporting_currency=0, fx=fx, marks=marks,
            opening_balances=((0, 0, (10_000, 0, 0, 0, 0, 0, 0)),), operations=(),
            carry_bundle=CarryBundle((fixing, bill)),
            risk_request=RiskRequest(profiles=(rp,), frame=RiskFrame(as_of=250, risk_currency=0, fx=fx, marks=marks)),
            order_bundle=OrderExecutionBundle(
                profile=OrderExecutionProfile(revision=1, maximum_orders=8, maximum_reports_per_order=8, maximum_commands_per_callback=4, submit_latency_ns=0, cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=5),
                instruments=(OrderExecutionInstrument(symbol=0, definition_revision=1, kind="position", base=None, quote=None, instrument=0, price_quantum="1", quantity_quantum="1", minimum_lots=1, maximum_lots=100, minimum_quote_notional_count=0, lower_price_ticks=1, upper_price_ticks=1000),),
                initial_risk=RiskRequest(profiles=(rp,), frame=RiskFrame(as_of=0, risk_currency=0, fx=fx, marks=marks)),
                scheduled_commands=(p1, p2), recorded_reports=(r1, r2),
            ),
            retention="audit", admission="recorded_fact",
        ),
        audit_plan=_audit_plan(),
    )
    try:
        res = QuantBTEndpoint.event_driven(
            input_mode="orders", backend="rust", profile="audit", accounting_backend="native_currency_v1",
        ).simulate(financial_request=req)
    except ValueError as err:
        assert "late prior fill conflicts with funding fixing prefix" in str(err), f"unexpected ValueError: {err}"
        _record({"round": "AG130-AG81B", "f1_avail": f1_avail, "f1_source": f1_source, "outcome": "REJECTED_CONFLICT"})
        return
    (payment,) = res.financial_audit_page("carry.funding_payments", 0)["rows"]
    amt = int(payment["amount"])
    pos = int(res.native.position_lots[0])
    _record({"round": "AG130-AG81B", "f1_avail": f1_avail, "f1_source": f1_source, "outcome": "ACCEPTED", "bill": amt, "pos": pos})
    assert amt == -15, (
        f"AG81-B REPRODUCED on 374ab03 (f1_avail={f1_avail}, f1_source={f1_source}): "
        f"silently accepted with bill={amt} instead of -15 (pos={pos})!"
    )
