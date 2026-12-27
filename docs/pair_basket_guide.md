# Pair And Basket Guide

Pair and basket trades should be modeled as a coordinated order plan, not as
independent dynamic weights.

Use `BasketSpec` and `BacktestEngineV2(backend="native_event")` when the hedge
ratio must freeze at entry and unwind exact units at exit.

```python
from quantbt import (
    AccountConfig,
    BacktestEngineV2,
    BasketLegSpec,
    BasketSpec,
)

basket = BasketSpec(
    basket_id="PAIR-001",
    legs=(
        BasketLegSpec(symbol="BASE", ratio=1.0),
        BasketLegSpec(symbol="HEDGE", ratio=-0.5),
    ),
    gross_notional=100_000,
)

engine = BacktestEngineV2(
    backend="native_event",
    basket=basket,
    signal=pair_signal,
    closes={"BASE": base_close, "HEDGE": hedge_close},
    highs={"BASE": base_high, "HEDGE": hedge_high},
    lows={"BASE": base_low, "HEDGE": hedge_low},
    datetime_index=pair_signal.index,
    account=AccountConfig(initial_capital=1_000_000, leverage=5),
)
result = engine.result
```

Behavior:

- entry units are computed from the observed closes and contract multipliers
  for all legs. If a leg has no close, the planner waits while the signal
  remains available and records the deferral;
- hedge ratio is frozen until exit;
- price drift does not create micro-rebalances;
- on each planned transition, the executor sizes the submitted delta from
  the position actually filled. A flat target can only reduce that position;
- `result.metadata["basket_plan"]` contains the requested units and orders.
  Read the fills and positions to reconcile execution and any residual.

Current package behavior:

- Signal baskets support `BEST_EFFORT`. Individual legs can be rejected or
  partially filled. A rejected leg is not tried again while the signal is
  unchanged, so the other legs stay unhedged. The compatibility `native_event` basket uses the Numba
  event-v1 owner and records it in `basket_execution_authority`.
- The Nautilus bar route uses each instrument's observed OHLCV and its native
  instrument quantities. Where input has only price series, volume defaults
  to zero and `nautilus_bar_volume_source` records that fallback.
- For `ALL_OR_NONE`, use a typed account-atomic package on
  `QuantBTEndpoint.event_driven(accounting_backend="native_currency_v1")`.
  Nautilus depth preflight reports fill feasibility for supplied depth.
  Its estimate carries no account-atomic guarantee.
