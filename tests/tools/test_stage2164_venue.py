"""Literal pure venue expectations, not a native fill/account certificate."""
from dataclasses import FrozenInstanceError, replace
from fractions import Fraction
from hashlib import sha256
from types import SimpleNamespace

import pytest

from tools.q121_runtime.spot164_facts import Bar, SpotMarket, START, HOUR, DAY, MS
from tools.q121_runtime.stage2164_venue import (
    DailyBar, DailyMarket, VenueExitPolicy, VenueExitSetup, VenuePilot,
    OPENING, ENTRY, EXIT, END, Q, MAXIMUM_EVENTS,
    make_venue_pilot, inspect_venue,
)


def sources(binance="3000", okx="3010"):
    hourly = tuple(Bar(at, binance, binance, i, sha256(str(at).encode()).hexdigest())
        for i, at in enumerate(range(START - DAY, EXIT + HOUR, HOUR)))
    daily = tuple(DailyBar(at, okx, okx, i, sha256(("okx" + str(at)).encode()).hexdigest())
        for i, at in enumerate(range(START - DAY, EXIT + DAY, DAY)))
    return SpotMarket((("ETHUSDT", hourly),)), DailyMarket(daily)


def hourly_change(market, at, **changes):
    return SpotMarket((("ETHUSDT", tuple(replace(row, **changes) if row.opened_at == at else row
        for row in market.rows["ETHUSDT"].values())),))


def daily_change(daily, at, **changes):
    return DailyMarket(replace(row, **changes) if row.opened_at == at else row for row in daily.rows)


@pytest.mark.parametrize("scenario", ["base", "adverse"])
@pytest.mark.parametrize("binance,okx,sides", [("3000", "3010", (1, -1)), ("3020", "3000", (-1, 1))])
def test_fixed_request_accounts_fees_clocks_and_bounds(scenario, binance, okx, sides):
    market, daily = sources(binance, okx)
    pilot = make_venue_pilot(market, daily, scenario)
    result = inspect_venue(market, daily, pilot)
    assert result["status"] == "PASS_VENUE_PURE_NOT_EXECUTED", result
    request = pilot.request
    assert request.accounts == (0, 1)
    assert request.as_of == END and request.observation_plan.opening_at == OPENING
    packages = request.order_bundle.package_bundle
    assert tuple(p.nodes[0].command.side for p in packages.plans) == sides
    assert [p.account for p in packages.plans] == [0, 1]
    assert all(p.nodes[0].command.demand_count == 100 for p in packages.plans)
    assert all(len(p.nodes) == 1 and p.nodes[0].not_before == ENTRY + 2 * MS
        and p.nodes[0].resource is None and p.deadline_at == ENTRY + 3 * MS
        for p in packages.plans)
    assert request.order_bundle.decision_times == (OPENING, EXIT + MS)
    assert result["input_mode"] == pilot.input_mode == "strategy"
    assert isinstance(pilot, VenuePilot) and result["trade_nodes"] == 2
    assert result["opportunities"] == (4 if scenario == "base" else 3)
    snapshots = MAXIMUM_EVENTS + len(request.observation_plan.grid_times) + 2
    assert result["conditional_snapshots_bound"] == snapshots
    assert result["conditional_cells_bound"] == snapshots * 8
    assert result["conditional_history_numeric_bytes_bound"] == snapshots * 484 + 32
    for binding in request.order_bundle.instruments:
        assert binding.taker_fees[0].rate == "0.0004"
        assert binding.taker_fees[0].currency == 0


def test_opening_nav_exactly_twenty_thousand_with_common_binance_mark():
    market, daily = sources()
    request = make_venue_pilot(market, daily).request
    wallets = {(a, c): buckets[0] for a, c, buckets in request.opening_balances}
    assert wallets == {(0, 0): 7000 * Q, (0, 1): Q, (1, 0): 7000 * Q, (1, 1): Q}
    assert sum(Fraction(wallets[a, 0], Q) + Fraction(wallets[a, 1], Q) * 3000 for a in (0, 1)) == 20_000
    assert request.fx[1].value == 3000 and request.fx[1].available_at == OPENING
    assert request.fx[1].economic_at == START
    assert len(request.order_bundle.initial_risk.profiles) == 2


