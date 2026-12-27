"""Cold report/codec controls, not proof of native accounting or chronology."""
from dataclasses import fields
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from quantbt.backends._order_business_reporting import business_response_report
from quantbt.backends.financial_order_adapter import FinancialOrderContext
from quantbt.backends.financial_replay_adapter import NativeFinancialReplayResult

FIDELITY = "declared_modeled_business_responses_v1"
ROOT = Path(__file__).resolve().parents[1]


def frontier():
    return SimpleNamespace(schema_version=1, event_id=20, report_id=4, at=5,
        microstep=2, phase="native_report_applied", actor="native", clocks=[5,5,5],
        dispatch_clocks=[4,5,5],
        committed_operation_id=5,
        balances=[(0,0,[1000,0,0,0,0,0,0]),(0,1,[6,4,0,0,0,0,0])],
        known_balances=[(0,0,[1000,0,0,0,0,0,0]),(0,1,[6,4,0,0,0,0,0])],
        positions=[], known_positions=[],
        orders=[(11,77,1,"Rejected",None,[6,0,0,0,0,0,6],0,None,[])],
        policies=[(7,5,"Running",None,[10,10,0,0,0,0,10,0],[10,10,4,6,3])],
        children=[(7,11,"Stop",0,0,0,None,True)],
        order_requests=[(11,0,0,-1,"limit","gtd",100,"lots",6,94,[True,False])],
        order_terminals=[(11,"Rejected",[5,5,5],4)])


def orders(**changes):
    values = dict(business_responses=[(20,20,0,13,11,1,[4,5,5,5],0,"place_rejected",False,True)],
                  report_frontiers=[frontier()])
    return SimpleNamespace(**(values|changes))


def report(source=None, **changes):
    return business_response_report(source or orders(), fidelity=changes.get("fidelity",FIDELITY),
                                    include_frontiers=changes.get("include_frontiers",True))


def test_full_cold_report_preserves_identity_all_clocks_and_exact_money():
    value = report()
    response = value["responses"][0]
    assert (response["command_id"],response["order_id"],response["revision_id"]) == (13,11,1)
    assert response["clocks"] == dict(economic_at=4,effective_at=5,available_at=5,received_at=5)
    snapshot = value["frontiers"][0]
    assert snapshot["clocks"] == dict(economic_at=5,available_at=5,received_at=5)
    assert snapshot["dispatch_clocks"] == dict(economic_at=4,available_at=5,received_at=5)
    assert snapshot["balances"][1]["counts"] == dict(available=6,reserved=4,locked=0,
        principal=0,interest=0,receivable=0,payable=0)
    assert snapshot["orders"][0]["quantities"]["terminal_remainder"] == 6
    assert snapshot["order_requests"][0]["expires_at"] == 100
    assert snapshot["order_terminals"][0]["clocks"]["economic_at"] == 5
    assert snapshot["policies"][0]["status"] == "Running"
    assert (value["pending_count"],value["resolved_count"],value["frontier_count"]) == (0,1,1)
    assert json.loads(json.dumps(value,allow_nan=False)) == value


def test_cold_report_owns_all_nested_lists_without_mutating_native_snapshot():
    source = orders()
    first = report(source)
    first["frontiers"][0]["balances"][1]["counts"]["available"] = -999
    first["frontiers"][0]["orders"][0]["quantities"]["terminal_remainder"] = 99
    first["responses"][0]["clocks"]["effective_at"] = 99
    first["frontiers"][0]["children"].clear()
    assert report(source) == report()
    assert source.report_frontiers[0].balances[1][2][0] == 6


def test_exact_wide_received_counts_do_not_round_or_wrap_in_json():
    source = orders()
    source.report_frontiers[0].known_balances[0][2][0] = (1<<100)+1
    value = json.loads(json.dumps(report(source)))
    assert value["frontiers"][0]["known_balances"][0]["counts"]["available"] == (1<<100)+1


