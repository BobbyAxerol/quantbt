"""Hand oracles and independent populations on the opt-in Quick risk route."""

from dataclasses import replace
from math import sqrt

import pytest

from quantbt.diagnostics import (
    AccessPolicy, InMemoryEvidenceSource, QuantBTDiagnostics, QuickDossier, RegimeConditionalRiskV1,
    campaign_concentration_witness, review_regime_campaign_concentration,
)
from quantbt.metrics.report_contracts import ReportingContractV1, ReportingCoverageV1
from quantbt.metrics.reporting.ledger_inputs import ActionRoster, LedgerObservations, RecordedOutcome
from tests.apf_q12113.fixtures import bundle, manifest, plan
from tests.diagnostics.test_quick_preflight import HOUR, inputs, state


DAY = 24 * HOUR


def continuous(returns, labels=True):
    path = [100.]
    for value in returns:
        path.append(path[-1] * (1. + value))
    end = len(returns) * DAY
    evidence = bundle(path, times=tuple(i * DAY for i in range(len(path))),
                      meta=manifest(end=end, evidence_role="IS"))
    states = (state(-24, 0, label="A", expires=96),
              state(72, 96, label="B", revision="b", expires=192)) if labels else ()
    options = inputs(evidence, states, apf=plan(asof_ns=end, frequency_ns=DAY, allowed_roles=("IS",)),
                     outputs=("STATE_NET_PNL", "CONDITIONAL_RISK"))
    return QuantBTDiagnostics(InMemoryEvidenceSource((evidence,))), options


def test_conditional_owner_ratios_tail_mix_and_order(tmp_path):
    values = (.5, -.25, -.25, .25, 0., .25, .125, .125, .125, .125)
    service, options = continuous(values)
    assert service.preflight_quick(**options).data["outputs"][-1]["reason"] == "EXPLICIT_CONDITIONAL_RISK_PLAN_REQUIRED"
    recipe = RegimeConditionalRiskV1(2, .625, mixture=(("A", .4), ("B", .4), ("UNKNOWN", .2)),
                                     chronology_order=(0, 1, 3, 2, 4, 5, 6, 7, 8, 9))
    request = options | dict(conditional_plan=recipe)
    view = service.analyze_quick(**request).data["conditional_risk"]
    a, b, unknown = view["states"]
    assert [row["label"] for row in view["states"]] == ["A", "B", "UNKNOWN"]
    metrics = a["ratios"]
    assert metrics["sharpe"]["value"] == pytest.approx(.0625 / sqrt(.10546875))
    assert metrics["sortino"]["value"] == pytest.approx(.0625 / sqrt(.125 / 4))
    assert metrics["omega"]["value"] == metrics["profit_factor"]["value"] == 1.5
    assert a["loss_es"]["value"] == pytest.approx(.25)
    assert dict(a["loss_es"]["components"])["tail_atoms"] == 2
    assert a["daily_pnl_pf"]["value"] != metrics["profit_factor"]["value"]
    assert b["ratios"]["profit_factor"]["status"] == "no_loss"
    assert unknown["ratios"]["sharpe"]["reason"] == "ZERO_VARIANCE"
    assert a["campaign_pf"]["reason"] == "OWNER_CAMPAIGN_ENTRY_COHORT_REQUIRED"

    compare = view["composition"]
    assert compare["occupancy"] == {"A": .4, "B": .4, "UNKNOWN": .2}
    assert compare["scenario"]["mean"] == pytest.approx(.1)
    assert compare["scenario"]["population_variance"] == pytest.approx(sum((r - .1) ** 2 for r in values) / 10)
    assert compare["scenario"]["drawdown_reason"] == "ORDERED_PATH_REQUIRED"
    ordered = view["ordered_control"]
    assert ordered["observed_order"]["max_drawdown"] == pytest.approx(.4375)
    assert ordered["counterfactual_order"]["max_drawdown"] == pytest.approx(.296875)
    assert ordered["observed_order"]["path_id"] != ordered["counterfactual_order"]["path_id"]
    dossier = service.quick_dossier(**request)
    out = tmp_path / "quick"
    dossier.export(out)
    assert QuickDossier.read_export(out).data["analysis"]["conditional_risk"] == view
    assert service.work["financial_replays"] == 0

    blocked = replace(recipe, mixture=(("A", .5), ("B", .5)))
    result = service.analyze_quick(**(options | dict(conditional_plan=blocked))).data["conditional_risk"]
    assert result["composition"]["scenario"]["reason"] == "EXPLICIT_UNKNOWN_SCENARIO_WEIGHT_REQUIRED"


def test_short_and_all_loss_populations_are_disclosed():
    service, options = continuous((-.125, -.25, -.125), labels=False)
    recipe = RegimeConditionalRiskV1(4, .5)
    view = service.analyze_quick(**(options | dict(conditional_plan=recipe))).data["conditional_risk"]
    row = view["states"][0]
    assert row["ratios"]["sharpe"]["status"] == "insufficient"
    assert row["loss_es"]["reason"] == "CONDITIONAL_SUPPORT_BELOW_MINIMUM"
    assert view["monetary_concentration"]["positive"]["reason"] == "NO_POSITIVE_PNL"
    assert view["monetary_concentration"]["negative"]["shares"] == {"UNKNOWN": 1.}


def test_campaign_cohorts_reuse_authoritative_net_and_retain_unfinished():
    cash = (("gain-a", "A", 100., 4), ("loss-a", "A", -90., 5),
            ("gain-b", "B", 20., 6), ("pending-b", "B", -5., None))
    rows = tuple(RecordedOutcome(trade_id=key, action_id=key, symbol="A", side="long", currency="USD",
                                 opened_at_ns=1, closed_at_ns=stamp, close_sequence=i, net_pnl=amount)
                 for i, (key, _, amount, stamp) in enumerate(cash))
    coverage = ReportingCoverageV1(result_identity="owner-fixture", profile="executed", producer="oracle",
                                   ledger="complete", retained_rows=len(rows), dropped_rows=0)
    rosters = tuple(ActionRoster(action_id=row.action_id, outcome_ids=(row.trade_id,), shared_net_adjustment=0.,
                                 allocation_witness="exact owner") for row in rows)
    ledger = LedgerObservations(records=rows, coverage=coverage, matching="recorded_lot", rosters=rosters,
                                valuation_time_ns=8)
    contract = ReportingContractV1(scope="full", unit="closed_action", matching="recorded_lot",
        grouping="authoritative_action_id", ledger_scope="closed_in_scope_lifetime", currency="USD",
        baseline_equity=100., baseline_time_ns=0, scope_end_ns=8, equity_clock="recorded_event",
        sampling="observed_bar", annual_periods=1.)
    entry = tuple((key, label) for key, label, _, _ in cash)
    witness = campaign_concentration_witness(ledger, contract, entry_states=entry, role="development", ready_ns=8)
    access = AccessPolicy("campaigns", ("development",), (witness.manifest_id,), 8, "diagnostic")
    request = dict(ledger=ledger, contract=contract, witness=witness, access=access)
    result = review_regime_campaign_concentration(**request, entry_states=entry).data
    assert result["positive"]["shares"]["B"] == pytest.approx(1/6)
    assert result["negative"]["shares"] == {"A": 1., "B": 0.}
    assert result["states"][0]["profit_factor"]["value"] == pytest.approx(100/90)
    assert result["states"][1]["unfinished_count"] == 1
    with pytest.raises(PermissionError, match="cohorts"):
        review_regime_campaign_concentration(**request, entry_states=entry[:-1])
