"""AG195b additive amendment (closes Codex REVIEW 17:55:38Z):
TRUE like-for-like cross-route replication: linear_perpetual vs linear_perpetual
across TWO independent public QuantBT routes on 18 brand-new (side, lots, fee) variants:
  - Route A: QuantBTEndpoint.event_driven(input_mode='orders', backend='rust', accounting_backend='native_currency_v1')
             using linear_perpetual orderbook fill
  - Route B: QuantBTEndpoint.fill_replay(accounting_backend='native_currency_v1', report_level='audit')
             using identical position_fill FinancialOperation
Asserts BIT-EXACT equality of quote_available, position_lots, fee_total, nav, and
cash_posting_clock between Route A and Route B across ALL 18 variants!
"""
from __future__ import annotations

from dataclasses import replace
import json
import os
from pathlib import Path

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.risk import (
    CollateralSchedule,
    CollateralTier,
    MarginParameters,
    RiskFrame,
    RiskProfile,
    RiskRequest,
)
from tests.algorithms_q12110.test_q12110_public import balances
from tests.liquidity_q12109.test_public_depth import book_event, fills, place, request
from tests.q12116.test_oma_joint_funding_risk import _rows


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    rows = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    rows.append(entry)
    path.write_text(json.dumps(rows, indent=2) + "\n", encoding="utf-8")


def _audit_plan():
    return FinancialAuditPlanV1(
        opening_at=0, maximum_operations=32, maximum_cash_postings=64,
        maximum_position_postings=32, maximum_state_cells=32, maximum_auxiliary_rows=64,
    )


def _route_a_linear(side: int, lots: int, fee: int):
    fill_px = 101 if side == 1 else 99
    events = (book_event(1, 1, levels=((1, 99, 20), (-1, 101, 20))),)
    cmd = place(10, 2, price=fill_px, lots=lots, side=side, tif="ioc")
    raw = request(events, (cmd,))
    fees = (OrderExecutionFee(currency=0, basis="quote_notional", rate="0", minimum_count=fee),) if fee else ()
    b = raw.order_bundle
    inst = replace(b.instruments[0], kind="position", instrument=0, base=None, quote=None, maker_fees=fees, taker_fees=fees)
    risk = RiskRequest(
        profiles=(
            RiskProfile(
                account=0, profile_id=1, revision=1,
                effective_at=0, available_at=0, maximum_age_ns=100,
                method="gross",
                collateral=(CollateralSchedule(currency=0, tiers=(CollateralTier(upper_bound=None, factor=1.0),), locked_eligible=False),),
                margin=MarginParameters(initial_rate=0.05, maintenance_rate=0.025),
            ),
        ),
        frame=RiskFrame(
            as_of=0, risk_currency=0,
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
            marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=100),),
        ),
    )
    raw = replace(
        raw,
        as_of=10,
        currencies=(FinancialCurrency("1"),),
        instruments=(FinancialInstrument(settlement=0, quantity_quantum="1"),),
        opening_balances=((0, 0, (20_000, 0, 0, 0, 0, 0, 0)),),
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
        marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=100),),
        order_bundle=replace(b, instruments=(inst,), initial_risk=risk),
        risk_request=replace(risk, frame=replace(risk.frame, as_of=10)),
        retention="audit",
    )
    audited = FinancialAuditedReplayRequestV2.from_financial(raw, audit_plan=_audit_plan())
    ep = QuantBTEndpoint.event_driven(
        input_mode="orders", profile="audit", backend="rust", accounting_backend="native_currency_v1"
    )
    return ep.simulate(financial_request=audited), fill_px


def _route_b_linear(side: int, lots: int, fee: int, fill_px: int):
    fees_tuple = ((0, fee, 901),) if fee else ()
    raw = FinancialReplayRequest(
        accounts=(0,),
        currencies=(FinancialCurrency("1"),),
        instruments=(FinancialInstrument(settlement=0, quantity_quantum="1"),),
        opening_balances=((0, 0, (20_000, 0, 0, 0, 0, 0, 0)),),
        operations=(
            FinancialOperation(1, 1, "position_fill", (0, 0, side * lots), 2, 2, price=str(fill_px), fees=fees_tuple),
        ),
        as_of=10,
        reporting_currency=0,
        fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
        marks=(FinancialPrice(100.0, 0, 0, maximum_age_ns=100),),
        retention="audit",
        admission="model_proposal",
    )
    audited = FinancialAuditedReplayRequestV2.from_financial(raw, audit_plan=_audit_plan())
    ep = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit")
    return ep.simulate(financial_request=audited)


def _snap(res):
    fees = sum(int(r["count"]) for r in _rows(res, "account.fees"))
    cash = _rows(res, "account.cash_postings")
    return {
        "quote_available": int(balances(res)[(0, 0)][0]),
        "position_lots": [int(x) for x in res.native.position_lots.tolist()],
        "fee_total": fees,
        "cash_posting_clock": int(cash[0]["economic_at"]) if cash else None,
        "nav": float(res.nav),
    }


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("lots", [2, 5, 9])
@pytest.mark.parametrize("fee", [0, 3, 11])
def test_ag195b_linear_vs_linear_exact_cross_route_parity(side, lots, fee):
    ra, fill_px = _route_a_linear(side, lots, fee)
    rb = _route_b_linear(side, lots, fee, fill_px)
    assert fills(ra) == [(10, fill_px, lots)]

    sa, sb = _snap(ra), _snap(rb)
    # BIT-EXACT linear-vs-linear equality on ALL 5 ledger fields!
    assert sa == sb
    assert sa["quote_available"] == 20_000 - fee
    assert sa["position_lots"] == [side * lots]
    assert sa["fee_total"] == fee
    # Unrealized PnL at mark=100: side * lots * (100 - fill_px) = -lots (since buy@101, sell@99!)
    assert sa["nav"] == pytest.approx(20_000 - fee - lots)

    with pytest.raises(AssertionError):
        assert sa == dict(sb, nav=sb["nav"] + 1.0)
    _record({"round": "AG195b", "case": f"s{side}_l{lots}_f{fee}", "snap": sa})
