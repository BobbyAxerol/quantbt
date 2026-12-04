"""NEXT-04 readers over the new modeled package and BAR1M producer fixtures."""

import pytest

from quantbt import QuantBTEndpoint
from quantbt.core.financial_actual_clock import METADATA_KEY
from quantbt.diagnostics.apf import EvidenceError, capture_financial_execution, reconcile_execution
from quantbt.diagnostics.apf.execution_adapters import financial_execution_evidence
from quantbt.diagnostics.quick_native_cash import native_closed_action
from tests.algorithms_q12110.test_q12110_public import fills
from tests.families_q12112.support import family_spec
from tests.families_q12112.test_next02_atomic import atomic_triangle_request
from tests.families_q12112.test_next02_financed import financed_triangle_request
from tests.q12116.test_oma_bar1m_cross_minute_maintenance import (
    ARRIVAL_AT,
    ARRIVAL_EVENT,
    ARRIVAL_ORDER,
    C4,
    DETECTION_AT,
    END,
    cross_minute_case,
    execute,
)
from tests.q12116.test_oma_joint_funding_risk import _rows

from .test_bridge import bindings, event, evidence
from .test_execution_stages import review, stage_fact, stage_source


def deny_execution(*args, **kwargs):
    pytest.fail("retained evidence consumer invoked the execution owner")


@pytest.mark.parametrize(
    "build,profile,amounts,commit_times,nav",
    (
        (atomic_triangle_request, "MODELED_PREFUNDED_ATOMIC",
         {"0": (-10., 2., None), "1": (-20., 3., None), "2": (12., 5., 1.)}, {5}, 998.),
        (financed_triangle_request, "MODELED_FINANCED_SEQUENTIAL",
         {"0": (-100., 2., None), "1": (-12., 2., None), "2": (103., 4., 1.03)}, {4, 6, 8}, 1006.81),
    ),
    ids=("prefunded-atomic", "financed-sequential"),
)
def test_triangle_apf_readback_keeps_unqualified_money_fields_unavailable(
        monkeypatch, build, profile, amounts, commit_times, nav):
    request = build()
    endpoint = QuantBTEndpoint.arbitrage(
        "triangular", family_spec(request, "triangular"),
        input_mode="orders", backend="rust", accounting_backend="native_currency_v1",
        report_level="audit",
    )
    witness = capture_financial_execution(endpoint, request)
    monkeypatch.setattr(QuantBTEndpoint, "simulate", deny_execution)
    options = dict(
        bindings=bindings(
            scope_id="native-triangle-account-0", currency="A", risk_numeraire="A",
            execution_fidelity=profile,
        ),
        source_revisions=[dict(source_id="triangle-order-reports", revision=witness.request_digest,
                               kind="fill", depends_on=[], independent=True)],
        artifact_refs=[f"next02-triangle:{profile}"],
        currency_names=("A", "B", "C"),
    )
    record = financial_execution_evidence(witness, mode="observed_intent_execution", **options)
    data = record.record.data
    projected = {row["instrument_id"]: row for row in data["events"] if row["decision"] == "Filled"}
    assert len(projected) == witness.result.native.order_execution.original_fill_count == 3
    assert {key: (row["quantity"], row["fill_price"], row["fee"])
            for key, row in projected.items()} == amounts
    assert {row["economic_at_ns"] for row in projected.values()} == commit_times
    assert all(row["borrow"] is None for row in data["events"])
    assert data["events"][-1]["nav"] == pytest.approx(nav)
    assert data["observation_status"] == "modeled_control"
    assert data["artifact_refs"][-1] == f"financial_request_sha256:{witness.request_digest}"
    early = reconcile_execution(
        record, record, mode="observed_intent_execution", asof_ns=min(commit_times) - 1,
    ).data
    complete = reconcile_execution(record, record, mode="observed_intent_execution", asof_ns=request.as_of).data
    assert early["blockers"] == ["EVIDENCE_VINTAGE_NOT_AVAILABLE"]
    assert early["observed_events_retained"] < complete["observed_events_retained"]
    assert complete["status"] == "EXPLANATORY_COMPARISON"
    assert complete["financial_fields_complete"] is False
    assert complete["claims"]["financial_reconciliation"] is False
    assert complete["claims"]["actual_venue_parity"] is False
    with pytest.raises(EvidenceError, match="cannot be relabeled recorded-fill accounting"):
        financial_execution_evidence(witness, mode="recorded_fill_accounting", **options)
    with pytest.raises(EvidenceError, match="original audited V4 owned-spot package result required"):
        native_closed_action(witness.result, manifest={}, points=(), reporting=None)


