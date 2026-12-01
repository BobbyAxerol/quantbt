"""Exercise the OMA SDK reporting contract against the native account owner."""

from dataclasses import replace

import pytest

from quantbt.core.order_execution import OrderExecutionFee
from tests.packages_q12111.test_package_cash_budget import (
    apply_budgets,
    budget,
    filled_package_lots,
    market_request,
    rejections,
)
from tests.packages_q12111.test_public_packages import balances, opportunity, run


@pytest.mark.parametrize("retention", ("score", "compact", "audit"))
def test_retention_keeps_paid_fees_rejection_and_original_package_population(retention):
    raw = market_request((15_000, 15_000, 10_000), (opportunity(0, 0, 1, 5, 2, 40_000),))
    bundle = raw.order_bundle
    fee = OrderExecutionFee(currency=0, basis="native_per_lot", rate="0", minimum_count=1)
    instrument = replace(bundle.instruments[0], taker_fees=(fee,))
    value = replace(raw, order_bundle=replace(bundle, instruments=(instrument,)), retention=retention)
    # Admission reserves the minimum fee per lot for possible split fills.
    limited = apply_budgets(value, budget(7, 75_000, (1, 2, 3)))
    before_fill = run(replace(limited, as_of=4))
    assert balances(before_fill)[(0, 0)][:2] == (25_000, 75_000)
    assert before_fill.summary()["orders"]["rejected_command_count"] == 1

    result = run(limited)

    # Two buys spend 30,000 and 20,000 quote units, plus one fee each.
    assert balances(result)[(0, 0)][:2] == (49_998, 0)
    assert balances(result)[(0, 1)][:2] == (25_000, 0)
    assert filled_package_lots(result) == {1: 15_000, 2: 0, 3: 10_000}
    summary = result.summary(include_completion=True)
    assert result.native.status == "COMPLETE"
    assert result.nav == pytest.approx(6.2498)
    assert summary["orders"]["original_fill_count"] == 2
    assert summary["orders"]["rejected_command_count"] == 1
    population = summary["completion_v1"]["packages"]
    assert population["status"] == "AVAILABLE"
    assert population["denominator"] == population["observed_entity_count"] == 3
    assert [(row["identity"]["package_id"], row["quantity_complete"])
            for row in population["rows"]] == [(1, True), (2, False), (3, True)]
    if retention == "audit":
        assert summary["orders"]["report_detail_status"] == "AVAILABLE"
        assert rejections(result) == {200_000: "PACKAGE_INTERNAL_CASH_LIMIT"}
        assert result.native.order_execution.report_fee_counts.tolist() == [1, 1]
    else:
        assert summary["orders"]["report_detail_status"] == "OMITTED_BY_RETENTION"
        assert result.native.order_execution.report_fee_counts is None
