"""Independent literal currency-flow oracles on actual public-family fills."""
from dataclasses import replace
from fractions import Fraction

import pytest

from tests.packages_q12111.test_public_packages import triangle
from .support import balances, run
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
