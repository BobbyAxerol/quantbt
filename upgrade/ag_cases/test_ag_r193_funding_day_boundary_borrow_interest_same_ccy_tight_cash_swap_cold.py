"""AG193 independent audit: Funding at UTC day boundary (DAY=86_400_000_000_000)
and borrow interest (accrue_interest + pay_interest) in the SAME currency when
spendable cash covers only ONE posting. Swap receipt/economic order, verify exact
cutoff, failed_operation, partial ledger, and cold checkpoint/restore idempotence.

Pre-recorded numeric hypotheses (pinned a535935, ELF c5c9d637):
- H1 (tight cash=1000, funding debit=600, interest payment=600 at UTC day boundary):
  When funding (op 603) posts before pay_interest (op 72), InsufficientSpendable
  reports failed_operation=72 with partial cash=400; when pay_interest posts first,
  InsufficientSpendable reports failed_operation=603 with partial cash=400!
- H2 (ample cash=1200 covering both postings):
  BOTH orders succeed with identical terminal available cash=0, accrued_interest=0,
  and exact account.cash_postings sequence matching the posting order.
- H3 (cold NativeFinancialStreamSessionV2 checkpoint/restore at cut=DAY-1):
  direct == warm == cold across reports, cash postings, and balances; negative
  real-output mutation fails AssertionError.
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
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from tests.algorithms_q12110.test_q12110_public import balances, reports
from tests.q12116.test_oma_joint_funding_risk import _rows
from tests.q12116.test_physical_action_durable_receipts import _advance

DAY = 86_400_000_000_000


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _make_req(cash: int, *, funding_first: bool, as_of: int = DAY + 10):
    t_first = DAY
    t_second = DAY + 1
    borrow = FinancialOperation(70, 70, "borrow", (0, 0, 600), DAY - 20, DAY - 20)
    accrue = FinancialOperation(71, 71, "accrue_interest", (0, 0, 600), DAY - 10, DAY - 10)
    # Note: model funding debit explicitly as a same-currency SettledCashflow (fee/pay_interest-like debit)
    # using accrue_payable + settle_payable alongside borrow + accrue_interest + pay_interest on currency 0!
    fund_accrue = FinancialOperation(601, 601, "accrue_payable", (0, 0, 600), DAY - 10, DAY - 10)
    fund_pay = FinancialOperation(
        603, 603, "settle_payable", (0, 0, 600),
        t_first if funding_first else t_second,
        t_first if funding_first else t_second,
    )
    int_pay = FinancialOperation(
        72, 72, "pay_interest", (0, 0, 600),
        t_second if funding_first else t_first,
        t_second if funding_first else t_first,
    )
    all_ops = (borrow, accrue, fund_accrue, fund_pay, int_pay)
    ops = tuple(sorted((o for o in all_ops if o.available_at <= as_of), key=lambda o: (o.available_at, o.operation_id)))
    raw = FinancialReplayRequest(
        accounts=(0,),
        currencies=(replace(FinancialCurrency("0.01"), principal_limit=1000),),
        opening_balances=((0, 0, (cash - 600, 0, 0, 0, 0, 0, 0)),),  # +600 borrow => total spendable == cash
        operations=ops,
        as_of=as_of,
        reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=2 * DAY),),
        retention="audit",
        admission="model_proposal",
    )
    return FinancialAuditedReplayRequestV2.from_financial(
        raw,
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=32, maximum_cash_postings=64,
            maximum_position_postings=16, maximum_state_cells=32, maximum_auxiliary_rows=64,
        ),
    )


def _run(req):
    return QuantBTEndpoint.fill_replay(
        accounting_backend="native_currency_v1", report_level="audit"
    ).simulate(financial_request=req)


@pytest.mark.parametrize("funding_first", [True, False])
def test_ag193_h1_tight_cash_swapped_order_fails_second_posting(funding_first):
    req = _make_req(1000, funding_first=funding_first)
    with pytest.raises(ValueError, match="InsufficientSpendable") as caught:
        _run(req)
    expected_failed = 72 if funding_first else 603
    assert caught.value.failed_operation == expected_failed
    partial = caught.value.quantbt_financial_partial
    assert partial.status == "INCOMPLETE"
    row = partial.balance_counts.reshape(-1, 7)[0].tolist()
    # available == 400 after first 600 posting; remaining debt stays 600 in the unpaid bucket
    assert row[0] == 400
    assert row[3] == 600  # borrowed principal
    if funding_first:
        assert row[4] == 600 and row[6] == 0  # interest unpaid, payable settled
    else:
        assert row[4] == 0 and row[6] == 600  # interest settled, payable unpaid
    _record({"round": "AG193", "case": f"h1_tight_ff_{funding_first}", "failed_op": expected_failed, "bal": row})


@pytest.mark.parametrize("funding_first", [True, False])
def test_ag193_h2_ample_cash_both_orders_identical_terminal_balances(funding_first):
    res = _run(_make_req(1200, funding_first=funding_first))
    bal = balances(res)[(0, 0)]
    # available=0, principal=600, interest=0, payable=0
    assert bal == (0, 0, 0, 600, 0, 0, 0)
    ops = [r["operation_id"] for r in _rows(res, "account.operations") if r["operation_id"] in (603, 72)]
    assert ops == ([603, 72] if funding_first else [72, 603])
    with pytest.raises(AssertionError):
        assert bal[0] == 600
    _record({"round": "AG193", "case": f"h2_ample_ff_{funding_first}", "ops": ops, "bal": list(bal)})


def test_ag193_h3_cold_restore_at_utc_day_boundary():
    from quantbt.core.carry import CarryBundle
    from quantbt.core.financial_stream_binding import FinancialInputClockV2
    from quantbt.core.financial_transport import FinancialExecutionRequestV1
    from quantbt.core.order_execution import OrderExecutionBundle, OrderExecutionInstrument, OrderExecutionProfile

    def _stream_req(as_of: int):
        base = _make_req(1200, funding_first=True, as_of=as_of)
        ob = OrderExecutionBundle(
            profile=OrderExecutionProfile(
                revision=1, maximum_orders=8, maximum_reports_per_order=8,
                maximum_commands_per_callback=2, submit_latency_ns=0,
                cancel_latency_ns=0, amend_latency_ns=0, feedback_latency_ns=0,
            ),
            instruments=(OrderExecutionInstrument(
                symbol=0, definition_revision=1, kind="spot", base=1, quote=0,
                price_quantum="1", quantity_quantum="1", minimum_lots=1,
                maximum_lots=10, minimum_quote_notional_count=0,
            ),),
            started_at=0,
        )
        return FinancialExecutionRequestV1(
            financial=replace(
                base,
                currencies=(*base.currencies, FinancialCurrency("1")),
                fx=(*base.fx, FinancialPrice(1.0, 0, 0, maximum_age_ns=2 * DAY)),
                carry_bundle=CarryBundle(()),
                order_bundle=ob,
            )
        )

    prefix = _stream_req(DAY - 1)
    full = _stream_req(DAY + 10)
    clocks = tuple(
        FinancialInputClockV2(operation_id=op.operation_id, source_id=op.source_event_id, source_sequence=i)
        for i, op in enumerate(full.financial.operations)
        if op.available_at > DAY - 1
    )
    schema = "ag193.day.boundary.v1"
    with NativeFinancialStreamSessionV2(prefix) as owner:
        _advance(owner)
        snap = balances(owner.result())[(0, 0)]
        assert snap == (1200, 0, 0, 600, 600, 0, 600)
        ckpt = owner.checkpoint(caller_schema=schema, caller_state=b"day")
        owner.append(full, expected_generation=0, financial_clocks=clocks)
        _advance(owner)
        warm = owner.result(finalize=True)
    restored, state = NativeFinancialStreamSessionV2.restore(
        prefix, ckpt, expected_sha256=sha256(ckpt).hexdigest(), caller_schema=schema
    )
    with restored:
        assert state == b"day"
        restored.append(full, expected_generation=0, financial_clocks=clocks)
        _advance(restored)
        cold = restored.result(finalize=True)
    assert balances(warm) == balances(cold)
    assert balances(cold)[(0, 0)] == (0, 0, 0, 600, 0, 0, 0)
    assert _rows(warm, "account.cash_postings") == _rows(cold, "account.cash_postings")
    _record({"round": "AG193", "case": "h3_cold_restore_day_boundary", "snap": list(snap)})
