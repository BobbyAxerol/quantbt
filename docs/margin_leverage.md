# Margin And Leverage

The [portfolio account repair](portfolio_review/REPAIR_REPORT.md) documents
capability validation and corrected sizing/funding/admission/attribution.
Generic portfolio is a linear gross-cross netting simulator; account enums
do not enable isolated wallets or simultaneous same-symbol hedge inventories.
Those unsupported settings raise. A solvent pure reduction can release risk
while equity is below IM; increases still need margin after costs.
With heterogeneous leverage there is no allocation-independent scalar notional
buying power: use per-symbol IM and available margin. The constant maintenance
ratio and adverse-OHLC/zero-equity liquidation are explicit approximations.

For homogeneous-leverage linear futures, QuantBT reports the following
simplified notional capacity. This is not a venue-specific available-order
budget, nor an implementation of exchange margin tiers or collateral modes.

```python
buying_power = current_equity * leverage
initial_margin_required = abs(order_notional) / leverage
maintenance_margin = abs(position_notional) * maintenance_ratio
```

Important rule:

`leverage` does not multiply `alloc_per_trade`.

If the account has `initial_capital=10_000` and `leverage=10`, the initial
buying power is about `100_000`. A strategy can still choose to allocate
`50_000`; leverage only controls required margin and rejection/liquidation
thresholds.

```python
bt = BacktestEngine(
    Datetime=dt,
    Position=signal,
    Close=close,
    initial_capital=10_000,
    leverage=10,
    alloc_per_trade=50_000,
    hedge_type="signal_notional",
)
```

## Fees And Slippage

Legacy `BacktestEngine` expects `fee` as round-trip and halves it internally to
one-way. V2 backends expect `fee_rate` as one-way.

Legacy `slippage` is a fraction:

```python
slippage=0.0001  # 1 bp
```

V2 `ExecutionConfig.slippage_bps` is in basis points:

```python
ExecutionConfig(slippage_bps=1.0)
```

## Liquidation

Intrabar liquidation uses high/low worst-case prices:

- long positions are checked against `Low`;
- short positions are checked against `High`;
- if `High` and `Low` are not provided, close is used as fallback.

For robust crypto intraday backtests, always pass `High` and `Low`.

## Quantity Constraints

Crypto fractional trading is controlled by exchange quantity filters, not by
`contract_size`.

Use:

```python
QuantBTEndpoint.signal_notional(
    contract_size=1.0,   # PnL/notional multiplier for linear USDT contracts
    qty_step=0.001,      # venue lot increment
    min_qty=0.001,
    min_notional=10.0,
)
```

`qty_step`, `lot_size`, and the compatibility alias `slot_size` describe the
same venue quantity increment. QuantBT rounds target/order quantity down before
execution and zeroes orders below `min_qty` or `min_notional`. The same shared
constraint layer is used by legacy single-symbol, native vectorized, native
event/orders, native portfolio, and Nautilus validation routes.

These thresholds apply to the native routes. On Nautilus, portfolio, basket,
and market-IOC arbitrage routes reject non-unit `contract_size` and run
`portfolio_close_admission` for initial margin at observed closes, while signal,
explicit order, bracket, and DCA routes ignore non-unit `contract_size` (using
native multiplier `1.0`) and enforce neither initial margin nor liquidation.
None of the generic Nautilus routes enforce maintenance liquidation; broken
bar-close limits (and ignored non-unit `contract_size`) are reported in
`metadata["nautilus_margin_observation_v1"]` with a `UserWarning`. See
[the Nautilus adapter limits](nautilus_backend.md).
