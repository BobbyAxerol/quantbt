"""Public atomic/RFQ oracles, authored for MAIN to execute on its exact build.

Template lots are per package unit. All currency and quantity quanta here are
0.0001, so a lot is one native base count, not one whole asset. These funded
spot fixtures do not certify the separate joint scenario-risk acceptance gate.
"""
from dataclasses import replace

import pytest

from quantbt.core.order_execution import OrderExecutionFee, OrderExecutionScheduledCommand
from quantbt.core.package_events import PackageQuote
from quantbt.core.package_execution import PackageExecutionBundle, PackagePlan, PackageTrade
from tests.packages_q12111.test_public_packages import (
    balances, command, instrument, opportunity, request, rows, run,
)


ZERO = (0, 0, 0, 0, 0, 0, 0)
OPENING = ((0, 0, (1_000_000, 0, 0, 0, 0, 0, 0)),
           (0, 2, (100, 0, 0, 0, 0, 0, 0)))


def atomic_request(*, policy="modeled_rfq", target=5, capacity=2, parent_fok=False,
                   prices=(10, 8), net_limit=-4, net_price=-4, fees=(),
                   fees_included=True, locus="native", feedback=0, as_of=40,
                   opportunities=(), opening=OPENING, quote_changes=None):
    nodes = (
        PackageTrade(node_id=1, command=command(0, 0, 1, 2, price=prices[0], tif="fok")),
        PackageTrade(node_id=2, command=command(1, 1, -1, 3, price=prices[1], tif="fok")),
    )
    plan = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=10,
                       deadline_at=90, policy=policy, locus=locus, nodes=nodes,
                       target_units=target, net_limit_count=net_limit, net_currency=0,
                       fees_included=fees_included)
    quotes = ()
    if policy != "sim_account_atomic":
        fields = dict(event_id=80_001, source_id=80_001, source_sequence=0,
                      economic_at=5, available_at=5, received_at=5, quote_id=77,
                      profile_revision=1, account=0, package_id=1, firm=True,
                      revoked=False, valid_until=80, minimum_units=1,
                      maximum_units=capacity, net_currency=0, net_price_count=net_price,
                      fees_included=fees_included, ratios=(2, -3), prices=prices,
                      parent_fok=parent_fok)
        fields.update(quote_changes or {})
        quotes = (PackageQuote(**fields),)
    value = request((plan,), (instrument(0, 1, 0, fees), instrument(1, 2, 0, fees)),
                    opportunities, balances=opening, feedback=feedback, as_of=as_of)
    return replace(value, order_bundle=replace(value.order_bundle,
        package_bundle=PackageExecutionBundle(plans=(plan,), quotes=quotes)))


def with_quotes(value, quotes):
    return replace(value, order_bundle=replace(value.order_bundle,
        package_bundle=replace(value.order_bundle.package_bundle, quotes=quotes)))


def assert_account(result, quote, first, second):
    actual = balances(result)
    expected = {(0, 0): (quote, 0, 0, 0, 0, 0, 0),
                (0, 1): (first, 0, 0, 0, 0, 0, 0),
                (0, 2): (second, 0, 0, 0, 0, 0, 0)}
    assert set(actual) <= set(expected)
    for key, counts in expected.items():
        assert actual.get(key, ZERO) == counts
    output = result.native.order_execution.packages
    repeated = {tuple(identity[key] for key in ("account", "currency")):
                tuple(counts[key] for key in ("available", "reserved", "locked",
                                              "principal", "interest", "receivable", "payable"))
                for identity, counts in zip(rows(output, "balance_ids"),
                                            rows(output, "balance_counts"), strict=True)}
    assert repeated == actual  # Package rows reference one account, not another wallet.


def assert_portion(result, units, *, target=5):
    execution = result.native.order_execution
    output = execution.packages
    package = rows(output, "package_values")[0]
    assert package["target_units"] == target
    assert package["actual_matched_units"] == units
    assert package["known_matched_units"] == units
    assert rows(output, "package_flags")[0]["quantity_complete"] == (units == target)
    leg_rows = dict(zip((row["node_id"] for row in rows(output, "leg_ids")),
                        rows(output, "leg_values"), strict=True))
    for node, count in ((1, 2 * units), (2, 3 * units)):
        assert leg_rows[node]["requested_count"] == count
        assert leg_rows[node]["actual_filled_count"] == count
        assert leg_rows[node]["actual_fill_lots"] == count
        assert leg_rows[node]["working_count"] == 0
        assert leg_rows[node]["pending_count"] == 0
    if units:
        signed = {identity["order_id"]: quantity["actual_fill_lots"] * int(side)
                  for identity, quantity, side in zip(rows(execution, "order_ids"),
                      rows(execution, "order_quantities"), execution.order_sides, strict=True)}
        assert signed[100_000] == 2 * units
        assert signed[200_000] == -3 * units


def trace_times(result, kind):
    output = result.native.order_execution.packages
    return [row["at"] for found, row in zip(output.trace_kinds,
            rows(output, "trace_values"), strict=True) if found == kind]


