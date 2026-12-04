# Compare isolated strategy accounts and pooled cross margin

The opt-in native financial orders route also supports gross cross collateral
with independent account inventories via `CrossMarginRiskProfileV1`. Choose
the same pool ID for the participating physical accounts and declare committed
prices V2. Keep per-account settlement currency funded. The paired tests use
the same tape and compare actual isolated and pooled books, including
same-instrument opposing positions. The bar-based `StrategyMarginPlanV1`
retains its existing isolated and pooled netting semantics. See the
[native cross gross report](upgrades/q121-16/POOLED_CROSS_HEDGE_REPORT.md).

**Native actual closeout / current:** the [scoped report](upgrades/q121-16/RUST_FORCED_CLOSEOUT_REPORT.md)
qualifies explicit Python/current Rust V4/V5 synchronous full-quantity linear
perpetual closeout through static, callback and conditional-portfolio owners.
Current707corec2b6a780/sdist52938650/native05b9ae55f9a:2071pure per source/
installed target,941+166Rust,49complete endpoint returns/75accepted accounts,
409inherited originals plus current packets cold. Exact ingress authority fixes
V5funding liquidation before new input admission. Older native wheels refuse
that missing descriptor before account creation. Named host custody is required.
General outcome/restore/partial/async/FX/hedge remains required; Nautilus's
separate owned-stop profile and conventional close-target allocation retain
their declared models. No CI/release or changed default.

**Current regression/readback:** [report](upgrades/q121-16/CROSS_ENDPOINT_READBACK_REPORT.md)
qualifies unchanged705core/native04 composition with1533fresh pure per source/
target and403original packet paths in the current union. Existing actual
Python isolated/cross comparisons are reused exactly. Broader native margin/
async/FX/hedge and durable restore remain OPEN.

**Current package successor:** [native stop report](upgrades/q121-16/NAUTILUS_LATCHED_STOPS_REPORT.md)
joins705core1d29195f/sdistf8bec5ab/native04. Python margin engine is unchanged;
all prior originals read cold,756pure per target. New native owned stop market
continuation does not certify native dynamic margin/async/FX/hedge accounts.

**Current package successor:** [report](upgrades/q121-16/FUNDED_REVISION_REPORT.md)
joins705coree58d4e99/sdist6871231b/native04 with729pure/46original packets cold
per target. Margin matching/accounting and all13comparisons below are reused
on unchanged execution dependencies. The addition is native financial
correction/funding reporting; wider native margin/restore remainsOPEN.

**Current guarded installed pair:** [report](upgrades/q121-16/CHRONOLOGICAL_SIDE_GUARD_REPORT.md)
joins core9b050c61/sdist26a24f2d/native04,283pure and44original packets cold per
target. Canonical `OrderSide.BUY`/`SELL` are required on V4/V5; public Python/
Rust malformed-side cases stop before accounts. The financial margin results
below are reused on exact unchanged valid-input dependencies. Legacy V2/V3
reproduction and broader native/general-margin limits remain unchanged.

**Current installed qualification:** [report](upgrades/q121-16/STRATEGY_MARGIN_INSTALLED_REPORT.md)
joins704source,273pure per installed target,43original packets cold per target
and two new actual short/slippage/funding/liquidation comparisons. Core0cba96d5/
sdist14d4771f/native9e29b7ef. Required host cleanup/terminal custody is named
there; older source-only artifact-pending statements are superseded in scope.

`QuantBTEndpoint.backtest` and `simulate` accept `strategy_margin_plan=` for
explicit Python or descriptor-qualified Rust `native_event` orders on V4/V5 modeled candle chronology.
`mode='both'` returns both models from one call. Each isolated strategy owns
an actual account and capital; cross owns one pooled collateral account with
NETTING inventory. The same immutable market/instrument preparation is shared.
Mutable accounts, command metadata and execution state are independent.
Execution is currently serial; this is not a concurrent-throughput claim.