def test_cross_minute_maintenance_readback_preserves_client_cutoff(tmp_path, monkeypatch):
    request, market = cross_minute_case(funded=True)
    result, _ = execute(request, market, "SEALED_BATCH_FEEDBACK")
    monkeypatch.setattr(QuantBTEndpoint, "simulate", deny_execution)

    assert METADATA_KEY in result.metadata, result.metadata.get("financial_actual_clock_status_v2")
    clock = result.metadata[METADATA_KEY]
    clock.validate_native(result.native)
    events = {row["event_id"]: row for row in clock.clock.events()}
    assert events[market.active_maintenance.maintenance.event_id]["economic_at"] == DETECTION_AT
    assert events[ARRIVAL_EVENT]["available_at"] == ARRIVAL_AT
    assert events[market.active_maintenance.maintenance.event_id]["dispatch_ordinal"] < (
        events[ARRIVAL_EVENT]["dispatch_ordinal"]
    )

    reduction, = (row for row in fills(result) if row["order_id"] == ARRIVAL_ORDER)
    assert (reduction["economic_at"], reduction["available_at"], reduction["received_at"]) == (C4, C4, C4 + 25)
    payment, = _rows(result, "carry.funding_payments")
    assert payment["amount"] == -2

    observed = event(
        event_id=str(reduction["report_id"]), instrument_id="linear-0", quantity_unit="lots",
        economic_at_ns=reduction["economic_at"], available_at_ns=reduction["received_at"],
        quantity=reduction["side"] * reduction["fill_delta_lots"], fill_price=reduction["fill_price_ticks"],
        fee=None, funding=None, borrow=None, reward=None, nav=None,
    )
    expected = dict(observed, economic_at_ns=C4, available_at_ns=C4 + 25, quantity=-4, fill_price=66)
    identity = bindings(scope_id="native-bar1m-account-0", currency="1", risk_numeraire="1",
                        execution_fidelity="MODELED_BAR1M")
    expected_path = evidence("observed_intent_execution", events=[expected], available_at_ns=END, bindings=identity)
    observed_path = evidence("observed_record", events=[observed], available_at_ns=END, bindings=identity,
                             artifact_refs=[clock.identity])
    stages = []
    for side, path, fact in (("expected", expected_path, expected), ("observed", observed_path, observed)):
        row = stage_fact("FILL", fact["economic_at_ns"], [fact["quantity"], fact["fill_price"]],
                         side=side, known=fact["available_at_ns"])
        stage = stage_source(path.record.identity, [row], account="native-bar1m-account-0",
                             sizing="four-lot-reduction", cohort="next03-funded-cross-minute", currency="1")
        stages.append(stage | {"watermark_ns": END})
    scope = review(tmp_path, *stages, as_known=C4 + 24, ready=END, end=END)
    comparison = reconcile_execution(
        expected_path, observed_path, mode="observed_intent_execution", asof_ns=END, stage_review=scope,
    ).data
    stage_comparison = comparison["stage_comparison"]
    assert stage_comparison["as_known"]["stage_rows"] == []
    visible, = stage_comparison["restated_diagnostic"]["stage_rows"]
    assert visible["status"] == "MATCH" and visible["observed"]["known_ns"] == C4 + 25
    assert comparison["claims"]["financial_reconciliation"] is False
    with pytest.raises(EvidenceError, match="original audited V4 owned-spot package result required"):
        native_closed_action(result, manifest={}, points=(), reporting=None)
