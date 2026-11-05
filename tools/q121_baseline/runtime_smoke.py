"""Explicit public Rust/Python lifecycle smoke, not broad backend promotion."""

from __future__ import annotations

import numpy as np
import pandas as pd

from quantbt import OrderCommand, OrderSide, OrderType, QuantBTEndpoint
from quantbt.core.native_event_parity import assert_native_event_full_parity


def run() -> dict:
    index = pd.date_range("2024-01-01", periods=6, freq="h", tz="UTC")
    frame = pd.DataFrame({"open": 100., "high": 100., "low": 100.,
                          "close": 100., "volume": 1000.}, index=index)
    commands = [OrderCommand(timestamp=index[1], symbol="BASE", side=OrderSide.BUY,
                             order_type=OrderType.MARKET, qty=1, order_id="entry"),
                OrderCommand(timestamp=index[4], symbol="BASE", side=OrderSide.SELL,
                             order_type=OrderType.MARKET, qty=1, reduce_only=True, order_id="exit")]
    results = {}
    for backend in ("python", "rust"):
        endpoint = QuantBTEndpoint.event_driven(
            input_mode="orders", profile="audit", backend=backend,
            execution_contract="event_lifecycle_v2_next_bar_close",
            initial_capital=1000., leverage=1., fee_rate=.001, use_funding=False,
        )
        results[backend] = endpoint.simulate(data=frame, order_commands=commands, symbols=["BASE"])
    certificate = assert_native_event_full_parity(results["python"], results["rust"])
    result = results["rust"]
    np.testing.assert_allclose(result.equity.iloc[-1], 999.8, rtol=0, atol=1e-10)
    np.testing.assert_allclose(result.positions.iloc[-1], 0., rtol=0, atol=1e-12)
    assert len(result.fills) == 2
    assert result.metadata["execution_plan_v1"]["backend"] == "rust"
    return {"status": "PASS_WITHIN_TINY_STATIC_CONTRACT", "contract": "event_lifecycle_v2_next_bar_close",
            "route": "QuantBTEndpoint.event_driven(input_mode=orders, backend=rust, profile=audit)",
            "resolved_backend": result.metadata["execution_plan_v1"]["backend"],
            "expected": {"fill_count": 2, "fees_quote": .2, "final_equity_quote": 999.8, "final_position": 0.},
            "actual": {"fill_count": len(result.fills), "fees_quote": float(result.fees.sum()),
                       "equity": result.equity.tolist(), "positions": result.positions.to_numpy().tolist(),
                       "fill_timestamps": [str(fill.timestamp) for fill in result.fills]},
            "full_parity_passed": bool(certificate["passed"]),
            "not_certified": ["all callbacks", "all order types", "latency/L2", "new Q121 economics"]}