@pytest.mark.parametrize("changes,reason", [
    ({"business_responses":None},"omitted requested business-response"),
    ({"report_frontiers":None},"omitted requested report frontiers"),
])
def test_missing_requested_detail_never_becomes_zero_or_empty(changes,reason):
    with pytest.raises(RuntimeError,match=reason):
        report(orders(**changes))


def test_empty_capture_and_explicitly_unrequested_capture_remain_distinct():
    empty = report(orders(business_responses=[],report_frontiers=[]))
    omitted = report(orders(business_responses=[],report_frontiers=None),include_frontiers=False)
    assert empty["frontiers"] == [] and empty["frontier_count"] == 0
    assert omitted["frontiers"] is None and omitted["frontier_count"] is None


@pytest.mark.parametrize("name,width", [("orders",9),("policies",6),("children",8),
                                       ("balances",3),("known_positions",3)])
def test_malformed_native_tuple_layout_fails_instead_of_truncating(name,width):
    source = orders()
    setattr(source.report_frontiers[0],name,[tuple(0 for _ in range(width-1))])
    with pytest.raises(RuntimeError,match="schema v1"):
        report(source)


@pytest.mark.parametrize("field,value", [("schema_version",2),("schema_version",True),
                                        ("phase","before_fake_decide")])
def test_schema_and_frontier_phase_are_explicit(field,value):
    source = orders()
    setattr(source.report_frontiers[0],field,value)
    with pytest.raises(RuntimeError,match="unsupported native report frontier"):
        report(source)


@pytest.mark.parametrize("outcome", ["place_accepted","place_rejected","cancel_accepted","cancel_rejected"])
def test_declared_business_outcomes_are_explanations_not_fills(outcome):
    source = orders()
    row = list(source.business_responses[0]); row[8]=outcome
    source.business_responses=[row]
    value = report(source)
    assert value["responses"][0]["outcome"] == outcome
    assert "fill" not in value["responses"][0]
    assert value["frontiers"][0]["orders"][0]["actual_fill_lots"] == 0


@pytest.mark.parametrize("flags", [(True,True),(1,False),(False,1)])
def test_response_disposition_cannot_claim_both_pending_and_resolved(flags):
    source = orders()
    row = list(source.business_responses[0]); row[-2:]=flags
    source.business_responses=[row]
    with pytest.raises(RuntimeError,match="disposition"):
        report(source)


def test_unknown_fidelity_or_status_is_not_relabelled_as_observed():
    with pytest.raises(RuntimeError,match="fidelity"):
        report(fidelity="venue_observed")
    source = orders()
    row = list(source.business_responses[0]); row[8]="fill"
    source.business_responses=[row]
    with pytest.raises(RuntimeError,match="outcome"):
        report(source)


def test_strategy_context_has_no_schedule_or_actual_frontier_getter():
    assert {field.name for field in fields(FinancialOrderContext)} == {"observations","received_nav","_maximum","_commands","_information"}
    assert next(field for field in fields(FinancialOrderContext) if field.name == "_information").kw_only
    assert not hasattr(FinancialOrderContext,"report_frontiers")
    assert not hasattr(FinancialOrderContext,"business_response_plan")


def test_existing_public_summary_adds_complete_opt_in_explanation_only():
    native = SimpleNamespace(nav=1000,collateral_adjusted_value=1000,status="COMPLETE",
        lifecycle_status="COMPLETE",carry_visited=0,carry_shortfalls=0,carry_rejected=0,
        carry_outstanding=[],order_execution=orders())
    source = native.order_execution
    for name,value in dict(schema_version=1,profile_revision=1,order_count=3,command_count=3,
        report_count=4,original_fill_count=1,correction_count=0,rejected_count=1,reports_available=True).items():
        setattr(source,name,value)
    metadata=dict(order_schema=1,business_response_schema=1,business_response_fidelity=FIDELITY,
                  report_frontier_schema=1)
    result = NativeFinancialReplayResult(native,metadata).summary()
    assert result["orders"]["business_responses"] == report(source)
    for name in ("business_responses","report_frontiers"):
        delattr(source,name)
    legacy = NativeFinancialReplayResult(native,{"order_schema":1}).summary()
    assert "business_responses" not in legacy["orders"]


