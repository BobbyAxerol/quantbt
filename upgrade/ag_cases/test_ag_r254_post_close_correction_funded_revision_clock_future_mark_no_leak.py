"""AG254 independent audit: Post-close funding correction & actual-clock
attribution (FinancialFundedRevisionSourceV2) verifying gross, fees, funding,
net_pnl, membership clock policy, closed_outcomes eligibility, future mark
mutation no-leak on fill_replay, and OutcomeInvalid/OutcomeUnavailable guards.

Tags: H1 [ENGINE], H2 [ENGINE], H3 [GUARD].
Seed: 20261254.
Route: tests.q12116.test_financial_actual_clock +
       QuantBTEndpoint.fill_replay (native_currency_v1).
"""
from __future__ import annotations

from dataclasses import replace
from decimal import Decimal as D
import json
import os
from pathlib import Path
from types import MappingProxyType

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.carry import CarryBundle, CarryEvent
from quantbt.core.financial_actual_clock import METADATA_KEY
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_funded_revision_clock import (
    FinancialFundedRevisionSourceV2,
    validate_funded_revision_v2,
)
from quantbt.core.financial_outcome_source import build_financial_outcome_source
from quantbt.core.financial_outcomes import produce_financial_outcomes
from quantbt.core.financial_replay import (
    FinancialCurrency,
    FinancialInstrument,
    FinancialOperation,
    FinancialPrice,
    FinancialReplayRequest,
)
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable
from tests.algorithms_q12110.test_q12110_public import balances
from tests.q12116.test_financial_actual_clock import with_clock

SEED = 20261254


def _record(entry: dict) -> None:
    p = os.environ.get("AG_WORKLOAD_RECEIPT_PATH")
    if not p:
        return
    path = Path(p)
    out = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    out.append(entry)
    path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")


def test_ag254_h1_funded_revision_v2_actual_clock_net_pnl_and_eligibility():
    result, _ = with_clock()
    source = build_financial_outcome_source(result)
    assert type(source) is FinancialFundedRevisionSourceV2
    recorded, audit = validate_funded_revision_v2(result, source)
    assert recorded.projection.gross_count == 1600
    assert recorded.projection.fee_count == 12
    assert recorded.funding.funding_count == -17
    assert recorded.funding.unallocated_count == 0
    assert recorded.projection.net_count == 1588
    assert recorded.terminal_available_count - recorded.opening_available_count == 1571
    assert audit["funding_membership"] == "ACTUAL_DISPATCH_OBSERVED_OPENING_OPERATION_RIGHTS"
    outcomes = produce_financial_outcomes(result, source)
    assert outcomes.ledger.records[0].net_pnl == pytest.approx(15.71)
    assert result.closed_outcomes()["status"] == "available"
    assert result.closed_outcomes(start_ns=11, end_ns=100)["status"] == "available"
    _record({
        "round": "AG254",
        "tag": "ENGINE",
        "gross": int(recorded.projection.gross_count),
        "fee": int(recorded.projection.fee_count),
        "funding": int(recorded.funding.funding_count),
        "net_pnl": float(outcomes.ledger.records[0].net_pnl),
    })


@pytest.mark.parametrize("as_of,exp_fund,exp_cash", [
    (15, -4, 1002),  # 1000 + 8 (realized) - 1 (fee1) - 1 (fee2) - 4 (fund) = 1002
    (20, -10, 996),  # 1000 + 8 (realized) - 1 (fee1) - 1 (fee2) - 10 (revised fund) = 996
])
@pytest.mark.parametrize("future_mark", [105.0, 200.0])
def test_ag254_h2_post_close_correction_future_mark_no_leak(as_of: int, exp_fund: int, exp_cash: int, future_mark: float):
    # Open +4@100 (t=2, fee=1), close -4@102 (t=8, fee=1, realized=+8),
    # funding bill (t=10, -4), post-close correction (t=18, revised -10),
    # and future mark at t=25 (105 vs 200) ALL inside ONE CarryBundle!
    # Future correction (t=18) & future mark (t=25) must NOT leak into earlier cutoffs!
    ops = (
        FinancialOperation(1, 1, "position_fill", (0, 0, 4), 2, 2, price="100", fees=((0, 1, 901),)),
        FinancialOperation(2, 2, "position_fill", (0, 0, -4), 8, 8, price="102", fees=((0, 1, 902),)),
    )
    events = (
        CarryEvent(101, "funding_entitlement", (0, 0, 4), 5, 5, 501, 0, reference="100", causes=(1,)),
        CarryEvent(102, "funding_payment", (101,), 10, 10, 501, 1, rate="0.01", causes=(101,)),
        CarryEvent(105, "funding_correction", (102,), 18, 18, 501, 2, rate="0.025", revision=1, causes=(102,)),
        CarryEvent(701, "mark", (0, 1000), 25, 25, 700, 1, reference=str(future_mark), revision=2),
    )
    marks = (FinancialPrice(100.0, 0, 0, maximum_age_ns=1000),)

    req = FinancialAuditedReplayRequestV2.from_financial(
        FinancialReplayRequest(
            accounts=(0,),
            currencies=(FinancialCurrency("1"),),
            instruments=(FinancialInstrument(0, "1"),),
            opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
            fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=1000),),
            marks=marks,
            operations=ops,
            carry_bundle=CarryBundle(events),
            as_of=as_of,
            reporting_currency=0,
            retention="audit",
            admission="model_proposal",
        ),
        audit_plan=FinancialAuditPlanV1(
            opening_at=0, maximum_operations=64, maximum_cash_postings=128,
            maximum_position_postings=64, maximum_state_cells=128, maximum_auxiliary_rows=256,
        ),
    )
    res = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1", report_level="audit").simulate(financial_request=req)
    fund_rows = res.financial_audit_page("carry.funding_payments", 0)["rows"]
    fee_rows = res.financial_audit_page("account.fees", 0)["rows"]
    pos_rows = res.financial_audit_page("account.position_postings", 0)["rows"]
    ops_by_id = {
        int(r["operation_id"]): D(str(r["price"]))
        for r in res.financial_audit_page("account.operations", 0)["rows"]
        if r["parent_row"] is None and r.get("price") is not None
    }
    turnover = sum(abs(int(r["after_lots"]) - int(r["before_lots"])) * ops_by_id[int(r["operation_id"])] for r in pos_rows)
    assert int(fund_rows[0]["amount"]) == exp_fund
    assert [(int(r["currency"]), int(r["count"])) for r in fee_rows] == [(0, 1), (0, 1)]
    assert int(turnover) == 808  # 4*100 + 4*102
    assert int(balances(res)[(0, 0)][0]) == exp_cash
    assert float(res.nav) == float(exp_cash)
    _record({"round": "AG254", "tag": "ENGINE", "as_of": as_of, "future_mark": future_mark, "cash": exp_cash})


def test_ag254_h3_guards_outcome_invalid_and_unavailable():
    result, _ = with_clock()
    bad = replace(result, metadata=MappingProxyType({**result.metadata, METADATA_KEY: object()}))
    with pytest.raises(OutcomeInvalid, match="typed"):
        build_financial_outcome_source(bad)
    with pytest.raises(OutcomeUnavailable):
        build_financial_outcome_source(result, maximum_rows=1)
    _record({"round": "AG254", "tag": "GUARD", "checks": ["OutcomeInvalid", "OutcomeUnavailable"]})