@pytest.mark.parametrize("policy", ["modeled_rfq", "modeled_native_spread"])
def test_matched_portion_keeps_two_three_ratios_and_parent_remainder(policy):
    result = run(atomic_request(policy=policy))
    # 4 lots bought at 10 debit 40; 6 sold at 8 credit 48. Target remains 5 units.
    assert_account(result, 1_000_008, 4, 94)
    assert_portion(result, 2)
    assert result.native.order_execution.original_fill_count == 2
    assert not rows(result.native.order_execution.packages, "package_flags")[0]["lifecycle_complete"]


@pytest.mark.parametrize("capacity,units,cash,first,second", [
    (2, 0, 1_000_000, 0, 100),
    (5, 5, 1_000_020, 10, 85),
])
def test_parent_fok_requires_all_five_units(capacity, units, cash, first, second):
    result = run(atomic_request(parent_fok=True, capacity=capacity))
    assert_account(result, cash, first, second)
    assert_portion(result, units)
    assert result.native.order_execution.original_fill_count == (2 if units else 0)
    assert bool(trace_times(result, "ATOMIC_COMMITTED")) == bool(units)


@pytest.mark.parametrize("prices,net_price,limit,filled", [
    ((10, 8), -4, -4, True),
    ((10, 8), -4, -3, True),
    ((10, 8), -4, -5, False),
    ((12, 7), 3, 3, True),
    ((12, 7), 3, 2, False),
])
def test_signed_net_limit_is_not_an_absolute_spread_price(prices, net_price, limit, filled):
    result = run(atomic_request(prices=prices, net_price=net_price, net_limit=limit))
    if filled:
        assert_account(result, 1_000_000 - 2 * net_price, 4, 94)
        assert_portion(result, 2)
    else:
        assert_account(result, 1_000_000, 0, 100)
        assert_portion(result, 0)
        assert trace_times(result, "ATOMIC_REJECTED")
        assert result.native.order_execution.order_count == 0


@pytest.mark.parametrize("rate,net_price,cash", [
    ("-0.0001", -9, 1_000_018),
    ("0.0001", 1, 999_998),
])
def test_signed_native_fees_and_rebates_are_in_the_net_limit(rate, net_price, cash):
    fee = OrderExecutionFee(currency=0, basis="native_per_lot", rate=rate, minimum_count=0)
    result = run(atomic_request(fees=(fee,), net_price=net_price, net_limit=net_price))
    assert_account(result, cash, 4, 94)
    assert_portion(result, 2)
    execution = result.native.order_execution
    actual_fees = rows(execution, "report_fee_counts")
    assert sorted(row["count"] for row in actual_fees) == ([-6, -4] if rate[0] == "-" else [4, 6])
    rejected = run(atomic_request(fees=(fee,), net_price=net_price, net_limit=net_price - 1))
    assert_account(rejected, 1_000_000, 0, 100)
    assert rejected.native.order_execution.original_fill_count == 0


def test_fee_excluded_limit_never_excludes_actual_ledger_fee_debits():
    fee = OrderExecutionFee(currency=0, basis="native_per_lot", rate="0.0001", minimum_count=0)
    result = run(atomic_request(fees=(fee,), fees_included=False))
    # Principal net credit 8 still incurs ten actual native fee counts.
    assert_account(result, 999_998, 4, 94)
    assert_portion(result, 2)


def test_quote_net_price_must_reconcile_with_actual_leg_allocations():
    result = run(atomic_request(net_price=-5))
    # 10/8 allocations produce -4 per unit, not the promised -5. No extra
    # credit posting may be invented to make those inconsistent facts agree.
    assert_account(result, 1_000_000, 0, 100)
    assert_portion(result, 0)
    assert result.native.order_execution.original_fill_count == 0
    assert trace_times(result, "ATOMIC_REJECTED")


@pytest.mark.parametrize("changes", [
    {"firm": False},
    {"revoked": True},
    {"valid_until": 10},  # Half-open validity: expiry equals the decision frontier.
    {"minimum_units": 3, "maximum_units": 3},
    {"economic_at": 50, "available_at": 50, "received_at": 50},
])
def test_ineligible_quotes_are_not_executable_liquidity(changes):
    result = run(atomic_request(target=2, quote_changes=changes))
    assert_account(result, 1_000_000, 0, 100)
    assert_portion(result, 0, target=2)
    assert result.native.order_execution.original_fill_count == 0
    assert not trace_times(result, "ATOMIC_COMMITTED")


@pytest.mark.parametrize("locus,known_at", [("native", 10), ("client", 20)])
def test_quote_receipt_clock_is_distinct_from_native_availability(locus, known_at):
    value = atomic_request(locus=locus, quote_changes={"received_at": 20})
    before = run(replace(value, as_of=15))
    if locus == "native":
        assert_account(before, 1_000_008, 4, 94)
    else:
        assert_account(before, 1_000_000, 0, 100)
        assert before.native.order_execution.order_count == 0
    result = run(value)
    assert_account(result, 1_000_008, 4, 94)
    assert trace_times(result, "ATOMIC_COMMITTED") == [known_at]


