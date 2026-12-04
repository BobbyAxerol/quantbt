"""Check an inclusive closed-outcome interval across actual native owners."""

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.financial_transport import FinancialExecutionRequestV1


def replay(endpoint, opening, cutoff, cash, fills, *, opening_positions=()):
    operations = tuple(
        FinancialOperation(change_at, change_at, "position_fill", (0, 0, lots),
                           change_at, change_at, price=price)
        for change_at, lots, price in fills
    )
    original = FinancialReplayRequest(
        accounts=(0,), currencies=(FinancialCurrency("1"),),
        instruments=(FinancialInstrument(0, "1"),), operations=operations,
        as_of=cutoff, reporting_currency=0, retention="audit",
        fx=(FinancialPrice(1., opening, opening, maximum_age_ns=100),),
        marks=(FinancialPrice(100., opening, opening, maximum_age_ns=100),),
        opening_balances=((0, 0, (cash, 0, 0, 0, 0, 0, 0)),),
        opening_positions=opening_positions,
    )
    audit = FinancialAuditPlanV1(
        opening_at=opening, maximum_operations=16, maximum_cash_postings=64,
        maximum_position_postings=16, maximum_state_cells=128, maximum_auxiliary_rows=512,
    )
    audited = FinancialAuditedReplayRequestV2.from_financial(original, audit_plan=audit)
    return endpoint.simulate(financial_request=FinancialExecutionRequestV1(financial=audited))


@pytest.mark.parametrize(
    "start,baseline,count,net", [(None, 1000, 2, 0), (1, 1000, 2, 0),
                                (2, 1000, 2, 0), (3, 1010, 1, -10)],
    ids=["current-scope", "before-import", "at-import", "after-import"],
)
def test_inclusive_close_at_import_uses_cash_before_start(start, baseline, count, net):
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1")
    prefix = replay(endpoint, 0, 2, 1000, ((1, 1, "100"), (2, -1, "110")))
    suffix = replay(endpoint, 2, 5, 1010, ((3, 1, "100"), (4, -1, "90")),
                    opening_positions=((0, 0, 0, 0., 10),))
    assert prefix.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"] == 1010
    assert suffix.financial_audit_page("account.terminal_balances", 0)["rows"][0]["available"] == 1000
    history = suffix.with_outcome_history(prefix)

    report = history.closed_outcomes() if start is None else history.closed_outcomes(start_ns=start, end_ns=5)
    assert report["status"] == "available", report["reason"]
    metrics = {row["metric_id"].split(".")[-1]: row["value"] for row in report["metrics"]}
    assert (metrics["closed_count"], metrics["net_pnl"]) == (count, net)
    assert report["contract"]["baseline_equity"] == baseline


def test_requested_interval_has_own_baseline_when_default_baseline_is_zero():
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1")
    prefix = replay(endpoint, 0, 4, 100, ((1, 1, "200"), (2, -1, "100"),
                                        (3, 1, "100"), (4, -1, "110")))
    suffix = replay(endpoint, 4, 7, 10, ((5, 1, "100"), (6, -1, "101")),
                    opening_positions=((0, 0, 0, 0., -90),))
    history = suffix.with_outcome_history(prefix)
    assert history.closed_outcomes()["status"] == "unavailable"
    earlier = history.closed_outcomes(start_ns=0, end_ns=7)
    later = history.closed_outcomes(start_ns=5, end_ns=7)
    assert earlier["status"] == later["status"] == "available"
    assert earlier["contract"]["baseline_equity"] == 100
    assert later["contract"]["baseline_equity"] == 10
