"""A missing intermediate FX update must leave the original, still valid quote in force."""

from dataclasses import replace

import pytest

from .test_imported_action_transfer_fx_fees import (
    NativeFinancialStreamSessionV2,
    _advance,
    _first_owner,
    _foreign_requests,
    _with_inputs,
)


@pytest.mark.parametrize("cross", [False, True], ids=["isolated", "pooled"])
@pytest.mark.parametrize("future_rate", ["4", "7"])
def test_imported_settlement_uses_opening_fx_without_update(cross, future_rate):
    prior, middle, _, _, plan = _foreign_requests(cross)
    prior = _with_inputs(
        prior, carry_bundle=replace(prior.financial.carry_bundle, events=())
    )
    original = _first_owner(prior, plan).with_action_fx_basis((prior,))
    # Carry the actual last observation (2 @ t0), not the removed 3 @ t20.
    opening = prior.financial.fx[1]
    fx = (middle.financial.fx[0], opening)
    bundle = middle.financial.order_bundle
    risk = bundle.initial_risk
    risk = replace(risk, frame=replace(risk.frame, fx=fx))
    carry = middle.financial.carry_bundle
    (later,) = carry.events
    assert later.economic_at == later.available_at == 24
    middle = _with_inputs(
        middle,
        fx=fx,
        order_bundle=replace(bundle, initial_risk=risk),
        carry_bundle=replace(carry, events=(replace(later, reference=future_rate),)),
    )
    with NativeFinancialStreamSessionV2(
        middle,
        execution_source="recorded_reports",
        outcome_plan=plan,
        imported_action_prefix=original.action_prefix_for_import(),
    ) as owner:
        _advance(owner)
        result = owner.result(finalize=True).with_action_fx_basis((middle,))
    rows = result.closed_outcomes()["closed_action"]["source"]["fx_basis"]["fixings"]
    settlement = [
        row
        for row in rows
        if row["kind"] in ("CURRENT_FEE", "CURRENT_EXTERNAL_CAPITAL")
        and row["operation_id"] == 702
    ]
    assert len(settlement) == 2
    assert {row["kind"]: row["reporting_count"] for row in settlement} == {
        "CURRENT_FEE": 2 * 2,
        "CURRENT_EXTERNAL_CAPITAL": 10 * 2,
    }
    assert all(
        row["fixing_at_ns"] == 22 and row["quote_event_id"] is None
        for row in settlement
    )
