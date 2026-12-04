"""Native-denied typed construction/identity, not an engine conformance test."""
from dataclasses import FrozenInstanceError, replace
import sys

import pytest

from tools.q121_runtime.limited165 import combined_requests as requests


@pytest.mark.parametrize("case", requests.CASES)
def test_fresh_immutable_tree_through_public_typed_transport(case):
    from quantbt.core.financial_transport import FinancialExecutionRequestV1
    a, b = requests.build(case), requests.build(case)
    assert type(a) is FinancialExecutionRequestV1 and a is not b
    assert a.financial is not b.financial
    a.validate_components()
    assert requests.identity(a) == requests.identity(b)
    assert a.financial.retention == "audit" and a.financial.admission == "model_proposal"
    assert a.financial.operations == () and a.financial.carry_bundle is None
    assert a.financial.product_bundle is None and a.financial.opening_reservations == ()
    assert a.financial.observation_plan.capture_events
    assert a.financial.observation_plan.maximum_snapshots == 1024
    assert a.financial.order_bundle.recorded_reports == ()
    caps = set(a.handshake.required_capabilities)
    assert {"financial_envelope_v1", "financial_account_v1", "order_execution_v1",
            "order_algorithms_v1", "financial_observations_v1"} <= caps
    assert ("package_execution_v1" in caps) == (case != "D01N")
    assert ("financial_risk_v1" in caps) == (case in ("D08", "D09"))
    with pytest.raises(FrozenInstanceError):
        a.financial.retention = "score"
    assert "_quantbt_native" not in sys.modules


@pytest.mark.parametrize("case", requests.CASES)
def test_exact_request_identity_rejects_changed_clocks_and_economics(case):
    a = requests.build(case)
    assert not requests.qualify_input(case, a)["native_execution_authorized"]
    for financial in (replace(a.financial, as_of=a.financial.as_of+1),
                      replace(a.financial, fx=(replace(a.financial.fx[0], value=1.01),)
                              + a.financial.fx[1:])):
        with pytest.raises(ValueError, match="COMBINED_REQUEST_IDENTITY_CHANGED"):
            requests.qualify_input(case, replace(a, financial=financial))
    with pytest.raises(ValueError, match="COMBINED_EXACT_ENVELOPE_REQUIRED"):
        requests.qualify_input(case, a.financial)


@pytest.mark.parametrize("case", ["G01", "G02", "G03", "P04", "D02", "", None, 4])
def test_exact_failure_ingress_not_fabricated(case):
    with pytest.raises(ValueError, match="COMBINED_CASE_NOT_SUPPORTED"):
        requests.build(case)


def test_shared_depth_and_reserve_requests_differ_only_in_registered_facts():
    a, b = (requests.build(c).financial for c in ("D04", "D05"))
    assert a.opening_balances[0][2][0] == 1000000
    assert b.opening_balances[0][2][0] == 20000
    assert a.order_bundle.algorithm_bundle == b.order_bundle.algorithm_bundle
    assert a.order_bundle.package_bundle == b.order_bundle.package_bundle
    assert (a.order_bundle.opportunities[0].lots, b.order_bundle.opportunities[0].lots) == (10000, 6000)
    assert (a.order_bundle.opportunities[0].economic_at, b.order_bundle.opportunities[0].economic_at) == (3, 10)


@pytest.mark.parametrize("case", ["D04", "D05", "D06", "D07", "D08", "D09"])
def test_disjoint_owner_namespace_and_zero_fees(case):
    r = requests.build(case).financial.order_bundle
    a = r.algorithm_bundle.tasks[0]
    assert (a.template.task_id, a.template.order_id, a.command_id_base) == (77, 10000, 10000)
    for p in r.package_bundle.plans:
        for n in p.nodes:
            assert a.template.task_id != n.command.task_id
            assert a.template.order_id + a.maximum_actions < n.command.order_id
            assert a.command_id_base + a.maximum_actions < n.command.command_id
    assert all(not i.maker_fees and not i.taker_fees for i in r.instruments)
    facts = (*r.opportunities, *r.scheduled_commands, *r.package_bundle.quotes,
             *r.package_bundle.hedge_updates)
    assert len({e.event_id for e in facts}) == len(facts)


def test_atomic_failure_owned_by_algorithm_not_plain_scheduled_fill():
    r = requests.build("D06").financial.order_bundle
    assert r.scheduled_commands == ()
    assert r.algorithm_bundle.tasks[0].template.demand_count == 1
    assert r.package_bundle.plans[0].policy == "sim_account_atomic"
    assert [n.command.demand_count for n in r.package_bundle.plans[0].nodes] == [2, 3]
    assert [o.lots for o in r.opportunities] == [3, 2]


def test_private_modeled_quote_is_not_public_leg_liquidity():
    r = requests.build("D07").financial.order_bundle
    p, q = r.package_bundle.plans[0], r.package_bundle.quotes[0]
    assert (p.target_units, p.net_limit_count, q.maximum_units, q.net_price_count) == (5, -4, 2, -4)
    assert q.ratios == (2, -3) and q.prices == (10, 8)
    assert len(r.opportunities) == 1 and r.opportunities[0].lots == 1
    assert r.opportunities[0].economic_at == 4 < p.starts_at == 10