def test_tie_abstains_and_reports_existing_empty_package_limit():
    market, daily = sources(okx="3000")
    with pytest.raises(ValueError, match="UNSUPPORTED_EMPTY_VENUE_PACKAGE: tie abstains"):
        make_venue_pilot(market, daily)
    active_market, active_daily = sources()
    bindings = make_venue_pilot(active_market, active_daily).policy_setup.bindings
    assert VenueExitPolicy(VenueExitSetup(bindings, (0, 0))).on_order_event(exit_context()) == ()


@pytest.mark.parametrize("field", ["opening", "closing", "row_hash"])
def test_future_mutation_cannot_change_prefix_direction_bands_or_opening_nav(field):
    market, daily = sources()
    before = make_venue_pilot(market, daily)
    change = {field: "b" * 64 if field == "row_hash" else "3100"}
    changed = daily_change(daily, EXIT, **change)
    after = make_venue_pilot(market, changed)
    assert before.decisions == after.decisions
    assert before.request.opening_balances == after.request.opening_balances
    assert before.request.order_bundle.instruments == after.request.order_bundle.instruments
    assert before.request.order_bundle.package_bundle == after.request.order_bundle.package_bundle
    assert before.policy_setup == after.policy_setup
    assert daily.identity != changed.identity
    hourly = hourly_change(market, EXIT, **change)
    assert make_venue_pilot(hourly, daily).decisions == before.decisions


def test_adverse_missing_leg_does_not_remove_successful_local_plan():
    market, daily = sources()
    base = make_venue_pilot(market, daily)
    adverse = make_venue_pilot(market, daily, "adverse")
    assert adverse.request.order_bundle.package_bundle == base.request.order_bundle.package_bundle
    quotes = adverse.request.order_bundle.opportunities
    assert not any(q.symbol == 1 and q.economic_at == ENTRY for q in quotes)
    assert any(q.symbol == 0 and q.economic_at == ENTRY for q in quotes)
    assert all(q.lots == 25 for q in quotes if q.economic_at == EXIT)
    for plan in adverse.request.order_bundle.package_bundle.plans:
        assert len(plan.nodes) == 1 and plan.nodes[0].command.account == plan.account
    commands = adverse.new_strategy().on_order_event(exit_context(eth=(Q + 1_000_000, Q)))
    assert len(commands) == 1 and commands[0].account == 0 and commands[0].side == -1
    assert commands[0].demand_count == 100


def exit_context(*, at=EXIT + MS, eth=(Q, Q), cash=(7000 * Q, 7000 * Q), overrides=None):
    values = {(account, currency, bucket): count
        for account in (0, 1) for currency, amount in ((0, cash[account]), (1, eth[account]))
        for bucket, count in ((0, amount), (1, 0))}
    values.update(overrides or {})
    return SimpleNamespace(received_at=at,
        known_balance_count=lambda account, currency, bucket: values.get((account, currency, bucket)))


def test_exit_reverses_actual_partial_inventory_not_sale_proceeds():
    market, daily = sources()
    pilot = make_venue_pilot(market, daily)
    policy = pilot.new_strategy()
    assert policy.on_order_event(exit_context(at=EXIT)) == ()
    commands = policy.on_order_event(exit_context(eth=(Q + 70_000, Q - 30_000)))
    assert [(c.account, c.symbol, c.side, c.demand_count) for c in commands] == [(0, 0, -1, 7), (1, 1, 1, 3)]
    assert all(c.demand_unit == "lots" and c.style == "market" and c.tif == "ioc" for c in commands)
    assert policy.on_order_event(exit_context(eth=(Q + 1_000_000, Q - 1_000_000))) == ()
    assert policy.issued and not pilot.new_strategy().issued


