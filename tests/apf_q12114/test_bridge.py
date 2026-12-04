from copy import deepcopy
import pytest

from quantbt.diagnostics.apf import ExecutionEvidence, reconcile_execution, replay_request_manifest
from quantbt.diagnostics.apf.bridge import MEASURES
from quantbt.diagnostics.apf.errors import EvidenceError


def bindings(**changes):
    result = dict(alpha_code_digest="a"*64,parameter_digest="b"*64,opening_state_digest="c"*64,
        capital_policy_digest="d"*64,market_snapshot_digest="e"*64,scope_id="public-account",
        risk_numeraire="0",currency="0",execution_fidelity="SYNTHETIC_EXPLICIT_EVENTS")
    result.update(changes)
    return result


def event(**changes):
    result = dict(event_id="f1",instrument_id="perp",quantity_unit="contracts",economic_at_ns=5,
        available_at_ns=7,decision="Filled",quantity=1.,fill_price=100.,fee=.04,funding=0.,borrow=0.,reward=0.,nav=99.96)
    result.update(changes)
    return result


def evidence(kind="recorded_fill_accounting",**changes):
    data = dict(schema="quantbt.apf_execution_evidence.v1",kind=kind,bindings=bindings(),available_at_ns=10,
        events=[event()],source_revisions=[dict(source_id="fills",revision="1",kind="fill",depends_on=[],independent=True)],
        reconciliation="RECONCILED",artifact_refs=["public-synthetic-control"],observation_status="modeled_control")
    data.update(changes)
    return ExecutionEvidence.from_dict(data)


@pytest.mark.parametrize("mode",["recorded_fill_accounting","observed_intent_execution","policy_replay"])
def test_three_bridge_questions_are_separate_and_do_not_certify_venue(mode):
    report = reconcile_execution(evidence(mode),evidence("observed_record"),mode=mode,asof_ns=10).data
    assert report["status"] == "EXPLANATORY_COMPARISON"
    assert report["discrepancies"] == []
    assert report["claims"]["financial_reconciliation"] == (mode=="recorded_fill_accounting")
    assert report["claims"]["simulator_fill_generation_verified"] is False
    assert report["claims"]["actual_venue_parity"] is False
    assert report["evidence_class"] == "MODELED_CONTROL"
    if mode != "recorded_fill_accounting":
        with pytest.raises(EvidenceError,match="cannot certify"):
            reconcile_execution(evidence(),evidence(),mode=mode,asof_ns=10)


def test_missing_fields_and_fills_are_retained_not_zeroed_or_deleted():
    observed = evidence("observed_record",events=[event(quantity=2.,fee=None),event(event_id="late",economic_at_ns=8,available_at_ns=9)])
    original = observed.record.payload
    report = reconcile_execution(evidence(),observed,mode="recorded_fill_accounting",asof_ns=10).data
    assert report["observed_events_retained"] == 2
    assert len(report["discrepancies"]) == 2
    first = report["first_divergence"]
    assert first["event_id"] == "f1" and first["deltas"]["quantity"] == 1
    assert first["deltas"]["fee"] is None
    assert "fee" in first["unexplained_or_unavailable"]
    assert observed.record.payload == original


def test_revised_source_dependency_must_reconcile_and_old_vintage_stays_immutable():
    old = evidence()
    revisions = [dict(source_id="fills",revision="2",kind="fill",depends_on=[],independent=True),
        dict(source_id="funding",revision="1",kind="carry",depends_on=[dict(source_id="fills",revision="1")],independent=False)]
    newer = evidence("observed_record",source_revisions=revisions)
    result = reconcile_execution(old,newer,mode="recorded_fill_accounting",asof_ns=10).data
    assert "DEPENDENCY_REVISION_MISMATCH:funding" in result["blockers"]
    assert result["status"] == "BLOCKED"
    assert old.record.data["source_revisions"][0]["revision"] == "1"


