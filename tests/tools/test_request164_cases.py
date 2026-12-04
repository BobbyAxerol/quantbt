"""Request preparation witnesses, not native admission/accounting results."""
from dataclasses import FrozenInstanceError, replace
from hashlib import sha256

import pytest

from quantbt.contracts._shared import canonical_json
from quantbt.core.financial_transport import FinancialExecutionRequestV1
from tools.q121_runtime.cold164.oracles import short_option_projection, linear_projection
from tools.q121_runtime.request164.boundary import RequestBoundary
from tools.q121_runtime.cold164.boundary import ColdViolation
from tools.q121_runtime.request164.preflight import all_cases, input_events, seal_cases, validate_case
from tools.q121_runtime.request164.u04_u05 import option_cases, recovery_cases, recovery_request
from tools.q121_runtime.request164.u07 import working_request


@pytest.mark.parametrize("case", all_cases(), ids=lambda c: c.key)
def test_every_manifest_candidate_is_real_typed_immutable_and_structurally_valid(case):
    envelope = validate_case(case)
    assert type(envelope) is FinancialExecutionRequestV1
    assert case.request.retention == "audit"
    assert canonical_json(envelope) == canonical_json(validate_case(case))
    with pytest.raises(FrozenInstanceError):
        case.request.as_of = 999


def test_roster_and_mutation_target_scope_are_deterministic():
    a, b = all_cases(), all_cases()
    assert len(a) == len(b) == len({c.key for c in a}) == 34
    assert [canonical_json(validate_case(c)) for c in a] == [canonical_json(validate_case(c)) for c in b]
    assert {t: sum(c.tuple_id == t for c in a) for t in ("U04", "U05", "U06", "U07")} == {
        "U04": 2, "U05": 7, "U06": 12, "U07": 13}


def test_option_case_is_real_flat_opening_sell_with_bound_scenario_not_an_opening_short():
    reject, admit = option_cases()
    for c in (reject, admit):
        r = c.request
        assert not r.opening_positions
        order, = r.order_bundle.scheduled_commands
        assert order.command.side == -1 and order.command.demand_count == 1
        assert order.available_at == 1 and r.order_bundle.opportunities[0].available_at == 2
        assert r.product_bundle.events[0].profile.kind == "premium_call"
        assert r.as_of < r.product_bundle.events[0].profile.last_trade
        assert r.order_bundle.initial_risk.scenarios[0].frame.marks[0].value == 30
        assert r.order_bundle.initial_risk.profiles[0].method == "scenario"
    assert replace(reject.request, opening_balances=admit.request.opening_balances) == admit.request
    assert reject.expected["fills"] == 0 and admit.expected["cash_counts"] == 3000
    assert short_option_projection(cash="19", mark="10", shocked_mark="30")[0].im_deficit == 1


def test_recovery_declares_real_reduce_order_one_lot_capacity_and_exact_fee():
    r = recovery_request()
    plan, = r.order_bundle.package_bundle.plans
    node, = plan.nodes
    assert plan.risk_recovery and node.recovery and node.command.reduce_only
    assert node.command.demand_count == 2 and r.order_bundle.opportunities[0].lots == 1
    assert r.order_bundle.opportunities[0].available_at == 10
    assert r.order_bundle.instruments[0].taker_fees[0].rate == "0.25"
    assert r.opening_balances[0][2] == (700, 0, 0, 200, 0, 0, 0)
    assert r.opening_positions[0][2] == -2 and r.as_of < plan.deadline_at
    p = linear_projection(cash="7", principal="2", position="-1", entry="10", mark="15",
                          paid_fees="0.25", im_rate="0.5", mm_rate="0.4")
    assert str(p.nav) == "-1/4" and str(p.im_deficit) == "31/4" and str(p.mm_deficit) == "25/4"