def test_full_sell_entry_is_fully_reversed_with_local_prefunded_cash():
    market, daily = sources()
    commands = make_venue_pilot(market, daily).new_strategy().on_order_event(
        exit_context(eth=(Q + 1_000_000, Q - 1_000_000)))
    assert [(c.account, c.side, c.demand_count) for c in commands] == [(0, -1, 100), (1, 1, 100)]
    assert len({c.command_id for c in commands}) == len({c.order_id for c in commands}) == 2
    entry_ids = {p.nodes[0].command.command_id for p in make_venue_pilot(market, daily).request.order_bundle.package_bundle.plans}
    assert not entry_ids.intersection(c.command_id for c in commands)


@pytest.mark.parametrize("binance,okx", [("3000", "3010"), ("3020", "3000")])
def test_exit_caps_original_target_and_floors_actual_inventory_dust(binance, okx):
    market, daily = sources(binance, okx)
    pilot = make_venue_pilot(market, daily)
    changes = tuple(side * amount for side, amount in zip(pilot.policy_setup.entry_sides, (1_200_001, 79_999), strict=True))
    commands = pilot.new_strategy().on_order_event(exit_context(eth=tuple(Q + d for d in changes)))
    assert [c.demand_count for c in commands] == [100, 7]
    assert [c.side for c in commands] == [-s for s in pilot.policy_setup.entry_sides]


def test_exit_buy_uses_only_local_fee_inclusive_headroom():
    market, daily = sources()
    pilot = make_venue_pilot(market, daily)
    commands = pilot.new_strategy().on_order_event(exit_context(eth=(Q, Q - 1_000_000), cash=(7000 * Q, Q)))
    assert len(commands) == 1 and commands[0].account == 1 and commands[0].demand_count == 2
    assert pilot.new_strategy().on_order_event(exit_context(eth=(Q, Q - 1_000_000), cash=(7000 * Q, 0))) == ()
    commands = pilot.new_strategy().on_order_event(exit_context(
        eth=(Q, Q - 1_000_000), cash=(7000 * Q, 3_764_005_000 - 1)))
    assert commands[0].demand_count == 99


def test_exit_two_thousand_quote_cap_is_not_other_account_cash():
    # A larger frozen band isolates the finite exit budget from the 100-lot cap.
    market, daily = sources()
    pilot = make_venue_pilot(market, daily)
    bindings = tuple(replace(binding, upper_price_ticks=37_500_000)
        for binding in pilot.policy_setup.bindings)
    setup = VenueExitSetup(bindings, (1, -1))
    commands = VenueExitPolicy(setup).on_order_event(exit_context(
        eth=(Q, Q - 1_000_000), cash=(7000 * Q, 7000 * Q)))
    assert commands[0].demand_count == 53


@pytest.mark.parametrize("bad", [None, -1, True, 1.0])
@pytest.mark.parametrize("currency,bucket", [(1, 0), (1, 1), (0, 0), (0, 1)])
def test_exit_unknown_balance_is_error_not_zero(bad, currency, bucket):
    market, daily = sources()
    policy = make_venue_pilot(market, daily).new_strategy()
    with pytest.raises(ValueError, match="unavailable"):
        policy.on_order_event(exit_context(eth=(Q + 10_000, Q), overrides={(0, currency, bucket): bad}))
    assert not policy.issued


@pytest.mark.parametrize("currency", [0, 1])
def test_exit_rejects_reserved_balances_before_any_command(currency):
    market, daily = sources()
    policy = make_venue_pilot(market, daily).new_strategy()
    with pytest.raises(ValueError, match="reserved"):
        policy.on_order_event(exit_context(eth=(Q + 10_000, Q), overrides={(0, currency, 1): 1}))
    assert not policy.issued


def test_exit_missed_clock_and_wrong_direction_fail_without_backdating():
    market, daily = sources()
    pilot = make_venue_pilot(market, daily)
    with pytest.raises(ValueError, match="no backdating"):
        pilot.new_strategy().on_order_event(exit_context(at=EXIT + 2 * MS))
    with pytest.raises(ValueError, match="conflicts"):
        pilot.new_strategy().on_order_event(exit_context(eth=(Q - 10_000, Q)))
    with pytest.raises(FrozenInstanceError):
        pilot.policy_setup.maximum_lots = 101
    assert pilot.new_strategy() is not pilot.new_strategy()