def test_identity_units_vintage_and_changed_state_are_explicit():
    for changed in (dict(currency="USD"),dict(alpha_code_digest="f"*64)):
        result = reconcile_execution(evidence(),evidence(bindings=bindings(**changed)),mode="recorded_fill_accounting",asof_ns=10).data
        assert "IDENTITY_OR_UNIT_MISMATCH" in result["blockers"]
    result = reconcile_execution(evidence(),evidence(events=[event(quantity_unit="lots")]),mode="recorded_fill_accounting",asof_ns=10).data
    assert "EVENT_INSTRUMENT_OR_QUANTITY_UNIT_MISMATCH" in result["blockers"]
    future = reconcile_execution(evidence(),evidence(available_at_ns=20),mode="recorded_fill_accounting",asof_ns=10).data
    assert future["status"] == "BLOCKED"
    request = replay_request_manifest(bindings=bindings(),mode="observed_intent_execution",request_digest="a"*64,
        native_artifact_digest="b"*64,state_dependent=True).data
    assert request["automatic_execution"] is False
    assert "POLICY_RERUN_REQUIRED" in request["status"]


@pytest.mark.parametrize("changed", [
    {"instrument_id": "spot"}, {"quantity_unit": "lots"},
], ids=["instrument", "quantity-unit"])
def test_incompatible_native_units_leave_quantity_and_price_unavailable(changed):
    expected = evidence()
    observed = evidence("observed_record", events=[event(quantity=3., fill_price=103., fee=.08, **changed)])
    result = reconcile_execution(expected, observed, mode="recorded_fill_accounting", asof_ns=10).data
    first = result["first_divergence"]
    assert result["status"] == "BLOCKED"
    assert first["expected"]["quantity"] == 1.0
    assert first["observed"]["quantity"] == 3.0
    assert first["deltas"]["quantity"] is None
    assert first["deltas"]["fill_price"] is None
    assert first["deltas"]["fee"] == pytest.approx(.04)
    assert first["unexplained_or_unavailable"] == ["quantity", "fill_price"]


@pytest.mark.parametrize("basis", ["currency", "risk_numeraire"])
def test_incompatible_monetary_units_leave_each_cash_delta_unavailable(basis):
    expected = evidence()
    observed = evidence("observed_record", bindings=bindings(**{basis: "USDT"}),
                        events=[event(quantity=3., fill_price=103., fee=.08, funding=1., borrow=.25, reward=.5, nav=102.)])
    result = reconcile_execution(expected, observed, mode="recorded_fill_accounting", asof_ns=10).data
    first = result["first_divergence"]
    assert result["status"] == "BLOCKED"
    assert first["observed"]["nav"] == 102.
    assert first["deltas"] == {name: 2.0 if name == "quantity" else None for name in MEASURES}
    assert first["unexplained_or_unavailable"] == list(MEASURES[1:])


def test_comparable_units_keep_signed_deltas():
    expected = evidence()
    observed = evidence("observed_record", events=[event(quantity=0.5, fill_price=90., fee=.08, funding=-1., nav=89.92)])
    result = reconcile_execution(expected, observed, mode="recorded_fill_accounting", asof_ns=10).data
    assert result["status"] == "EXPLANATORY_COMPARISON"
    first = result["first_divergence"]
    assert first["deltas"] == pytest.approx(dict(quantity=-.5, fill_price=-10., fee=.04,
                                                funding=-1., borrow=0., reward=0., nav=-10.04))
    assert first["unexplained_or_unavailable"] == []


def test_empty_or_unknown_financial_evidence_is_not_reconciliation_pass():
    empty = evidence(events=[])
    r = reconcile_execution(empty,empty,mode="recorded_fill_accounting",asof_ns=10).data
    assert r["claims"]["financial_reconciliation"] is False
    unknown = event(**{k:None for k in MEASURES})
    r = reconcile_execution(evidence(events=[unknown]),evidence(events=[unknown]),mode="recorded_fill_accounting",asof_ns=10).data
    assert r["claims"]["financial_reconciliation"] is False


def test_future_event_mutation_does_not_change_observed_prefix_gaps():
    future = event(event_id="future",economic_at_ns=20,available_at_ns=21)
    a = evidence("observed_record",available_at_ns=30,events=[event(),future])
    b = evidence("observed_record",available_at_ns=30,events=[event(),dict(future,fee=9999)])
    left = reconcile_execution(evidence(),a,mode="recorded_fill_accounting",asof_ns=10).data
    right = reconcile_execution(evidence(),b,mode="recorded_fill_accounting",asof_ns=10).data
    assert left["discrepancies"] == right["discrepancies"] == []
    assert left["blockers"] == right["blockers"] == ["EVIDENCE_VINTAGE_NOT_AVAILABLE"]
