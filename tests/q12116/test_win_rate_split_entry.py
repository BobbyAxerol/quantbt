"""Public V4 audit reports should agree for split and single entries."""
import math

import pytest

from quantbt import OrderSide
from quantbt.metrics.reporting.completed_outcomes import completed_outcome_metrics
from tests.q12116.test_r3_b_chronology import _command, _market, _run


@pytest.mark.parametrize("route", ["orders", "strategy"])
@pytest.mark.parametrize("side,entry", [(1, 93), (-1, 91)])
@pytest.mark.parametrize("count", [1, 6])
@pytest.mark.parametrize("offset", [-1, 0, 1])
def test_split_entry_at_fee_breakeven(route, side, entry, count, offset):
    price = entry + side
    frame = _market(*([(entry,) * 4] * 7 + [(price,) * 4]))
    buy, sell = OrderSide.BUY, OrderSide.SELL
    enter, leave = (buy, sell) if side == 1 else (sell, buy)
    orders = [_command(frame, k, f"in-{k}", side=enter, qty=6 // count)
              for k in range(1, count + 1)]
    orders.append(_command(frame, 7, "out", side=leave, qty=6, reduce_only=True))
    # Gross = six. Entry and exit notionals together are 6 * (entry + price).
    fee = (1 + offset / 1024) / (entry + price)
    result = _run(frame, orders, 4, "rust", route=route, fee=fee)
    assert len(result.fills) == count + 1 and result.positions.iloc[-1, 0] == 0
    assert math.fsum(f.fee for f in result.fills) == pytest.approx(6 * (1 + offset / 1024))
    group = completed_outcome_metrics(result)
    metrics = {m["metric_id"].split(".")[-1]: m["value"] for m in group["metrics"]}
    assert metrics["closed_count"] == 1, group.get("reason")
    assert metrics["win_rate"] == float(offset < 0)
    assert metrics["breakeven_count"] == int(offset == 0)
    assert metrics["loss_count"] == int(offset > 0)