def test_callback_error_never_commits_an_earlier_accounts_commands():
    market, daily = sources()
    policy = make_venue_pilot(market, daily).new_strategy()
    with pytest.raises(ValueError, match="unavailable"):
        policy.on_order_event(exit_context(eth=(Q + 10_000, Q - 10_000), overrides={(1, 0, 0): None}))
    assert not policy.issued
    assert len(policy.on_order_event(exit_context(eth=(Q + 10_000, Q - 10_000)))) == 2


def test_even_unfilled_entry_must_have_terminal_local_reservations():
    market, daily = sources()
    policy = make_venue_pilot(market, daily, "adverse").new_strategy()
    with pytest.raises(ValueError, match="reserved"):
        policy.on_order_event(exit_context(overrides={(1, 0, 1): 1}))
    assert not policy.issued


def test_preflight_rejects_changed_dynamic_policy_setup():
    market, daily = sources()
    pilot = make_venue_pilot(market, daily)
    changed = replace(pilot, policy_setup=replace(pilot.policy_setup, entry_sides=(-1, 1)))
    result = inspect_venue(market, daily, changed)
    assert result["status"] == "BLOCKED" and "exit policy setup" in " ".join(result["reasons"])


def test_local_cash_cannot_be_replaced_by_other_wallet_cash():
    market, daily = sources()
    pilot = make_venue_pilot(market, daily)
    balances = tuple((a, c, (0 if a == 0 and c == 0 else 14000 * Q if a == 1 and c == 0 else b[0], *b[1:]))
        for a, c, b in pilot.request.opening_balances)
    result = inspect_venue(market, daily, replace(pilot, request=replace(pilot.request, opening_balances=balances)))
    assert result["status"] == "BLOCKED" and "local" in " ".join(result["reasons"])


def test_high_prefix_band_is_not_free_spendable_quote():
    market, daily = sources("9999", "9998")
    result = inspect_venue(market, daily, make_venue_pilot(market, daily))
    assert result["status"] == "BLOCKED"
    assert "local fee-inclusive cash" in " ".join(result["reasons"])


@pytest.mark.parametrize("fault", ["band", "fee", "requirements", "account", "risk", "source"])
def test_binding_and_source_mutations_block_before_native(fault):
    market, daily = sources()
    pilot = make_venue_pilot(market, daily)
    request, spec = pilot.request, pilot.spec
    bundle = request.order_bundle
    if fault in ("band", "fee"):
        binding = bundle.instruments[0]
        binding = replace(binding, upper_price_ticks=10**12) if fault == "band" else replace(binding,
            taker_fees=(replace(binding.taker_fees[0], rate="0"),))
        bundle = replace(bundle, instruments=(binding, bundle.instruments[1]))
    elif fault == "requirements":
        with pytest.raises(ValueError, match="packages"):
            replace(spec, domain_requirements=("orders",))
        return
    elif fault == "account":
        with pytest.raises(ValueError, match="custody scopes differ"):
            replace(spec, instruments=(replace(spec.instruments[0], accounts=(1,)), spec.instruments[1]))
        return
    elif fault == "risk":
        risk = bundle.initial_risk
        bundle = replace(bundle, initial_risk=replace(risk, profiles=(risk.profiles[0],)))
    else:
        quote = bundle.opportunities[0]
        bundle = replace(bundle, opportunities=(replace(quote, price_ticks=quote.price_ticks + 1), *bundle.opportunities[1:]))
    result = inspect_venue(market, daily, replace(pilot, spec=spec, request=replace(request, order_bundle=bundle)))
    assert result["status"] == "BLOCKED" and result["reasons"]


