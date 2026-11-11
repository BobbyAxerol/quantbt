"""The 24 frozen Q121-16.5 cold cases; no execution-capability claims."""

import pytest

from cold_fixtures import (
    algorithm_task, bracket, definition, fee, fee_profile, instrument, order_bundle,
    package_bundle, package_plan, package_quote, package_risk_update, package_trade,
    place, profile, profit_target,
)


def test_oco_invalid():
    with pytest.raises(ValueError, match="^oco must be one of"):
        bracket(oco="auto")


def test_oco_fill():
    assert bracket(oco="fill").oco == "fill"


def test_oco_trigger():
    assert bracket(oco="trigger").oco == "trigger"


def test_source_invalid():
    with pytest.raises(ValueError, match="^source must be one of"):
        bracket(source="future")


def test_activation_invalid():
    with pytest.raises(ValueError, match="^activation must be one of"):
        bracket(activation="guess")


def test_deadline_invalid():
    with pytest.raises(ValueError, match="^task times require"):
        algorithm_task(starts_at=0, submit_at=2, deadline_at=1)


def test_action_budget_invalid():
    with pytest.raises(ValueError, match="^maximum_actions must be in"):
        algorithm_task(maximum_actions=0)


def test_split_capacity():
    targets = tuple(profit_target(ticks) for ticks in (105, 110, 115))
    task = algorithm_task(policy=bracket(take_profits=targets))
    with pytest.raises(ValueError, match="^split protection exceeds command batch capacity"):
        order_bundle(task=task, profile=profile(maximum_commands_per_callback=4))


def test_maker_base_fee():
    binding = instrument(maker_fees=(fee(),))
    with pytest.raises(ValueError, match="^spot protection with base-denominated fees"):
        order_bundle(task=algorithm_task(), instruments=(binding,))


def test_taker_base_fee():
    binding = instrument(taker_fees=(fee(),))
    with pytest.raises(ValueError, match="^spot protection with base-denominated fees"):
        order_bundle(task=algorithm_task(), instruments=(binding,))


def test_minimum_base_fee():
    binding = instrument(taker_fees=(fee(rate="0", minimum_count=1),))
    with pytest.raises(ValueError, match="^spot protection with base-denominated fees"):
        order_bundle(task=algorithm_task(), instruments=(binding,))


def test_quote_fee_positive():
    quote_fee = fee(currency=0, basis="quote_notional", rate="0", minimum_count=1)
    task = algorithm_task()
    bundle = order_bundle(task=task, instruments=(instrument(taker_fees=(quote_fee,)),))
    assert bundle.instruments[0].taker_fees == (quote_fee,)
    assert bundle.algorithm_bundle.tasks == (task,)


def test_definition_base_fee():
    initial = instrument()
    updated = instrument(definition_revision=2, taker_fees=(fee(),))
    revision = definition(updated)
    assert initial.maker_fees == initial.taker_fees == ()
    with pytest.raises(ValueError, match="^spot protection with base-denominated fees"):
        order_bundle(task=algorithm_task(), instruments=(initial,), definition_events=(revision,))


def test_scheduled_base_fee():
    scheduled = fee_profile(maker_fees=(fee(),))
    with pytest.raises(ValueError, match="^spot protection with base-denominated fees"):
        order_bundle(task=algorithm_task(), fee_profiles=(scheduled,))


def test_scheduled_minimum_base_fee():
    scheduled = fee_profile(taker_fees=(fee(rate="0", minimum_count=1),))
    with pytest.raises(ValueError, match="^spot protection with base-denominated fees"):
        order_bundle(task=algorithm_task(), fee_profiles=(scheduled,))


def test_zero_base_fee():
    zero_fee = fee(rate="0", minimum_count=0)
    task = algorithm_task()
    bundle = order_bundle(task=task, instruments=(instrument(taker_fees=(zero_fee,)),))
    assert bundle.instruments[0].taker_fees == (zero_fee,)
    assert bundle.algorithm_bundle.tasks == (task,)


def test_disjoint_namespaces():
    task = algorithm_task()
    packages = package_bundle()
    bundle = order_bundle(task=task, package_bundle=packages)
    assert bundle.package_bundle is packages
    assert bundle.algorithm_bundle.tasks == (task,)


def test_command_namespace_overlap():
    task = algorithm_task(command_id_base=1034)
    packages = package_bundle()
    with pytest.raises(ValueError, match="^package overlaps execution-algorithm namespace$"):
        order_bundle(task=task, package_bundle=packages)


def test_order_namespace_overlap():
    task = algorithm_task(template=place(order_id=1003), command_id_base=2000)
    packages = package_bundle()
    with pytest.raises(ValueError, match="^package overlaps execution-algorithm namespace$"):
        order_bundle(task=task, package_bundle=packages)


def test_package_unbound_symbol():
    plan = package_plan(nodes=(package_trade(command=place(
        command_id=1000, order_id=1000, task_id=10, symbol=1,
    )),))
    packages = package_bundle(plan=plan)
    with pytest.raises(ValueError, match="^package trade symbol must bind an order instrument$"):
        order_bundle(package_bundle=packages)


def test_package_start_before_setup():
    packages = package_bundle(plan=package_plan(starts_at=1))
    with pytest.raises(ValueError, match="^package starts before order setup$"):
        order_bundle(started_at=2, package_bundle=packages)


def test_quote_before_setup():
    plan = package_plan(starts_at=2, policy="modeled_rfq", net_limit_count=500, net_currency=0)
    packages = package_bundle(plan=plan, quotes=(package_quote(),))
    with pytest.raises(ValueError, match="^package observation precedes order setup$"):
        order_bundle(started_at=2, package_bundle=packages)


def test_risk_before_setup():
    packages = package_bundle(plan=package_plan(starts_at=2),
                              risk_updates=(package_risk_update(),))
    with pytest.raises(ValueError, match="^package observation precedes order setup$"):
        order_bundle(started_at=2, package_bundle=packages)


def test_nested_algorithm_trade():
    task = algorithm_task()
    with pytest.raises(TypeError, match="^command must be a OrderExecutionCommand record$"):
        package_trade(command=task)