def test_native_source_captures_after_actor_refresh_before_next_dispatch():
    source = (ROOT/"rust/crates/quantbt-engine/src/account/carry/orders/dispatch.rs").read_text()
    assert source.index("self.refresh_algorithms(event, action)?") < source.index("self.capture_report_frontier(event, action)?")
    source = (ROOT/"rust/crates/quantbt-engine/src/account/carry/orders/frontiers.rs").read_text()
    assert "state.spec().locus == actor" in source
    assert "order.frontier_orders(&self.account)" in source
    assert "schedule_order_actions" not in source
    assert "plan.maximum_frontiers" in source


def test_native_source_deferred_acceptance_keeps_unchanged_preflight_and_reservation_commit_order():
    source = (ROOT/"rust/crates/quantbt-engine/src/account/carry/orders/admission.rs").read_text()
    assert source.index("self.validate_working_order") < source.index("self.defer_business_response")
    assert source.index("self.check_order_risk") < source.index("self.defer_business_response")
    assert source.index("self.prepare_admission_reservation") < source.index("self.defer_business_response")
    assert source.index("self.defer_business_response") < source.index("self.commit_order_financial")


@pytest.mark.parametrize("case_id", ["P04","P05","P06"])
def test_literal_frontier_codec_preserves_original_cases_without_claiming_native_execution(case_id):
    manifest = json.loads((ROOT/"docs/upgrades/q121-16-5/parent_package_expected_traces.json").read_text())
    literal = next(row for row in manifest["cases"] if row["id"] == case_id)
    expected = literal["snapshots"][0]
    source = orders()
    snapshot = source.report_frontiers[0]
    snapshot.at = expected["at"]
    snapshot.clocks = [expected["at"]]*3
    snapshot.balances = [(0,index,[int(counts[2]),int(counts[1]),0,0,0,0,0])
                         for index,counts in enumerate(expected["ledger"].values())]
    if case_id == "P05":
        snapshot.orders[0] = (*snapshot.orders[0][:3],"Expired",*snapshot.orders[0][4:])
        snapshot.order_terminals = [(11,"Expired",[5,5,5],4)]
        snapshot.order_requests[0] = (*snapshot.order_requests[0][:6],5,*snapshot.order_requests[0][7:])
    if case_id == "P06":
        snapshot.phase = "corrective_dispatch_completed"
        snapshot.orders = [(10,77,1,"PartiallyFilled",None,[4,4,2,2,2,0,0],2,10,[(1,2)]),
                           (11,77,1,"PartiallyFilled",(31,"cancel"),[6,6,3,3,3,0,0],3,11,[(1,3)])]
        snapshot.policies = [(7,6,"Incomplete","KNOWN_CANCEL_REJECTED",
                              [10,10,0,0,0,0,10,5],[5,2,5,0,5])]
        snapshot.order_terminals = []
    value = report(source)["frontiers"][0]
    for row,counts in zip(value["balances"],expected["ledger"].values(),strict=True):
        # Literal encumbrance is a declared synthetic codec fixture, not a native reserve witness.
        assert (row["counts"]["available"],row["counts"]["reserved"]) == (int(counts[2]),int(counts[1]))
    if case_id == "P06":
        assert value["policies"][0]["reason"] == "KNOWN_CANCEL_REJECTED"
        assert value["orders"][1]["pending_action"] == dict(command_id=31,kind="cancel")
    else:
        assert value["order_terminals"][0]["reason"] == ("Rejected" if case_id == "P04" else "Expired")
