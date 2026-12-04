"""Independent literal currency-flow oracles on actual public-family fills."""
from dataclasses import replace
from fractions import Fraction

import pytest

from tests.packages_q12111.test_public_packages import triangle
from quantbt.core.financial_replay import FinancialCurrency
from quantbt.core.order_execution import OrderExecutionFee
from quantbt.core.package_execution import PackagePlan, PackageResource, PackageTrade
from .support import balances, command, opportunity, price, request, run, spot
from .triangle_venues import TransferPolicy, prefunded


@pytest.mark.parametrize("retention", ("score", "compact", "audit"))
@pytest.mark.parametrize("partial", (False, True))
def test_triangle_net_output_reuses_common_owner_through_arbitrage(retention, partial):
    value = replace(triangle(partial=partial), retention=retention)
    result = run(value, family="triangular")
    actual = balances(result)
    assert actual[(0, 0)][0] == (495_000 if partial else 970_299)
    assert actual.get((0, 2), (0,) * 7)[0] == (2_880_600 if partial else 0)
    assert result.native.order_execution.original_fill_count == 3
    assert result.summary()["family"]["family_binding_status"] == "EXECUTED_ON_SHARED_NATIVE_OWNER"


def test_independent_fraction_reference_preserves_fees_and_first_divergence():
    # This reference has no QuantBT imports or replay; exact three-leg arithmetic.
    b = Fraction(100) * 2 * Fraction(99, 100)
    c = b * 3 * Fraction(99, 100)
    a = c / 6 * Fraction(99, 100)
    assert (b, c, a) == (Fraction("198"), Fraction("588.06"), Fraction("97.0299"))
    result = run(triangle(), family="triangular")
    assert Fraction(balances(result)[(0, 0)][0], 10_000) == a


@pytest.mark.parametrize("retention", ("score", "compact", "audit"))
def test_prefunded_venue_books_do_not_duplicate_cash_or_fee(retention):
    result = run(prefunded(retention=retention), family="cross_exchange", partitions={0:"venue-A", 1:"venue-B"})
    actual = balances(result)
    assert actual[(0, 0)][0] == 79_800
    assert actual[(0, 1)][0] == 200
    assert actual[(1, 0)][0] == 20_196
    assert actual[(1, 1)][0] == 0
    assert result.nav == pytest.approx(1199.96, abs=1e-10)
    assert result.native.order_execution.original_fill_count == 2


def test_primary_fill_cannot_prefund_the_other_venue_instantly():
    result = run(prefunded(funded=False), family="cross_exchange", partitions={0:"venue-A", 1:"venue-B"})
    assert result.native.order_execution.original_fill_count == 1
    assert balances(result)[(0, 1)][0] == 200
    assert balances(result).get((1, 1), (0,) * 7)[0] == 0
    assert result.nav == pytest.approx(998.0, abs=1e-10)


def test_transfer_requires_actual_finality_and_received_full_balance():
    strategy = TransferPolicy()
    result = run(prefunded(transfer=True), strategy=strategy, family="cross_exchange",
                 partitions={0:"venue-A", 1:"venue-B"})
    assert (25, 100) in strategy.decisions and (30, 200) in strategy.decisions
    assert strategy.submitted_at == 30  # Receipt itself is an eligible callback.
    assert result.native.order_execution.original_fill_count == 2
    assert balances(result)[(0, 0)][0] == 80_000
    assert balances(result)[(1, 0)][0] == 20_400
    assert result.nav == pytest.approx(1004.0, abs=1e-10)


def test_future_transfer_credit_mutation_cannot_change_prefix_account():
    first = prefunded(transfer=True, as_of=25)
    events = first.carry_bundle.events
    changed = replace(first, carry_bundle=replace(first.carry_bundle,
        events=events[:-1] + (replace(events[-1], payload=(2001, 1)),)))
    a, b = TransferPolicy(), TransferPolicy()
    x = run(first, strategy=a, family="cross_exchange", partitions={0:"venue-A", 1:"venue-B"})
    y = run(changed, strategy=b, family="cross_exchange", partitions={0:"venue-A", 1:"venue-B"})
    assert a.decisions == b.decisions and balances(x) == balances(y)
    assert x.native.order_execution.original_fill_count == y.native.order_execution.original_fill_count == 1


def test_four_currency_cycle_posts_four_actual_net_outputs_with_rounding_dust():
    bindings = tuple(spot(i, base, quote, quantity_quantum="0.0001",
        fees=(OrderExecutionFee(currency=quote if i < 3 else base,
            basis="quote_notional" if i < 3 else "base_quantity", rate="0.01", minimum_count=0),))
        for i, (base, quote) in enumerate(((0, 1), (1, 2), (2, 3), (0, 3))))
    nodes = tuple(PackageTrade(node_id=i + 1, command=command(i, i, -1 if i < 3 else 1,
        1_000_000 if i == 0 else 90_000_000, price=p,
        unit="quote_notional" if i == 3 else "lots"), after=() if i == 0 else (i,),
        resource=None if i == 0 else PackageResource(from_node=i, account=0,
            currency=i, maximum_count=90_000_000)) for i, p in enumerate((2, 3, 4, 24)))
    plan = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=2,
        deadline_at=90, policy="sequential", nodes=nodes, sweep_currency=0)
    value = request((plan,), bindings,
        tuple(opportunity(i, i, -1 if i < 3 else 1, 5 + i * 10, p, 90_000_000)
              for i, p in enumerate((2, 3, 4, 24))), currencies=4,
        cash=1_000_000, fx=(price(1), price(.5), price(1/6), price(1/24)))
    value = replace(value, currencies=(FinancialCurrency("0.0001"),) * 4)
    result = run(value)
    assert result.native.order_execution.original_fill_count == 4
    assert balances(result)[(0, 0)][0] == 960_596
    assert all(balances(result).get((0, i), (0,) * 7)[0] == 0 for i in (1, 2, 3))
    assert result.nav == pytest.approx(96.0596, abs=1e-10)


@pytest.mark.parametrize("fee_currency,basis,opening_a,opening_c,expected_b", (
    (0, "base_quantity", 110, 0, 200),
    (1, "quote_notional", 100, 0, 180),
    (2, "native_per_lot", 100, 10, 200),
))
def test_input_output_and_third_asset_fees_use_physical_currency(
        fee_currency, basis, opening_a, opening_c, expected_b):
    fee = OrderExecutionFee(currency=fee_currency, basis=basis, rate="0.1", minimum_count=0)
    plan = PackagePlan(package_id=1, profile_revision=1, account=0, starts_at=2,
        deadline_at=90, policy="sequential", nodes=(PackageTrade(node_id=1,
            command=command(0, 0, -1, 1, price=2)),))
    value = request((plan,), (spot(0, 0, 1, quantity_quantum="1", fees=(fee,)),),
        (opportunity(0, 0, -1, 5, 2, 1),), opening_balances=(
            (0, 0, (opening_a, 0, 0, 0, 0, 0, 0)), (0, 2, (opening_c, 0, 0, 0, 0, 0, 0))))
    result = run(value)
    assert result.native.order_execution.original_fill_count == 1
    assert balances(result)[(0, 0)][0] == 0
    assert balances(result)[(0, 1)][0] == expected_b
    assert balances(result).get((0, 2), (0,) * 7)[0] == 0
