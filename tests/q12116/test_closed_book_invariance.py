"""Flat-to-flat cash-flow oracles without reconstructing a rounded average."""

from fractions import Fraction as F
import pickle
import random

import pytest
from quantbt.core.executed_outcomes import produce_completed_outcomes
from quantbt.metrics.reporting.ledger import reduce_ledger
from .test_chronological_decimal_matching import RUNTIMES
from .test_long_ledger_decimal import event, market


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("level,unit", [(100, 1), (2**34, 1), (100_000, 100_000)])
def test_partial_reverse_and_flat_cash(runtime, side, level, unit):
    prices = [level + i for i in (0, 0, 1, 2, 3, 2)]
    sizes = [side * n * unit for n in (1, 2, -1, -4, 2)]
    capital = 2**38
    result = event(
        runtime,
        market(len(prices), prices),
        sizes,
        initial_capital=capital,
        leverage=4.0,
        qty_step=1.0,
        maintenance_ratio=0.01,
        use_funding=False,
        fee_rate=0.0,
        slippage_bps=0.0,
    )
    assert len(result.fills) == 5
    cash = F(capital)
    pos = 0
    for i, (qty, price) in enumerate(zip(sizes, prices[1:], strict=True), 1):
        cash -= qty * price
        pos += qty
        assert result.equity.iloc[i] == float(cash + pos * price)
    for view in (result, pickle.loads(pickle.dumps(result))):
        first, second = produce_completed_outcomes(view).ledger.records
        assert [first.gross_pnl, second.gross_pnl] == [6 * side * unit, 2 * side * unit]
        assert first.net_pnl + second.net_pnl == cash - capital


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("tick", [-1, 0, 1])
@pytest.mark.parametrize("level", [100, 2**34])
def test_closed_zero_and_adjacent_ticks(runtime, side, tick, level):
    delta = tick / 16
    prices = [level, level, level + 1, level + 2 + delta, level]
    outcome = event(
        runtime,
        market(5, prices),
        [side, 2 * side, -side, -2 * side],
        initial_capital=2**38,
        leverage=4.0,
        qty_step=1.0,
        maintenance_ratio=0.01,
        use_funding=False,
        fee_rate=0.0,
        slippage_bps=0.0,
    )
    (row,) = produce_completed_outcomes(outcome).ledger.records
    assert (
        row.net_pnl == row.gross_pnl == side * delta == outcome.equity.iloc[-1] - 2**38
    )


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", [-1, 1])
def test_scaled_inventory_closed_by_two_forced_fills(runtime, side):
    from quantbt import AccountConfig, LiquidationCloseoutV2
    from quantbt.core.candle_capacity import CandleFillCapacityV1

    # 3 lots, adverse move, then a second adverse execution price.
    prices = [100, 100, 100 + side, 100 - 30 * side, 100 - 31 * side]
    capacity = CandleFillCapacityV1(tuple((float(q),) for q in (0, 1, 2, 1, 2)))
    account = AccountConfig(
        100.0,
        leverage=8.0,
        maintenance_ratio=1 / 16,
        liquidation_execution=LiquidationCloseoutV2(additional_fee_rate=1 / 256),
    )
    out = event(
        runtime,
        market(5, prices),
        [side, 2 * side, 0, 0],
        capacity=capacity,
        account=account,
        fee_rate=1 / 512,
        slippage_bps=0.0,
        use_funding=False,
        qty_step=1.0,
    )
    assert out.liquidated and len(out.fills) == 4
    (row,) = produce_completed_outcomes(out).ledger.records
    opened, closed = prices[1] + 2 * prices[2], prices[3] + 2 * prices[4]
    gross = side * (closed - opened)
    assert row.gross_pnl == gross
    assert (
        row.net_pnl == out.equity.iloc[-1] - 100 == gross - (opened + 3 * closed) / 512
    )


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("size", [5, 6, 9])
def test_fragmented_flat_does_not_create_a_winner(runtime, side, size):
    prices = [100, 100, 101, 101] + [100] * (size - 1)
    quantities = [(size - 1) * side, side] + [-side] * size
    outcome = event(
        runtime,
        market(len(prices), prices),
        quantities,
        initial_capital=5000.0,
        leverage=2.0,
        qty_step=1.0,
        maintenance_ratio=0.01,
        use_funding=False,
        fee_rate=0.0,
        slippage_bps=0.0,
    )
    (row,) = produce_completed_outcomes(outcome).ledger.records
    assert row.net_pnl == row.gross_pnl == outcome.equity.iloc[-1] - 5000 == 0


@pytest.mark.parametrize("runtime", RUNTIMES)
@pytest.mark.parametrize("side", [-1, 1])
@pytest.mark.parametrize("size,fee", [(5, 0.0), (6, 0.0), (9, 0.0), (12, 0.0), (9, 1 / 512)])
def test_a_flat_trade_counts_as_breakeven(runtime, side, size, fee):
    """All but one lot open and close at 100; one opens and closes at 101. Without fees the trade earns zero."""
    prices = [100, 100, 101, 101] + [100] * (size - 1)
    quantities = [(size - 1) * side, side] + [-side] * size
    outcome = event(runtime, market(len(prices), prices), quantities, initial_capital=5000.0, leverage=2.0, qty_step=1.0,
                    maintenance_ratio=0.01, use_funding=False, fee_rate=fee, slippage_bps=0.0)
    produced = produce_completed_outcomes(outcome)
    paid = F(fee) * 2 * (100 * (size - 1) + 101)
    assert produced.ledger.records[0].gross_pnl == 0 and produced.ledger.records[0].net_pnl == -float(paid)
    counts = [reduce_ledger(produced.ledger, produced.contract).metric(f"closed_trade.{name}").value
              for name in ("win_count", "loss_count", "breakeven_count", "win_rate")]
    assert counts == ([0, 1, 0, 0] if fee else [0, 0, 1, 0])


@pytest.mark.parametrize("runtime", RUNTIMES)
def test_scaled_entries_and_exits_match_exact_cash(runtime):
    """Whole lots at quarter ticks: the exact cash of every trade is a representable float."""
    draw = random.Random(7)
    for _ in range(20):
        side = draw.choice((1, -1))
        entries = [draw.randint(1, 6) for _ in range(draw.randint(2, 4))]
        exits, left = [], sum(entries)
        while left:
            exits.append(draw.randint(1, min(left, 4)))
            left -= exits[-1]
        sizes = [side * lots for lots in entries] + [-side * lots for lots in exits]
        prices = [100 + F(draw.randint(-8, 8), 4) for _ in sizes]
        outcome = event(runtime, market(len(sizes) + 1, [100.0, *map(float, prices)]), sizes, initial_capital=50_000.0,
                        leverage=2.0, qty_step=1.0, maintenance_ratio=0.01, use_funding=False, fee_rate=0.0, slippage_bps=0.0)
        (row,) = produce_completed_outcomes(outcome).ledger.records
        assert row.net_pnl == row.gross_pnl == float(-sum(lots * price for lots, price in zip(sizes, prices, strict=True)))
