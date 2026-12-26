# Custom atomic linear packages

Use the existing [arbitrage endpoint](../../endpoint.md#arbitrage) with
`linear_package_v1` for a spread or basket with two or more distinct linear
contracts, both positive and negative weights, one venue and one quote wallet.
Choose the named basis, calendar, funding or stat-arb spec if its defaults
describe the strategy. This profile requires an externally supplied signal.

```python
import pandas as pd
from quantbt import (ArbitrageLeg, HedgePolicy, LinearPackageArbSpec,
                     QuantBTEndpoint, SizingPolicy)

idx = pd.date_range("2026-01-01 06:00", periods=5, freq="h", tz="UTC")
spec = LinearPackageArbSpec(
    "four_leg",
    (ArbitrageLeg("A", 1, contract_size=2, funding_enabled=True),
     ArbitrageLeg("B", -2), ArbitrageLeg("C", 3), ArbitrageLeg("D", -1)),
    HedgePolicy("signed_contracts"),
    SizingPolicy("target_base_qty", base_qty=1),
)
ep = QuantBTEndpoint.arbitrage(
    arb_type="linear_package_v1", spec=spec, backend="native_event",
    initial_capital=1000, leverage=1, maintenance_ratio=0.05,
    fee_rate=0.001, slippage_bps=0, use_funding=True, funding_rate=0.01,
)
closes = {s: pd.Series(p, index=idx, dtype=float)
          for s, p in dict(A=100, B=50, C=20, D=40).items()}
result = ep.simulate(datetime_index=idx, closes=closes,
                     signal=pd.Series([0, 1, 1, 0, 0], index=idx))
assert abs(result.equity.iloc[-1] - 997.2) < 1e-9
```

Gross entry is 400. Entry and exit each cost 0.40. A pays 2 at 08:00 UTC.
Use `native_vectorized` for the same close-clock contract. The legacy event
kernel can emit a sequence warning. Neither route certifies intrabar ordering.

## Sizing and clocks

- Supply signals available **before** execution at the indexed close. Lag signals
  derived from that close until the next executable observation. Never use
  future data to compute leg weights. A zero signal closes the package.
- `signed_contracts` weights are contract counts per unit. `base_qty_equal`
  divides each signed base weight by the contract multiplier. Signal sign
  reverses the book and absolute magnitude scales the budget. Supply
  `hedge_ratios={"A": series}` to override weights as of a signal transition.
  Earlier rows use the declared weight. Ratio changes alone do not rebalance.
- `SizingPolicy("target_gross_notional", notional=400)` budgets all legs.
  `SizingPolicy("target_notional_to_base_qty", notional=200, reference_symbol="A")`
  budgets only A. The common scale rounds down to the joint lot grid.
- Use finite, time-ordered inputs. A missing execution close defers the
  entire update. Carry marks can value inventory. They cannot authorize a fill.

## Atomicity and limits

The model assumes simultaneous MARKET IOC fills at observed closes with the
configured slippage. There is no order book, queue, live guarantee, working
reserve, settlement conversion or inter-leg transfer. Use a dedicated route
for spot conversion triangles, expiry or options. BAR1M and shared account
execution are separate profiles.

An increase needs post-cost equity at least equal to gross initial margin
and strictly above maintenance. Compute this once for the final book,
including capital released in the same update. Quantity and notional minima
apply to nonzero targets and changed deltas. A failed leg blocks the entire
update. After rejection a new signal transition is required to submit another IOC.
A rejection does not reverse prior funding or price changes.

Inspect `metadata["package_rejection_report"]`, `leg_pnl_report`,
`package_pnl_report`, `spread_report` and `linear_package_v1`.
Use actual positions for inventory, especially after terminal liquidation.
Inventory divergence aborts the simulation. The exposure report gives gross
and signed notionals. [Regression cases](../../../tests/q12116/test_p0_linear_package.py)
cover both backends. To roll back, remove the opt-in profile and use the prior
pinned build with a supported named spec only where its economics match.