def test_client_quote_request_is_rechecked_against_native_revocation():
    value = atomic_request(locus="client", quote_changes={"received_at": 12}, feedback=2)
    original = value.order_bundle.package_bundle.quotes[0]
    revoked = replace(original, event_id=80_002, source_sequence=1,
                      economic_at=8, available_at=8, received_at=20, revoked=True,
                      causes=(original.event_id,))
    result = run(with_quotes(value, (original, revoked)))
    assert_account(result, 1_000_000, 0, 100)
    assert trace_times(result, "ATOMIC_REJECTED")
    assert not trace_times(result, "ATOMIC_COMMITTED")


@pytest.mark.parametrize("locus", ["native", "client"])
def test_one_quote_capacity_is_shared_across_duplicate_facts_and_later_wakes(locus):
    value = atomic_request(locus=locus, feedback=2, opportunities=(
        opportunity(0, 0, 1, 15, 10, 100), opportunity(1, 1, -1, 25, 8, 100)))
    quote = value.order_bundle.package_bundle.quotes[0]
    result = run(with_quotes(value, (quote, quote)))
    assert_account(result, 1_000_008, 4, 94)
    assert_portion(result, 2)
    assert result.native.order_execution.original_fill_count == 2
    assert len(trace_times(result, "ATOMIC_COMMITTED")) == 1


@pytest.mark.parametrize("shortfall", ["liquidity", "inventory"])
def test_sim_account_atomic_rolls_back_first_leg_when_second_leg_is_insufficient(shortfall):
    inventory = 100 if shortfall == "liquidity" else 2
    capacity = 2 if shortfall == "liquidity" else 3
    opening = ((0, 0, OPENING[0][2]), (0, 2, (inventory, 0, 0, 0, 0, 0, 0)))
    value = atomic_request(policy="sim_account_atomic", target=1, opening=opening,
        opportunities=(opportunity(0, 0, 1, 5, 10, 2), opportunity(1, 1, -1, 5, 8, capacity)))
    result = run(value)
    assert_account(result, 1_000_000, 0, inventory)
    assert_portion(result, 0, target=1)
    execution = result.native.order_execution
    assert (execution.command_count, execution.order_count, execution.report_count,
            execution.original_fill_count) == (0, 0, 0, 0)
    assert trace_times(result, "ATOMIC_REJECTED")


def test_sim_atomic_failure_does_not_undo_an_independently_committed_fill():
    value = atomic_request(policy="sim_account_atomic", target=1, opportunities=(
        opportunity(0, 0, 1, 5, 10, 3), opportunity(1, 1, -1, 5, 8, 2)))
    independent = OrderExecutionScheduledCommand(command=command(9, 0, 1, 1, price=10),
        event_id=90_001, source_id=90_001, source_sequence=0,
        economic_at=3, available_at=3, received_at=3)
    value = replace(value, order_bundle=replace(value.order_bundle, scheduled_commands=(independent,)))
    result = run(value)
    assert_account(result, 999_990, 1, 100)
    assert_portion(result, 0, target=1)
    assert result.native.order_execution.original_fill_count == 1
    assert result.native.order_execution.order_count == 1


def test_private_firm_quote_neither_consumes_public_depth_nor_uses_its_prices():
    value = atomic_request(opportunities=(opportunity(0, 0, 1, 5, 1, 4),
                                         opportunity(1, 1, -1, 5, 100, 6)))
    independent = OrderExecutionScheduledCommand(command=command(9, 0, 1, 4, price=1),
        event_id=90_001, source_id=90_001, source_sequence=0,
        economic_at=20, available_at=20, received_at=20)
    value = replace(value, order_bundle=replace(value.order_bundle, scheduled_commands=(independent,)))
    result = run(value)
    # Quote legs use 10/8 (credit 8); the later public buy spends four at price 1.
    assert_account(result, 1_000_004, 8, 94)
    assert_portion(result, 2)
    assert result.native.order_execution.original_fill_count == 3


def test_net_credit_package_does_not_create_gross_spendable_funds():
    opening = ((0, 0, ZERO), OPENING[1])
    result = run(atomic_request(opening=opening))
    # Final credit 8 cannot pre-fund the first leg's actual debit of 40.
    assert_account(result, 0, 0, 100)
    assert_portion(result, 0)
    assert result.native.order_execution.original_fill_count == 0
    assert trace_times(result, "ATOMIC_REJECTED")


@pytest.mark.parametrize("changes", [
    {"account": 1}, {"profile_revision": 2}, {"net_currency": 1},
    {"fees_included": False}, {"ratios": (2, 3)},
])
def test_quote_scope_and_signed_ratios_must_bind_the_plan(changes):
    with pytest.raises(ValueError, match="quote"):
        atomic_request(quote_changes=changes)


def test_quote_commit_provenance_is_actual_not_a_requested_quote():
    result=run(atomic_request())
    commits=result.summary()["packages"]["atomic_commits"]
    assert len(commits)==1
    assert commits[0]["quote_id"]==77
    assert commits[0]["actual_units"]==2
    assert commits[0]["source_event_id"]>=1<<57
    rejected=run(atomic_request(quote_changes={"firm":False}))
    assert rejected.summary()["packages"]["atomic_commits"]==[]
