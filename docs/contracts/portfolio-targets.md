# Portfolio Target Contract

See the [general portfolio extension design](../portfolio_execution_upgrade.md).
The existing multi-symbol V4 order owner is the shared integration point for
conditional orders. Target lowering must use accepted inventory at the execution
frontier; group IDs scope order lifetime and do not segregate campaign inventory.

The unreleased candidate's [conditional execution boundary](../conditional_execution.md)
is authoritative for current OHLCV assumptions. Targets execute at close and do
not imply limit/stop/TP matching. Unused order/intent/callback inputs and ignored
execution clocks reject before accounts. The `native_vectorized` portfolio
alias accepts only `longshort`; allocation transforms require a supporting
backend. Risk stress combines carried inventory with simultaneous adverse
symbol extrema. New close inventory must not inherit earlier entry-bar extrema.

Portfolio execution is a target-to-accepted-position transformation:

```text
signal/target -> requested units -> quantity constraints -> margin gate
              -> accepted units -> delta trades -> accounting
```

The policy distinguishes non-tradable, stale, invalid, minimum-quantity,
minimum-notional, and post-cost-margin rejections. A rebalance does not happen
merely because a bar arrived; it happens when the configured policy requests a
new target. Unchanged symbols are skipped after the target comparison.

The default public `portfolio` backend is `native_portfolio` (Numba). Explicit
Rust market-target helpers have separate target/admission/account contracts and
must be selected and qualified as such; their existence does not turn the
default route into a Rust conditional-order matcher. Historical roadmap and
preflight-only descriptions do not supersede the current execution matrix.