def test_future_daily_close_never_supplies_common_risk_or_fx():
    market, daily = sources()
    changed = daily_change(daily, ENTRY, closing="9000")
    before, after = make_venue_pilot(market, daily), make_venue_pilot(market, changed)
    assert before.request == after.request
    for update in before.request.order_bundle.package_bundle.risk_updates:
        price = update.request.frame.fx[1]
        assert price.economic_at + MS == price.available_at == update.available_at
        assert price.available_at < price.economic_at + 2 * MS
    assert all(e.kind == "fx" and e.payload[0] == 1 and e.available_at == e.economic_at + MS
        for e in before.request.carry_bundle.events)


def test_out_of_band_future_open_is_blocked_not_widened():
    market, daily = sources()
    daily = daily_change(daily, ENTRY, opening="5000")
    pilot = make_venue_pilot(market, daily)
    assert pilot.request.order_bundle.instruments[1].upper_price_ticks == 376250
    result = inspect_venue(market, daily, pilot)
    assert result["status"] == "BLOCKED" and "frozen prefix band" in " ".join(result["reasons"])


def test_source_rows_are_immutable_complete_exact_daily_grid():
    _, daily = sources()
    with pytest.raises(FrozenInstanceError):
        daily.identity = "changed"
    with pytest.raises(FrozenInstanceError):
        daily.rows[0].opening = "1"
    for rows in (daily.rows[:-1], daily.rows[::-1], (daily.rows[0],) + daily.rows[:-1]):
        with pytest.raises(ValueError, match="nine chronological"):
            DailyMarket(rows)
    with pytest.raises(ValueError, match="UTC-day"):
        replace(daily.rows[0], opened_at=START + HOUR)
    with pytest.raises(ValueError, match="missing"):
        daily.bar(START + HOUR)
    with pytest.raises(ValueError, match="one ms"):
        daily.view(START)


def test_off_grid_sources_are_not_rounded_and_missing_hour_is_not_filled():
    market, daily = sources()
    bad = daily_change(daily, START, closing="3010.001")
    assert inspect_venue(market, bad, make_venue_pilot(market, bad))["status"] == "BLOCKED"
    missing = SpotMarket((("ETHUSDT", tuple(row for row in market.rows["ETHUSDT"].values()
        if row.opened_at != ENTRY - HOUR)),))
    with pytest.raises(ValueError, match="source row missing"):
        make_venue_pilot(missing, daily)


def test_fee_headroom_is_quote_paid_and_rounded_not_cross_funded():
    market, daily = sources()
    result = inspect_venue(market, daily, make_venue_pilot(market, daily))
    first = result["feasibility"][0]
    assert first["band_buy_cost_count"] == 3_751_500_000
    assert first["local_cash_count"] == 7000 * Q


def test_decision_view_contains_only_completed_close_and_witness():
    market, daily = sources()
    pilot = make_venue_pilot(market, daily)
    assert daily.view(OPENING) == pilot.decisions[1]
    assert daily.view(OPENING)[0].prices[0][1] == START - DAY
    assert daily.view(OPENING)[0].available_at == OPENING
    assert pilot.spec.instruments[0].identity != pilot.spec.instruments[1].identity
    assert tuple(binding.accounts for binding in pilot.spec.instruments) == ((0,), (1,))
    assert "prefunded_partitions" in pilot.spec.domain_requirements
    assert "packages" in pilot.spec.domain_requirements


def test_blocked_report_preserves_stable_preflight_keys():
    market, daily = sources()
    pilot = make_venue_pilot(market, daily)
    good = inspect_venue(market, daily, pilot)
    bad = inspect_venue(market, daily, replace(pilot, decisions=()))
    assert bad["status"] == "BLOCKED" and bad["reasons"]
    assert set(bad) == set(good)


def test_custody_pins_change_full_identity_not_permitted_prefix():
    _, daily = sources()
    pinned = DailyMarket(daily.rows, (("page", "a" * 64),))
    assert pinned.pins == (("page", "a" * 64),)
    assert pinned.identity != daily.identity
    assert pinned.view(OPENING) == daily.view(OPENING)