@pytest.mark.parametrize("case", ["D08", "D09"])
def test_hedge_cash_is_not_borrowed_from_primary_reserve(case):
    r = requests.build(case).financial
    assert r.opening_balances[0][2][0] == 1010000
    p = r.order_bundle.package_bundle.plans[0]
    primary, extra = p.nodes[0].command, r.order_bundle.algorithm_bundle.tasks[0].template
    assert primary.demand_count * primary.price_ticks + extra.demand_count == 1010000
    assert r.as_of == 40 < p.deadline_at == 90
    assert p.hedge.factor.fx_d1 == (0, 1, 0)
    assert r.order_bundle.instruments[2].base == 2 and extra.symbol == 2
    cancel = r.order_bundle.scheduled_commands[0]
    assert (cancel.command.order_id, cancel.economic_at) == (200000, 20)
    assert r.order_bundle.profile.cancel_latency_ns == 4
    assert r.order_bundle.profile.feedback_latency_ns == 2


def test_mandate_receipt_and_opposite_liquidity_frontiers():
    r = requests.build("D09").financial.order_bundle
    u = r.package_bundle.hedge_updates[0]
    assert (u.economic_at, u.available_at, u.received_at, u.hedge.target) == (19, 19, 23, 4)
    assert r.package_bundle.plans[0].hedge.target == 0
    positive = [o for o in r.opportunities if o.symbol == 1 and o.side == 1]
    assert len(positive) == 1
    assert (positive[0].economic_at, positive[0].price_ticks, positive[0].lots) == (30, 10, 50000)
    assert positive[0].maximum_age_ns == 0


def test_natural_rejection_is_scoped_variant_with_real_price_band():
    r = requests.build("D01N").financial
    a, i = r.order_bundle.algorithm_bundle.tasks[0], r.order_bundle.instruments[0]
    assert a.maximum_actions == 6 and a.locus == "native"
    assert a.policy.stop_limit_ticks == 94 < i.lower_price_ticks == 100
    assert a.template.price_ticks == 100 and a.policy.take_profits[0].limit_ticks == 110
    assert len(r.order_bundle.opportunities) == 1
    assert r.order_bundle.package_bundle is None


def test_design_source_invalidation_is_fail_closed(tmp_path, monkeypatch):
    changed = tmp_path / "design.json"
    changed.write_text("{}")
    monkeypatch.setattr(requests, "DESIGN", changed)
    with pytest.raises(ValueError, match="COMBINED_DESIGN_CHANGED"):
        requests.build("D04")


def test_closed_id_boundary_overlap_is_rejected_at_cold_construction():
    bundle = requests.build("D04").financial.order_bundle
    package = bundle.package_bundle
    plan = package.plans[0]
    node = replace(plan.nodes[0], command=replace(plan.nodes[0].command, order_id=10032))
    changed = replace(package, plans=(replace(plan, nodes=(node,)),))
    with pytest.raises(ValueError, match="package overlaps execution-algorithm namespace"):
        replace(bundle, package_bundle=changed)


@pytest.mark.parametrize("kind", ["quantum", "fee", "mandate", "feedback"])
def test_same_counts_do_not_authorize_changed_units_fee_or_knowledge(kind):
    from quantbt.core.order_execution import OrderExecutionFee
    a = requests.build("D09")
    f = a.financial
    if kind == "quantum":
        changed = replace(f, currencies=(replace(f.currencies[0], quantum="0.001"),) + f.currencies[1:])
    else:
        bundle = f.order_bundle
        if kind == "fee":
            binding = replace(bundle.instruments[0], taker_fees=(OrderExecutionFee(
                currency=0, basis="quote_notional", rate="0.0004", minimum_count=0),))
            bundle = replace(bundle, instruments=(binding,) + bundle.instruments[1:])
        elif kind == "mandate":
            pkg = bundle.package_bundle
            bundle = replace(bundle, package_bundle=replace(pkg, hedge_updates=(
                replace(pkg.hedge_updates[0], received_at=24),)))
        else:
            bundle = replace(bundle, profile=replace(bundle.profile, feedback_latency_ns=3))
        changed = replace(f, order_bundle=bundle)
    with pytest.raises(ValueError, match="COMBINED_REQUEST_IDENTITY_CHANGED"):
        requests.qualify_input("D09", replace(a, financial=changed))


def test_source_grant_and_native_authority_are_distinct():
    from tools.q121_runtime import combined165_context as context
    assert (context.TOTAL_SECONDS, context.GRANT_SECONDS, context.COMMAND_SECONDS) == (900, 300, 120)
    assert (context.RSS_BYTES, context.SCRATCH_BYTES, context.RETAINED_BYTES) == (
        512*1024**2, 32*1024**2, 2*1024**2)
    assert all("native" not in p for p in context.TESTS)
