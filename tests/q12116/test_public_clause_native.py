"""Actual native public controls; source-only gates must not execute this file."""
import pytest

from tests.q12116 import public_clause_fixtures as fixtures
from tests.q12116.public_clause_oracle import check


@pytest.mark.parametrize('case', ['C01Q', 'C01E', 'C02'])
def test_fixed_public_lattice_multiplier_and_twap(case):
    result, callback_rows = fixtures.execute(case)
    check(result, case, callback_rows)


def test_fixed_public_callback_frontier_and_future_price_mutation():
    rows = []
    for case in ('C03', 'C04'):
        result, callback_rows = fixtures.execute(case)
        rows.append(check(result, case, callback_rows))
    assert rows[0]['prefix_before12'] == rows[1]['prefix_before12']
