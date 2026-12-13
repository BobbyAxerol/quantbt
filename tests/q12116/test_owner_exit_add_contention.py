"""Standing protection, incoming adds and owner-local target reductions."""

from dataclasses import replace

import pytest

from quantbt.core.portfolio_conditional import PortfolioTargetV1
from .test_owned_amend_trigger_boundary import base
from .test_r3_b_chronology import FLAT, _market, _run
from .test_target_flat_bridge import POLICY
from .test_opposing_owned_execution import reconcile


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("gap", [-12, 12])
@pytest.mark.parametrize("depth", [0, 1, 4, 5, 6, 7])
def test_standing_protection_and_another_owners_increase_share_depth(
    backend, version, side, gap, depth
):
    price = 100 + gap * side
    frame = _market(FLAT, FLAT, (price,) * 4, (price,) * 4, FLAT)
    a = replace(base(frame, side), owned_protection=POLICY)
    # Same symbol and group spelling. Beta's wider bracket stays live.
    b = replace(
        a,
        order_id="b",
        strategy_id="beta",
        qty=2,
        owned_protection=replace(POLICY, take_profit_pct=0.25, stop_loss_pct=0.25),
    )
    add = replace(b, timestamp=frame.index[2], order_id="add", group_id="more")
    out = _run(
        frame, [a, b, add], version, backend, fee=1 / 256, capacity=(0, 7, depth, 7, 7)
    )
    first = min(5, depth)
    extra = depth - first
    expected = [("alpha", 5 * side, 100), ("beta", 2 * side, 100)]
    for leave, buy in ((first, extra), (5 - first, 2 - extra)):
        if leave:
            expected.append(("alpha", -leave * side, price))
        if buy:
            expected.append(("beta", buy * side, price))
    reconcile(
        out, expected, {"alpha": (0, 5 * gap, 0), "beta": (4 * side, -2 * gap, 0)}
    )
    assert out.positions.iloc[2, 0] == side * (7 - first + extra)
    assert all(
        f.metadata["owned_protection_role"] == ("sl" if gap < 0 else "tp")
        for f in out.fills[2:]
        if f.metadata["strategy_id"] == "alpha"
    )


@pytest.mark.parametrize("backend", ["python", "rust"])
@pytest.mark.parametrize("version", [4, 5])
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("units", [0, 1, 5, -2])
@pytest.mark.parametrize("depth", [2, 3, 5, 8, 10])
def test_only_an_opposing_target_can_clear_the_other_inventory(
    backend, version, side, units, depth
):
    px = 100 + 4 * side
    frame = _market(FLAT, FLAT, (px,) * 4, (px,) * 4, (px,) * 4)
    a = replace(base(frame, side), owned_protection=POLICY)
    b = replace(a, order_id="b", strategy_id="beta", qty=3)
    target = replace(
        b,
        timestamp=frame.index[2],
        order_id="target",
        group_id="next",
        portfolio_target=PortfolioTargetV1(units * side),
    )
    out = _run(
        frame,
        [a, b, target],
        version,
        backend,
        fee=1 / 256,
        capacity=(0, 8, depth, 10, 10),
    )
    delta = units - (8 if units < 0 else 3)
    first = min(abs(delta), depth) * (1 if delta > 0 else -1)
    expected = [("alpha", 5 * side, 100), ("beta", 3 * side, 100)] + [
        ("beta", n * side, px) for n in (first, delta - first) if n
    ]
    reconcile(
        out,
        expected,
        {"alpha": (0 if units < 0 else 5 * side, 20, 0), "beta": (units * side, 12, 0)},
    )
