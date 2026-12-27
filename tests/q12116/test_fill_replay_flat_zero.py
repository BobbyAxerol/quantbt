from fractions import Fraction
import pytest
from tests.q12116.test_fill_replay_basis_precision import _replay


@pytest.mark.parametrize("side", [1, -1])
@pytest.mark.parametrize("n", [3, 5, 7, 9, 10, 11, 13, 17, 23, 29, 31])
@pytest.mark.parametrize("style", ["first", "last", "middle", "bulk"])
def test_zero_cost_round_trip(side, n, style):
    rows = [(side, 100., 0.), (side*(n-1), 101., 0.)]
    if style == "bulk":
        rows += [(-side*(n-1), 101., 0.), (-side, 100., 0.)]
    else:
        index = {"first":0,"last":n-1,"middle":n//2}[style]
        rows += [(-side, 100. if i==index else 101., 0.) for i in range(n)]
    assert sum(Fraction(q)*Fraction(p) for q,p,_ in rows)==0
    (ep,), report = _replay(rows)
    assert ep.gross_pnl==ep.net_pnl==0.
    assert report.metric("closed_trade.breakeven_count").value == 1
