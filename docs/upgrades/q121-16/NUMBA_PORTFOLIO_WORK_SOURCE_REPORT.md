# Numba Portfolio - Original Owner And Shared Capture Source

17November2026UTC. **SOURCE_PASS_COMPILED_RUNTIME_OPEN**.
[Admission](NUMBA_PORTFOLIO_WORK_ADMISSION.md),
[successor](NUMBA_PORTFOLIO_BAR_LOOP_SUCCESSOR.md),
[machine index](numba_portfolio_work_source_result.json),
[cleanup](../../maintenance/Q121_16_7_NUMBA_PORTFOLIO_WORK_SOURCE_CLEANUP.md).
Baseline f36fd6d; Q121-16.7/16.8remain open, no CI/release.

## Implementation

Both original Numba kernels now accept trailing optional `work=None`, preserving
their exact8/9return tuples. No alternate simulator, changes to financial
operations, fee/risk gates, sizing, funding, liquidation or output retention.
The new fixed128-byte raw owner has its own version/units: opening-exclusive
executable steps, rebalance evaluations, submitted finite leg changes, committed
leg executions and separate liquidation/tail observations. Reversal is one
signed-delta execution; liquidation zeroing is not a fill or closed trade.
Saturation retains raw prefixes with overflow; nonfinite unresolved demand marks
submission count unavailable, never invents a valid order or zero.

`capture_actual_work(numba_portfolio=True,lineage=True)` enables a detached
portfolio collector in the existing shared source scope. Original callers are
NativePortfolioBackend fixed/equity and MultiSymbolPortfolio fixed: three
dispatcher sites, two observed backend lifetimes. Score delegates are not
decorated twice. Disabled calls do not allocate/hash portfolio requests or
import the eager optimizer through the new observation module.

Identity covers exact normalized kernel arguments, original optional output
buffer contents/presence, clock/symbol order, caller/sizing/mode/asset/output
profile/currency declaration. Native full and standard remain distinct; legacy
undeclared currency remains None, not presumed USD. One original dispatch,
typed task/span relation, frozen prefix before adaptation, original return on
post-dispatch failure, owner/PID/thread/task checks, bounded capacity and close
release are explicit. The first error survives failures in both collectors.

## Evidence And Failures

**945current source/cold tests and architecture PASS**,0account/JIT/native/
optimizer/build executions. Tests remove ONLY authorized work hooks and match
the pre-edit AST of the entire financial kernel module and both public caller
modules. This verifies unchanged original statements/arguments/return order,
not actual compiled code. Other engine functions are included in that AST join.
Tests also cover scalar probe algebra, strict delta boundary, storage/freshness,
overflow/integrity/frontiers, once-only dispatch, identity, foreign ownership,
interrupts, original tuple/error custody, nested/capacity rejection, snapshot
copy/pickle and default-off behavior, with literal fake delegates only.

Initial pure gate stopped21PASS/1FAIL: the new source matcher confused an inner
symbol-loop continue with completion of the outer bar. Exact matcher repaired;
no kernel change. Independent read-only review then found a real validator gap:
positive leg counts with zero rebalance could be accepted. Tightened validator
and five negative fixtures close that finding. The reviewer also rechecked the
close-order fix. Original21PASSare historical after validator invalidation;
all945current nodes were run, not counted as reused. Pre-execution fixture
refinement has its own unused seal/preimage, not another execution failure.
Original FAIL and every source/registration/preimage/cost remain preserved.

## Resources And Limits

Guarded commands22.909160263seconds including failed gate/qualification;
cleanup11.373638588seconds. Sampled peak owned RSS208,781,312B, synthetic scratch
peak143,360B. Host172PIDs/51,474protected files/five exact source/plan transitions;
35inactive synthetic files/16internal pytest links removed without following,
scratch0, observed free increase360,448B. Free5,785,853,952B/5,886,443inodes,
retained4,718,592B before publication/64MiBcap. Exact source/artifacts/all FAILs/
data/alphas/env/offline cache preserved.

Compiled optional-None typing, actual off/on full8/9tuple parity against the
independent preimage, hand-calculated finance, actual public routes and sustained
resources remain **NOT_EXECUTED** here. Affected portfolio core/installed
certificates require requalification; unchanged Rust/native does not require a
rebuild merely for this patch. No completed study/account was rerun.

`scored_bars` and closed-trade count remain unavailable; Numba execution is not
Rust FFI. Constructor preparation before legacy run and outer facade adaptation
after run are outside this observation lifetime, not certified zero work.
Direct benchmark callers can opt into the raw buffer but are not automatically
inside the public collector. Full automatic WFO ledger reconciliation, other
owners, cancellation/reset/plateau soak, matched performance and16.8remain open.
