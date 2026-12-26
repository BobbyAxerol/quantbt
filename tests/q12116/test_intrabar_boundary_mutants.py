"""Hand cash on both sides of the risk line, and the two faults that move it.

100 units, 1000 + 0.91 of equity at 100, maintenance 10%. Falling to p leaves 1000.91 + 100(p - 100)
against 10p, so risk starts at p = 8999.09 / 90 = 99.98988...; a stop at 99.99 is one tick before
it, and a stop at 99.98 one tick behind it.
"""
from inspect import getsource

import pytest

from quantbt.core import intrabar_ordered_path as path

from .test_intrabar_ordered_risk import boundary

RISK = 8999.09 / 90
ORDER = ("crossed = risk(current, reference)\n        if crossed is not None:",
         "crossed = risk(current, reference)\n        if crossed is not None and event is None:")
FUNDING = ("post_equity(equity, residual, -funding)", "post_equity(equity, residual, funding)")


def fall(run, stop):
    row = run(equity=1000.91, position=100., maintenance_ratio=.1, stop=stop)
    return row.reason, row.reference, row.equity


def settle(run, rate):
    """19 units at a flat 100 with 1000 of cash: funding is 1900 x rate."""
    row = run(position=19., maintenance_ratio=.005, high=100., low=100., stop=float("nan"), close_funding_rate=rate)
    return row.reason, row.funding, row.equity


def mutated(monkeypatch, fault):
    source = getsource(path.ordered_intrabar_boundary)
    assert source.count(fault[0]) == 1
    scope = dict(vars(path))
    exec(compile(source.replace(*fault), "<boundary mutation>", "exec"), scope)

    def run(**values):
        with monkeypatch.context() as patch:
            patch.setitem(boundary.__globals__, "ordered_intrabar_boundary", scope["ordered_intrabar_boundary"])
            return boundary(**values)
    return run


def near(row):
    return (row[0], pytest.approx(row[1], abs=1e-9), pytest.approx(row[2], abs=1e-9))


def test_one_tick_decides_between_the_stop_and_liquidation(monkeypatch):
    before, behind = ("stop_loss", 99.99, 999.91), ("liquidation", RISK, 10 * RISK)
    assert fall(boundary, 99.99) == near(before)
    assert fall(boundary, 99.98) == near(behind)
    wrong = mutated(monkeypatch, ORDER)
    assert fall(wrong, 99.99) == near(before)  # an earlier stop does not depend on the fault
    assert fall(wrong, 99.98) == near(("stop_loss", 99.98, 998.91))
    assert fall(boundary, 99.98) == near(behind)


@pytest.mark.parametrize("rate,funding,cash", [(.03, 57., 943.), (0., 0., 1000.), (-.03, -57., 1057.)])
def test_funding_moves_cash_by_its_own_sign(monkeypatch, rate, funding, cash):
    assert settle(boundary, rate) == near((None, funding, cash))
    assert settle(mutated(monkeypatch, FUNDING), rate) == near((None, funding, 2000. - cash))
    assert settle(boundary, rate) == near((None, funding, cash))
