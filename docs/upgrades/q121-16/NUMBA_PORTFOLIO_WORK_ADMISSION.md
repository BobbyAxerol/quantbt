# Numba Portfolio - Original Owner And Public Capture Admission

17November2026UTC, baseline f36fd6d, in-scope recommendation prospectively
approved by the completion contract. Previous actual reactive lane is complete
in its tiny scope, scratch0;16.7/16.8remain open. No phase/scope reduction.

## Frozen Change And Units

Instrument ONLY `_engine_portfolio` and `_engine_portfolio_equity_sizing`,
plus focused raw/capture helpers and their two original public callers
`NativePortfolioBackend.run_signals` and `MultiSymbolPortfolio.run`.
Existing8/9return tuples, numerical operations/order, sizing, constraints,
margin/funding/liquidation, account/reporting/default behavior stay unchanged.
Trailing optional `work=None` is disabled by default and compiles without probe
allocation. A fresh capture buffer is never shared with financial arrays/state.

Use a separate versioned uint64 portfolio layout, not the units kernel layout.
Observe: original kernel entry/account start, opening write, executable entered/
completed calendar steps and last bar, liquidation transition and tail steps,
rebalance evaluations, submitted nonzero leg changes, committed leg executions,
tuple-ready and overflow flags. `abs(delta)>1e-12` is the original submission/
execution discriminator. A reversal is one signed-delta leg execution; no trade
splitting. A rejected basket may contain multiple submitted leg demands but no
committed executions. Liquidation zeroing is a separate transition, NOT a fill.
Opening is not an executable step; liquidation tails are retained. No invented
cancel API. Metric/scored-bar authority remains unavailable pending its reducer
mapping; Numba entry is NOT Python/Rust FFI.

Nonfinite target/current/delta makes the submitted-leg count unavailable via
an explicit integrity bit while retaining its finite raw prefix; no invented
resolved order or financial input sanitization. The 16th word is this integrity
mask. Source constructor work before legacy `run()` and outer facade adaptation
after its return remain separate/unobserved, not certified preflight zeros.

Integrate via additive `capture_actual_work(numba_portfolio=True,lineage=True)`
with detached immutable records. Disabled paths do not import eager optimizer
or hash/copy market data. Common backend observation owns once-only delegation,
preparation/dispatch/post-account adaptation errors, original tuple custody and
task/span identity. Exact request identity covers all normalized kernel arguments,
clock/symbols/output profile; no conflation of different sizing/retention modes.
Capture/owner failure never silently becomes zero or retries the account.

## Verification Ladder And Invalidation

First source/pure/negative gates: exact buffer shape/dtype/freshness/ownership,
prefix/frontier/overflow validation, identity changes per economic input,
once-only/error/interrupt/cross-owner/nesting/capacity/default-off behavior,
original return tuple retained before adaptation failure, scope close/frozen
snapshot copy/pickle, source call-site and architecture checks. Use literal
fake dispatchers here:0financial/JIT/native executions. Independent read-only
source review before runtime seal; writers disjoint and closed before seal.

Then register a separate exact fixed fixture roster, hand-calculated expected
cash/positions/fees/funding/liquidation and work, compiled off/on8/9tuple parity,
original-code preimage comparator, public native/legacy callers and post-failure
independent success. Runtime/JIT only after that admission and source gates.
Do not substitute Python-only fake tests for compiled producer qualification.
No optimizer, long study, old completed account replay or changed recipe.

Core/source changes invalidate affected portfolio artifacts/current-source
certificates until requalified. Unchanged Rust/native/carry/reactive owners and
their receipts are not rerun or relabeled. Existing285/287other source suites
are not automatically portfolio qualification. Performance remains a separate
registered matched test, never inferred from control completion.

## Resources, Custody And Recovery

Fresh source lane hard stop21:00UTC17November; source commands<=120s each and
<=600s cumulative,1worker/thread,RSS<=512MiB,scratch<=64MiB,additional retained
<=64MiB. Disk>=5GiB+remaining128MiBforecast,RAM available>=512MiB,inodes>=10,000.
No build/native/JIT/finance/network/CI/release in source gate. Actual runtime
will have a separate prospective roster/resources under the same authority.

Preserve all original sources/receipts/FAILs/wheels/data/alphas/env/offline cache.
Only new lane's inactive synthetic scratch is disposable after host PID/FD/maps,
protected-chain checks and inventory; no blanket cache deletion. Save every
failure/debit, diagnose retained evidence and register narrow successor before
continuation. Coherent local commit after verification/cleanup, no push.
