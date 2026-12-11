"""Independent near-maintenance oracle for admitted signed currency portfolios."""

from fractions import Fraction
from itertools import permutations

import pytest

from quantbt.core.financial_replay import FinancialCurrency, FinancialInstrument
from quantbt.core.risk import MarginParameters
from tests.risk_q12107.support import actual, profile, public, request


@pytest.mark.parametrize("small_count", [1, 2, 3])
def test_signed_currency_permutation_keeps_nav_and_maintenance_shortfall(small_count):
    large_count = 20_000_000_000_000_000
    assets = (
        (large_count, 0, 0, 0, 0, 0, 0),
        (0, 0, 0, large_count, 0, 0, 0),
        (small_count, 0, 0, 0, 0, 0, 0),
    )
    currency = FinancialCurrency(".5", principal_limit=large_count)
    oracle = sum(Fraction(row[0] - row[3], 2) for row in assets)
    requirement = Fraction(1)
    for ordering in permutations(assets):
        result, risk = public(request(
            fx=(1., 1., 1.), currencies=(currency,) * 3, marks=(4.,),
            instruments=(FinancialInstrument(0, "1"),),
            opening_balances=tuple((0, index, row) for index, row in enumerate(ordering)),
            opening_positions=((0, 0, 1, 4., 0),),
            profiles=(profile(currencies=3, margin=MarginParameters(.25, .25)),),
        ))
        unit = actual(risk)
        assert result.nav == unit["nav"] == float(oracle), ordering
        assert unit["eligible_collateral"] == float(oracle), ordering
        assert unit["maintenance_margin"] == float(requirement)
        assert unit["maintenance_shortfall"] == float(max(0, requirement - oracle)), ordering
        assert result.native.posting_count == 0


def test_currency_sort_cannot_publish_a_nonfinite_report():
    with pytest.raises((RuntimeError, ValueError), match="[Oo]verflow"):
        public(request(
            fx=(1., 1e308),
            opening_balances=((0, 1, (200, 0, 0, 0, 0, 0, 0)),),
        ))