```python
from quantbt import (QuantBTEndpoint, StrategyCapitalV1, StrategyMarginPlanV1,
                     LiquidationCloseoutV1)
from quantbt.core.schema import AccountConfig, OrderSide, OrderType
from quantbt.core.orders import OrderCommand
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
import pandas as pd

# bars: timezone-aware OHLCV DataFrame, close-labelled hourly observations.
idx = bars.index
profile = ChronologicalOHLCV1(
    tuple((idx - pd.Timedelta(hours=1)).asi8), 'OHLC')
plan = StrategyMarginPlanV1(mode='both', allocations=(
    StrategyCapitalV1(strategy_id='alpha', initial_capital=35.),
    StrategyCapitalV1(strategy_id='beta', initial_capital=965.)),
    liquidation=LiquidationCloseoutV1(additional_fee_rate=.01))
endpoint = QuantBTEndpoint(mode='orders', backend='native_event',
    native_backend='python', account=AccountConfig(1000., leverage=10.),
    execution_contract=profile, fee_rate=.001, report_level='audit')
result = endpoint.simulate(data=bars, symbols=['A'],
    strategy_margin_plan=plan, order_commands=(OrderCommand(
        timestamp=idx[1], symbol='A', side=OrderSide.BUY,
        order_type=OrderType.MARKET, qty=2., strategy_id='alpha',
        order_id='alpha-entry'),))
comparison = result.equity_comparison()
report = endpoint.full_report()
alpha = next(a.result for a in result.accounts if a.account_id == 'isolated:alpha')
```

`StrategyMarginResultV1.accounts` retains the original typed result of every
physical owner, including fills, fee/funding paths, rejection/cancellation
reports, inventory and accounting/outcome witnesses. `equity_comparison()`
labels each isolated account, their sum `isolated_total`, and the actual pooled
`cross` account. `summary()`/endpoint `full_report()` report outcomes separately
per account. Cross netting can close an episode when another strategy takes
the opposite side; its episode population need not match isolated accounts.
No averaged winrate or equity-derived closed trade is produced. Use the chosen
account result for its scoped reports, plots and order exports.

All capital must be partitioned, including idle strategies. Placement IDs and
group/OCO identities must be globally unique across strategies; parent/target
references must stay within one strategy. Every command names an allocated
strategy. Cancel-all remains scoped by that strategy. A failure exposes
`error.quantbt_strategy_margin_partial_v1`: completed original accounts,
attempted account IDs and the actual stopped owner when available. It never
reruns the account to repair reporting.

The explicit `LiquidationCloseoutV1` executes full forced closes through the
ordinary committed-fill account path, at the current declared candle point
with configured slippage, ordinary fee and additional liquidation fee. Pending
work is canceled, remaining positive cash is preserved, and the account halts.
Negative post-fill equity receives a separately audited limited-liability
writeoff. That credit is excluded from trade PnL and winrate. Existing default
zero-equity non-fill termination remains frozen when this policy is omitted.

The initial envelope is static linear-perpetual, gross-cross/netting within
each physical account, complete in-memory audit, at most64 strategies,
1024 commands and2million account-symbol-bars. Both clocks and both modeled
paths have named source controls. This does not reconstruct observed ticks,
certify venue liquidation, charge implicit spot-loan principal, or provide
arbitrary FX, hedge/margin packages, durable restore, partial-liquidity
liquidation or Nautilus margin support. The same closeout policy separately
supports chronological callbacks and explicit conditional portfolio execution;
`strategy_margin_plan` itself remains static. Unsupported combinations refuse
before accounts; select explicit Python or the current descriptor-qualified Rust.
Ordinary portfolio allocation/close-target keeps its existing execution model.

Source evidence and retained failures: [margin-pair report](upgrades/q121-16/STRATEGY_MARGIN_PAIR_REPORT.md).
The report identifies installed qualification separately from source proof.
