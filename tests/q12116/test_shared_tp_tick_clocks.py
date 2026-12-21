"""Exact 95 + 10% threshold, with no intervening B fill to reveal an early exit."""

from decimal import Decimal

import pandas as pd
import pytest

from quantbt import (
    AccountConfig,
    ChronologicalOHLCV1,
    CloseIngressOHLCV1,
    QuantBTEndpoint,
)
from quantbt.core.candle_capacity import CandleFillCapacityV1
from quantbt.core.owned_protection import OwnedProtectionV2
from quantbt.core.portfolio_conditional import PortfolioConditionalV1


@pytest.mark.parametrize("backend", ("python", "rust"))
@pytest.mark.parametrize("clock", (ChronologicalOHLCV1, CloseIngressOHLCV1))
@pytest.mark.parametrize("high", ("104.25", "104.50", "104.75"))
@pytest.mark.parametrize("b_capacity", (0, 1))
def test_exit_bar_and_fee_posting_follow_first_qualified_touch(
    backend, clock, high, b_capacity
):
    timestamps = pd.date_range("2026-01-01", periods=6, freq="min", tz="UTC").as_unit(
        "ns"
    )
    opening = tuple(map(int, (timestamps - pd.Timedelta(minutes=1)).asi8))
    targets = pd.DataFrame(
        {"A": [0.4, 0.4, 0.0, 0.0, 0.0, 0.0], "B": [0.1] * 6}, index=timestamps
    )
    cap = CandleFillCapacityV1(((0.0, 0.0),) + ((1.0, float(b_capacity)),) * 5)
    flat = (100, 100, 100, 100)
    touch = (100, 100, 94.75, 100)
    prior = None
    for future in (104.25, 106.0):
        bars = {
            "A": [
                flat,
                flat,
                touch,
                flat,
                (100, float(high), 100, 100),
                (100, future, 100, 100),
            ],
            "B": [flat, flat, flat, flat, touch, flat],
        }
        data = {
            s: pd.DataFrame(
                rows,
                columns=["open", "high", "low", "close"],
                index=timestamps,
                dtype=float,
            ).assign(volume=100.0)
            for s, rows in bars.items()
        }
        endpoint = QuantBTEndpoint.portfolio(
            backend="native_event",
            native_backend=backend,
            portfolio_execution=PortfolioConditionalV1(
                clock(opening, "OHLC", fill_capacity=cap),
                OwnedProtectionV2(
                    0.10, 0.10, adopt_inventory=True, allow_reversal=True
                ),
                basis="weight",
                limit_offset_pct=0.05,
            ),
            account=AccountConfig(1000.0, leverage=2.0),
            fee_rate=0.001,
            slippage_bps=0.0,
            qty_step=1.0,
            contract_size={"A": 2.0, "B": 1.0},
            use_funding=False,
            report_level="audit",
        )
        out = endpoint.simulate(data=data, positions=targets, symbols=["A", "B"])
        assert out.metadata["native_event_backend_resolved"] == backend
        tp = Decimal(95) * Decimal("1.10")
        exit_bar = (
            4 if Decimal(high) >= tp else 5 if Decimal(str(future)) >= tp else None
        )
        expected = [(2, "A", 1, 95.0, 0.19)]
        if exit_bar is not None:
            expected.append((exit_bar, "A", -1, float(tp), 0.209))
        if b_capacity:
            expected.append((4, "B", 1, 95.0, 0.095))
        actual = [
            (timestamps.get_loc(f.timestamp), f.symbol, f.signed_qty, f.price, f.fee)
            for f in out.fills
        ]
        assert len(actual) == len(expected)
        for row, want in zip(actual, sorted(expected), strict=True):
            assert row[:3] == want[:3]
            assert row[3:] == pytest.approx(want[3:], rel=0, abs=1e-12)
        assert out.metadata["candle_fill_capacity_v1"]["consumed_total_per_symbol"] == (
            1 + int(exit_bar is not None),
            b_capacity,
        )
        if exit_bar is not None:
            (sale,) = [f for f in out.fills if f.signed_qty < 0]
            assert sale.metadata["parent_order_id"] == out.fills[0].order_id
            assert sale.metadata["owned_protection_role"] == "tp"
        for bar in range(6):
            opened = int(bar >= 2)
            sold = int(exit_bar is not None and bar >= exit_bar)
            other = int(b_capacity and bar >= 4)
            assert out.positions.iloc[bar].tolist() == [opened - sold, other]
            # Mark both at 100. Account for entry, realization above mark and all fees in mills.
            mills = 1_000_000 + 9810 * opened + 8791 * sold + 4905 * other
            assert out.equity.iloc[bar] == pytest.approx(mills / 1000, rel=0, abs=1e-9)
        prefix = ([r for r in actual if r[0] < 5], out.equity.iloc[:5].tolist())
        if prior is not None:
            assert prior == prefix
        prior = prefix