def test_future_shock_changes_only_permitted_future_risk_data_not_earlier_inputs():
    base, late = recovery_request(10), recovery_request(10, delayed=True)
    assert base.opening_balances == late.opening_balances and base.opening_positions == late.opening_positions
    assert base.order_bundle.package_bundle.plans == late.order_bundle.package_bundle.plans
    assert base.order_bundle.opportunities == late.order_bundle.opportunities
    prefix = lambda r: [canonical_json(e) for e in input_events(r) if e.available_at < 5]
    assert prefix(base) == prefix(late)
    # Input-prefix equality is not a native future-mutation/accounting PASS.
    assert late.order_bundle.package_bundle.risk_updates[0].received_at == 28
    assert late.order_bundle.package_bundle.risk_updates[0].available_at == 25


def test_missing_and_stale_risk_marks_keep_null_or_source_age_not_fake_zero():
    index = {c.key: c for c in recovery_cases()}
    missing = index["U05-missing-risk-mark"]
    assert missing.request.order_bundle.package_bundle.risk_updates[-1].request.frame.marks == (None,)
    assert missing.expected["missing_scope"].startswith("RISK_FRAME_ONLY")
    stale = index["U05-stale-risk-mark"]
    mark = stale.request.order_bundle.package_bundle.risk_updates[-1].request.frame.marks[0]
    assert mark.value == 15 and mark.economic_at == 11 and mark.maximum_age_ns == 0
    assert stale.request.carry_bundle.events[0].economic_at == 11
    assert stale.expected["financial_valuation_status"] == "INVALID_STALE_MARK_NOT_ZERO"


def test_w_amendments_do_not_overlap_the_real_x_package_namespace():
    r = working_request(); p, = r.order_bundle.package_bundle.plans
    assert p.starts_at == 2 and len(p.nodes) == 1 and p.nodes[0].command.demand_count == 1
    assert r.order_bundle.scheduled_commands[0].command.demand_count == 2
    assert r.order_bundle.scheduled_commands[1].command.action == "amend"
    assert r.order_bundle.scheduled_commands[1].command.demand_count == 3
    with pytest.raises(ValueError, match="overlaps package-owned"):
        amend = r.order_bundle.scheduled_commands[1]
        replace(r.order_bundle, scheduled_commands=(replace(amend,
            command=replace(amend.command, order_id=p.nodes[0].command.order_id)),))


def test_profile_activation_and_fee_only_fork_are_explicit_and_not_posted_fees():
    main, fee_only, future = working_request(), working_request(fee_only=True), working_request(future=True)
    for r in (main, fee_only):
        update, = r.order_bundle.package_bundle.risk_updates
        assert update.economic_at == update.available_at == update.received_at == 6
        assert r.order_bundle.fee_profiles[0].schedules[0].available_at == 6
    assert main.order_bundle.package_bundle.risk_updates[0].request.profiles[0].margin.initial_rate == .12
    assert fee_only.order_bundle.package_bundle.risk_updates[0].request.profiles[0].margin.initial_rate == .1
    assert future.order_bundle.package_bundle.risk_updates[0].available_at == 12 > future.as_of
    assert future.order_bundle.fee_profiles[0].schedules[0].available_at == 12
    assert future.risk_request.profiles[0].revision == 1


def test_seal_rebuild_is_lossless_and_does_not_grant_finance(tmp_path):
    out = tmp_path / "sealed";out.mkdir()
    summary = seal_cases(out, {"literal-source": "a" * 64}, {"status": "METADATA_ONLY"})
    assert summary["cases"] == summary["native_calls_planned_not_authorized"] == 34
    assert summary["native_calls_executed"] == 0
    assert sha256((out / "case-manifest.json").read_bytes()).hexdigest() == summary["manifest_sha256"]
    with pytest.raises(FileExistsError):
        seal_cases(out, {"literal-source": "a" * 64}, {"status": "METADATA_ONLY"})


@pytest.mark.parametrize("name", ["_quantbt_native", "quantbt.endpoint", "quantbt.core.engine", "numba"])
def test_guard_denies_runtime_even_if_caller_catches_it(name):
    from pathlib import Path
    guard = RequestBoundary(Path(__file__).resolve().parents[2])
    with pytest.raises(ColdViolation):
        guard.find_spec(name)
    assert guard.violations == [name]
