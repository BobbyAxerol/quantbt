"""A correction can spend exactly the fee backing released by its own base debit."""

import pytest

from tests.algorithms_q12110.test_q12110_public import balances
from tests.q12116.test_native_maintenance_price_grid import _simulate
from tests.q12116.test_shared_fee_currency import books, check
from tests.q12116.test_spot_liability_frontier import replay, view


@pytest.mark.parametrize("route", ["depth", "quote"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize("lost", [1, 3])
@pytest.mark.parametrize("extra", [-1, 0, 1])
def test_revision_fees_and_peer_commitments_settle_together(
    route, reverse, lost, extra
):
    # The first funding credit increases BTC by 3 but does not increase
    # fee collateral. After selling 1 ETH, 9+12 of 22 fee tokens remain held.
    charge = lost + extra
    costs = ((2, lost, 910),) + (((3, charge, 911),) if charge else ())
    if reverse:
        costs = costs[::-1]
    req = books(route, tokens=22, lots=(20, 20), credit="correct", delta=costs)
    prev = _simulate(view(req, 7))
    assert balances(prev)[0, 3][:2] == (0, 21)
    if extra > 0:
        with pytest.raises(ValueError, match="InsufficientSpendable") as err:
            _simulate(view(req, 20))
        failed = err.value.quantbt_financial_partial
        assert err.value.failed_operation == 503
        assert failed.status == "INCOMPLETE"
        assert failed.balance_counts.tolist() == prev.native.balance_counts.tolist()
        with pytest.raises(
            ValueError, match="financial audit page unavailable: Poisoned"
        ):
            failed.financial_audit_page_v1("carry.funding_payments", 0, 64, 4096)
        for name in (
            "account.operations",
            "account.terminal_reservations",
            "account.cash_postings",
            "account.fees",
            "account.terminal_balances",
        ):
            assert (
                failed.financial_audit_page_v1(name, 0, 64, 4096)["rows"]
                == prev.native.financial_audit_page_v1(name, 0, 64, 4096)["rows"]
            )
        return
    current = balances(_simulate(view(req, 8)))
    assert current[0, 1][:2] == (4, 12)
    assert current[0, 2][:2] == (0, 9 - lost)
    assert current[0, 3][:2] == (lost - charge, 21 - lost)
    for cut in (7, 8):
        out = replay(req, cut)
        check(
            out,
            22,
            [(10, 3, 1, (1,)), (11, 101, 16, (1,)), (10, 3, 9 - lost, (1,))],
            funding=4,
            fees=costs,
        )
        assert (
            out.native.order_execution.account_report_times.reshape(-1, 3)
            .tolist()
            .count([8, 8, 14])
            == 1
        )
