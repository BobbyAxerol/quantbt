"""Pair intent/feedback goldens only, never native matching or accounting."""
from dataclasses import replace
from fractions import Fraction
from types import SimpleNamespace

import pytest

from quantbt.core.financial_transport import FinancialExecutionRequestV1
from quantbt.backends.financial_family_adapter import validate_family_request
from tools.q121_runtime.stage2164_pair import (make_pair_pilot, PairExitPolicy, PairExitSetup,
    START, ENTRY, EXIT, MS, HOUR, DAY, END, Q)
from test_spot164_facts import market, changed


def trending():
    return changed(market(), at=START-HOUR, field="closing", value="3300")


@pytest.mark.parametrize("scenario", ["base", "adverse"])
def test_pair_uses_real_spot_base_loan_and_native_package_boundary(scenario):
    pilot = make_pair_pilot(trending(), scenario)
    FinancialExecutionRequestV1(financial=pilot.request).validate_components()
    validate_family_request(pilot.spec, pilot.request, facade="arbitrage", arb_type="stat_arb_pair")
    assert pilot.policy_setup.short_currency == 1 and pilot.policy_setup.short_symbol == 0
    assert pilot.request.instruments == () and pilot.request.opening_positions == ()
    assert pilot.principal_count == int(Fraction("0.3030")*Q)
    assert pilot.capacity_count == int(Fraction(2000*Q,3300))
    assert pilot.request.currencies[1].principal_limit == pilot.capacity_count
    assert pilot.request.currencies[0].principal_limit == pilot.request.currencies[2].principal_limit == 0
    assert pilot.request.observation_plan.opening_at == START+MS
    assert pilot.request.as_of == END
    nodes = pilot.request.order_bundle.package_bundle.plans[0].nodes
    assert nodes[0].event.kind == "borrow" and nodes[0].event.payload == (0,1,pilot.principal_count)
    assert nodes[1].resource.from_node == 1 and nodes[1].command.side == -1
    assert nodes[2].event.kind == "repay" and nodes[2].event.payload == (0,1,pilot.capacity_count,1,1)
    assert nodes[2].not_before == EXIT+3*MS
    rates = [e for e in pilot.request.carry_bundle.events if e.kind=="borrow_terms"]
    assert len(rates)==1 and rates[0].rate=="0.05" and rates[0].law=="nominal_apr"
    assert all(e.payload==(0,1,0) for e in pilot.request.carry_bundle.events if e.kind=="accrue")


def test_tie_abstains_without_creating_borrow_or_trades():
    with pytest.raises(ValueError,match="PAIR_TIE_ABSTAIN"):
        make_pair_pilot(market())


@pytest.mark.parametrize("field", ["opening", "closing"])
def test_future_prices_do_not_choose_pair_side_loan_or_bands(field):
    value=trending();before=make_pair_pilot(value)
    after=make_pair_pilot(changed(value,field=field,value="2900"))
    assert before.decisions == after.decisions and before.prefix_returns == after.prefix_returns
    assert before.policy_setup == after.policy_setup
    assert before.principal_count == after.principal_count and before.capacity_count == after.capacity_count
    assert before.request.order_bundle.instruments == after.request.order_bundle.instruments


def test_decision_identity_binds_both_consumed_24h_endpoints():
    value=trending();before=make_pair_pilot(value)
    after=make_pair_pilot(changed(value,at=START-DAY-HOUR,field="closing",value="3100"))
    assert before.prefix_returns!=after.prefix_returns
    assert before.decisions!=after.decisions
    # This mutation leaves direction/economics unchanged: provenance must still
    # distinguish the observed predictor inputs even when actions happen to tie.
    assert before.request==after.request and before.policy_setup==after.policy_setup
    view,fingerprint=before.decisions[0]
    assert len(view.prices)==4
    assert [row[1] for row in view.prices]==[START-DAY-HOUR]*2+[START-HOUR]*2
    assert view.available_at==view.cutoff==START+MS


