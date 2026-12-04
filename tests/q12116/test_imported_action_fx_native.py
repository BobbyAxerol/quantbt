"""Verify FX authority across an imported native position lifetime."""

from dataclasses import replace

import pytest

from quantbt import FinancialActionPlanV2, FinancialActionScopeV1, QuantBTEndpoint
from quantbt.core.financial_action_fx import FX_KEY
from quantbt.core.financial_audit import FinancialAuditPlanV1, FinancialAuditedReplayRequestV2
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialInstrument, FinancialOperation, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.outcome_source import OutcomeInvalid, OutcomeUnavailable


def request(opening, closing, operations, *, imported=False):
    fx = tuple(FinancialPrice(rate, opening, opening, maximum_age_ns=100) for rate in (1., 2.))
    component = FinancialReplayRequest(accounts=(0,),
        currencies=(FinancialCurrency("1"), FinancialCurrency("1")),
        instruments=(FinancialInstrument(1, "1"),), operations=operations,
        opening_balances=((0, 0, (100, 0, 0, 0, 0, 0, 0)), (0, 1, (10, 0, 0, 0, 0, 0, 0))),
        opening_positions=((0, 0, 1, 100., 0),) if imported else (), as_of=closing,
        reporting_currency=0, fx=fx, marks=(FinancialPrice(100., opening, opening, maximum_age_ns=100),),
        retention="audit")
    plan = FinancialAuditPlanV1(opening_at=opening, maximum_operations=16,
        maximum_cash_postings=64, maximum_position_postings=16, maximum_state_cells=128,
        maximum_auxiliary_rows=512)
    return FinancialAuditedReplayRequestV2.from_financial(component, audit_plan=plan)


def test_complete_imported_fx_history_requires_original_sources_for_both_segments():
    enter = FinancialOperation(1, 1, "position_fill", (0, 0, 1), 1, 1,
        price="100", definition_revision=1)
    leave = FinancialOperation(2, 2, "position_fill", (0, 0, -1), 11, 11,
        price="110", definition_revision=1)
    convert = FinancialOperation(3, 3, "spot_fill", (0, 1, 0, -20), 12, 12,
        price="2", definition_revision=1)
    root = request(0, 10, (enter,))
    suffix = request(10, 15, (leave, convert), imported=True)
    plan = FinancialActionPlanV2(actions=(FinancialActionScopeV1(action_id="owned", accounts=(0,)),),
        reporting_currency=0)
    endpoint = QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1")
    prior = endpoint.simulate(financial_request=root, outcome_plan=plan)
    current = endpoint.simulate(financial_request=suffix, outcome_plan=plan)

    with pytest.raises(OutcomeUnavailable, match="foreign opening capital"):
        current.with_action_history(prior)
    with pytest.raises(OutcomeUnavailable, match="imported opening positions"):
        current.with_action_fx_basis(suffix)

    history = current.with_action_history(prior.with_action_fx_basis(root))
    unresolved = history.closed_outcomes()["closed_action"]
    assert unresolved["status"] == "unavailable"
    final = history.with_action_fx_basis(suffix)
    actual = final.closed_outcomes()["closed_action"]
    values = {row["metric_id"].rsplit(".", 1)[-1]: row["value"] for row in actual["metrics"]}
    assert actual["status"] == "available"
    assert (values["closed_count"], values["net_pnl"], values["win_rate"]) == (1, 20, 1)

    mismatched = replace(prior, metadata={**prior.metadata, FX_KEY: final.metadata[FX_KEY]})
    with pytest.raises(OutcomeInvalid, match="FX prefix differs from the actual imported native lifetime"):
        current.with_action_history(mismatched)
