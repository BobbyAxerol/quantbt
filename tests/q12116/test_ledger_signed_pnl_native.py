"""Reconcile signed outcome sums with actual native account postings."""

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1


@pytest.mark.parametrize("scope", [{}, {"start_ns": 2, "end_ns": 6}], ids=["full", "carry-in"])
def test_closed_episode_net_matches_native_available_cents(scope):
    lots = 1_000_000
    fills = ((lots, "2"), (-lots, "1002"), (1, "2"), (-1, "2.01"),
             (lots, "1002"), (-lots, "2"))
    operations = tuple(FinancialOperation(index, index, "position_fill", (0, 0, quantity),
                                          index, index, price=price)
                       for index, (quantity, price) in enumerate(fills, 1))
    opening_cents = 1600
    request = FinancialReplayRequest(
        accounts=(0,), currencies=(FinancialCurrency("0.01"),),
        instruments=(FinancialInstrument(0, "1"),), operations=operations,
        as_of=20, reporting_currency=0, retention="audit",
        fx=(FinancialPrice(1., 0, 0, maximum_age_ns=100),),
        marks=(FinancialPrice(2., 0, 0, maximum_age_ns=100),),
        opening_balances=((0, 0, (opening_cents, 0, 0, 0, 0, 0, 0)),),
    )
    audit = FinancialAuditPlanV1(
        opening_at=0, maximum_operations=96, maximum_cash_postings=256,
        maximum_position_postings=64, maximum_state_cells=128, maximum_auxiliary_rows=4096,
    )
    audited = FinancialAuditedReplayRequestV2.from_financial(request, audit_plan=audit)
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1")
    result = endpoint.simulate(financial_request=FinancialExecutionRequestV1(financial=audited))

    # Three position episodes realize +1,000,000,000, +.01 and -1,000,000,000.
    # The scoped report starts after the first entry and still includes its close.
    terminal = result.financial_audit_page("account.terminal_balances", 0)["rows"]
    assert len(terminal) == 1 and terminal[0]["available"] == opening_cents + 1
    report = result.closed_outcomes(**scope)
    assert report["status"] == "available", report["reason"]
    metrics = {item["metric_id"].split(".")[-1]: item["value"] for item in report["metrics"]}
    assert metrics["closed_count"] == 3
    assert metrics["win_rate"] == 2 / 3
    assert metrics["net_pnl"] == .01
    assert metrics["avg_pnl"] == .01 / 3
    assert report["provenance"]["population_net_sum"] == .01
    assert report["provenance"]["leg_net_sum"] == .01