def test_first_endpoint_row_witness_alone_invalidates_pair_decision_identity():
    from dataclasses import replace
    from tools.q121_runtime.spot164_facts import SpotMarket
    original=trending()
    mutant=SpotMarket((name,tuple(replace(row,row_hash="f"*64)
        if name=="ETHUSDT" and row.opened_at==START-DAY-HOUR else row for row in rows.values()))
        for name,rows in original.rows.items())
    before,after=make_pair_pilot(original),make_pair_pilot(mutant)
    assert before.request==after.request and before.prefix_returns==after.prefix_returns
    assert before.decisions!=after.decisions


def context(at, values):
    return SimpleNamespace(received_at=at, known_balance_count=lambda account,currency,bucket: values.get(bucket,0))


def test_exit_policy_uses_received_debt_less_available_and_ceil_lot_once():
    setup=PairExitSetup(0,1,10000,5000)
    policy=PairExitPolicy(setup)
    assert policy.on_order_event(context(EXIT,{0:0,3:1_000_000,4:123})) == ()
    commands=policy.on_order_event(context(EXIT+MS,{0:25_000,3:1_000_000,4:123}))
    assert len(commands)==1 and commands[0].demand_count==98 and commands[0].side==1
    assert commands[0].demand_unit=="lots" and commands[0].symbol==0
    assert policy.on_order_event(context(EXIT+MS,{0:0,3:9_000_000,4:999})) == ()
    assert PairExitPolicy(setup).issued is False


def test_exit_policy_budget_cap_and_existing_base_are_not_implicit_credit():
    setup=PairExitSetup(0,1,10000,50)
    assert PairExitPolicy(setup).on_order_event(context(EXIT+MS,{0:0,3:1_000_000,4:1}))[0].demand_count==50
    assert PairExitPolicy(setup).on_order_event(context(EXIT+MS,{0:1_000_001,3:1_000_000,4:1}))==()


@pytest.mark.parametrize("bad", [None,-1,True,1.0])
def test_exit_policy_does_not_replace_unknown_debt_with_zero(bad):
    policy=PairExitPolicy(PairExitSetup(0,1,10000,50))
    with pytest.raises(ValueError,match="unavailable"):
        policy.on_order_event(context(EXIT+MS,{0:0,3:bad,4:0}))
    assert policy.issued is False


def test_exit_policy_does_not_backdate_late_decision():
    with pytest.raises(ValueError,match="backdating"):
        PairExitPolicy(PairExitSetup(0,1,10000,50)).on_order_event(context(EXIT+2*MS,{0:0,3:1,4:0}))


def test_exit_policy_rejects_pending_reservation_and_invalid_setup():
    policy=PairExitPolicy(PairExitSetup(0,1,10000,50))
    with pytest.raises(ValueError,match="reservation"):
        policy.on_order_event(context(EXIT+MS,{0:0,1:1,3:10000,4:0}))
    assert not policy.issued
    for changes in ({"short_symbol":True},{"short_currency":2},
                    {"maximum_buyback_lots":0},{"quantity_count_per_lot":100}):
        with pytest.raises(ValueError):
            PairExitSetup(**(dict(short_symbol=0,short_currency=1,
                                 quantity_count_per_lot=10000,maximum_buyback_lots=50)|changes))


def test_adverse_removes_buyback_quote_but_keeps_debt_and_unchanged_recipe():
    base=make_pair_pilot(trending());adverse=make_pair_pilot(trending(),"adverse")
    assert base.policy_setup==adverse.policy_setup and base.principal_count==adverse.principal_count
    assert base.request.order_bundle.instruments==adverse.request.order_bundle.instruments
    assert len(base.request.order_bundle.opportunities)==4 and len(adverse.request.order_bundle.opportunities)==3
    assert base.request.order_bundle.package_bundle==adverse.request.order_bundle.package_bundle
    assert base.request.carry_bundle==adverse.request.carry_bundle
