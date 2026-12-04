"""Cold actual-resource policy validation, never matching or financial replay."""
from dataclasses import replace
import copy

import pytest

from tools.q121_runtime.spot164_checks import inspect
from tools.q121_runtime.spot164_facts import START, ENTRY, EXIT, MS, DAY, NAMES
from tools.q121_runtime.spot164_policy import make_pilot
from tools.q121_runtime.spot164_request import Q, definitions
from test_spot164_facts import market, changed


@pytest.mark.parametrize("family", ["index_basket", "triangular"])
@pytest.mark.parametrize("scenario", ["base", "adverse"])
def test_full_request_types_family_bindings_units_clocks_and_capacity(family, scenario):
    pilot = make_pilot(market(), family, scenario=scenario)
    result = inspect(pilot)
    assert result["status"] == "PASS_COLD_STRUCTURAL_NOT_EXECUTED"
    assert result["conditional_snapshots_bound"] == 10_010
    assert result["conditional_cells_bound"] == (90_090 if family == "index_basket" else 70_070)
    assert result["conditional_history_numeric_bytes_bound"] == (5_675_702 if family == "index_basket" else 4_554_582)
    assert result["trade_nodes"] == (6 if family == "index_basket" else 21)
    assert result["risk_updates"] == (2 if family == "index_basket" else 21)


def test_basket_one_cash_budget_priority_fee_headroom_and_actual_exit_quantity():
    pilot = make_pilot(market(), "index_basket")
    request = pilot.request
    nodes = request.order_bundle.package_bundle.plans[0].nodes
    assert request.opening_balances == ((0, 0, (20_000*Q, 0, 0, 0, 0, 0, 0)),)
    assert [n.command.symbol for n in nodes[:3]] == [0, 1, 2]
    assert [n.command.demand_count for n in nodes[:3]] == [800*Q, 600*Q, 600*Q]
    assert all(n.command.demand_unit == "quote_notional" for n in nodes[:3])
    assert [n.resource.from_node for n in nodes[3:]] == [1, 2, 3]
    assert [n.resource.currency for n in nodes[3:]] == [1, 2, 3]
    assert [n.after for n in nodes[3:]] == [(1,), (2,), (3,)]
    assert all(n.command.side == -1 and n.not_before == EXIT for n in nodes[3:])


def test_triangle_uses_genuine_cross_pair_and_fee_inclusive_actual_output_chain():
    pilot = make_pilot(market(), "triangular")
    names, specs = definitions("triangular")
    assert names == ("USDT", "BTC", "ETH")
    assert [s.name for s in specs] == ["BTCUSDT", "ETHBTC", "ETHUSDT"]
    assert len(pilot.decisions) == 7
    for i, plan in enumerate(pilot.request.order_bundle.package_bundle.plans):
        assert plan.policy == "sequential" and plan.maximum_attempts == 1
        assert [n.not_before for n in plan.nodes] == [ENTRY+i*DAY+j*MS for j in range(3)]
        assert [n.command.demand_unit for n in plan.nodes] == ["quote_fee_inclusive", "quote_fee_inclusive", "lots"]
        assert plan.nodes[0].command.demand_count == 200*Q
        assert [n.resource.currency for n in plan.nodes[1:]] == [1, 2]
    for row in pilot.request.order_bundle.opportunities:
        assert row.economic_at == row.available_at and row.received_at-row.economic_at in (0, MS, 2*MS)
    updates = pilot.request.order_bundle.package_bundle.risk_updates
    assert updates[2].available_at == ENTRY+2*MS
    assert updates[2].request.frame.fx[1].economic_at == ENTRY  # No artificial price refresh.


def test_faults_are_fixed_missing_execution_quote_and_finite_capacity_not_source_replacement():
    basket = make_pilot(market(), "index_basket", scenario="adverse")
    rows = basket.request.order_bundle.opportunities
    assert not any(o.symbol == 2 and o.side == 1 for o in rows)
    assert len(basket.decisions[0][0].prices) == 3  # Source exists at decision; execution quote is absent later.
    assert any(o.symbol == 2 and o.side == -1 for o in rows)
    triangle = make_pilot(market(), "triangular", scenario="adverse")
    assert len(triangle.request.order_bundle.opportunities) == 14
    assert not any(o.side == -1 for o in triangle.request.order_bundle.opportunities)
    assert all(p.deadline_at == p.starts_at+3*MS for p in triangle.request.order_bundle.package_bundle.plans)


@pytest.mark.parametrize("family", ["index_basket", "triangular"])
def test_future_mutation_preserves_decisions_and_earlier_executable_intent(family):
    original = make_pilot(market(), family)
    mutant = make_pilot(changed(market(), at=EXIT), family)
    assert original.decisions == mutant.decisions
    assert [p.nodes for p in original.request.order_bundle.package_bundle.plans] == [
        p.nodes for p in mutant.request.order_bundle.package_bundle.plans]
    old = [o for o in original.request.order_bundle.opportunities if o.economic_at < EXIT]
    new = [o for o in mutant.request.order_bundle.opportunities if o.economic_at < EXIT]
    assert old == new
    assert copy.deepcopy(original.decisions) == original.decisions


def test_no_missing_decision_constituent_is_silently_renormalized():
    value = market()
    incomplete = type(value)((name, tuple(bar for at, bar in rows.items()
        if not(name == "SOLUSDT" and at == START-3_600_000_000_000))) for name, rows in value.rows.items())
    with pytest.raises(ValueError, match="source row missing"):
        make_pilot(incomplete, "index_basket")


@pytest.mark.parametrize("text", ["100.001", "0", "NaN"])
def test_prices_never_round_into_admissible_tick_grid(text):
    with pytest.raises(ValueError):
        definitions("index_basket")[1][0].ticks(text)


def test_wrong_resource_currency_and_unbudgeted_fee_fail_before_native():
    pilot = make_pilot(market(), "triangular")
    bundle = pilot.request.order_bundle
    packages = bundle.package_bundle
    plan = packages.plans[0]
    for second in (replace(plan.nodes[1], resource=replace(plan.nodes[1].resource, currency=0)),
                   replace(plan.nodes[1], command=replace(plan.nodes[1].command, demand_unit="quote_notional"))):
        bad_plan = replace(plan, nodes=(plan.nodes[0], second, plan.nodes[2]))
        bad_request = replace(pilot.request, order_bundle=replace(bundle,
            package_bundle=replace(packages, plans=(bad_plan, *packages.plans[1:]))))
        with pytest.raises(ValueError, match="resource|budget"):
            inspect(replace(pilot, request=bad_request))


def test_known_open_is_not_overwritten_with_lagged_close_at_later_leg():
    pilot = make_pilot(market(), "triangular")
    events = pilot.request.carry_bundle.events
    for i in range(7):
        at = ENTRY+i*DAY
        assert not any(e.economic_at == at and e.available_at == at+MS for e in events)
        assert len([e for e in events if e.economic_at == e.available_at == at]) == 2
