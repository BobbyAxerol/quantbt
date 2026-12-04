# Compiled Numba And Public Backend Controls

17 November 2026 UTC. **SCOPED_COMPILED_NUMBA_AND_PUBLIC_BACKEND_QUALIFIED**.
[Admission](NUMBA_COMPILED_CONTROL_ADMISSION.md),
[source-role successor](NUMBA_COMPILED_LEDGER_SUCCESSOR.md),
[machine index](numba_compiled_control_result.json), SHA-256
`4bbff2861d65a0cbf2cc803916ac7173b66ad095cfaadcaf5d6b8dc722e196a7`.
Canonical base `4b79f3f`; no production source or financial contract changed.
This is real compiled execution on tiny synthetic controls, not alpha research,
installed-package qualification, a full WFO study or a performance benchmark.

## Actual Execution And Accounting

Twelve fixtures ran once in each of three arms: original pre-instrumentation
compiled baseline, current capture-off and current raw capture-on. **36 kernel
invocations / twelve three-arm comparisons** passed all twelve financial tuple
fields bitwise and independently authored literal goldens. Each dispatch
required a nonempty nopython signature; the full compiled-signature list was
not captured. Numba 0.65.1, JIT enabled, one numeric thread. Original module
SHA-256 `739133d9d70360a6539d9c9dc184c0b570c3feed731f48dc9ffd136e5c6543da`
was extracted unchanged from retained preimages; its engine dependency matched
the original source pin. It was not recreated by removing probes at runtime.

Observed capture-on outputs below match both other arms and literal arithmetic.
Steps exclude opening and include liquidation transition/zero-tail rows.

| Control | Opening NAV | Final NAV | Commands / Fills | Executable Steps |
|---|---:|---:|---:|---:|
| Opening target ignored | 100 | 100 | 0 / 0 | 0 |
| Flat, moving prices | 100 | 100 | 0 / 0 | 2 |
| Long multiplier, fees/slippage | 128 | 131.5 | 1 / 1 | 2 |
| Short multiplier and close | 128 | 125.5625 | 2 / 2 | 2 |
| Carried funding sign and gate | 128 | 128 | 3 / 3 | 4 |
| Minima, nontradable, unresolved target | 100 | 100 | 3 / 0 | 1 |
| Sequential initial-margin rejection | 100 | 100 | 2 / 1 | 1 |
| Reduction with remaining IM deficit | 100 | 52 | 3 / 2 | 2 |
| Intrabar liquidation and tail | 100 | 0 | 1 / 1 | 3 |
| After-funding liquidation and tail | 100 | 0 | 1 / 1 | 3 |
| After-rebalance liquidation and tail | 100 | 0 | 1 / 1 | 2 |
| Two-symbol cost attribution | 256 | 256.25 | 2 / 2 | 2 |

Examples of the independent checks: long entry turnover72, fee4.5 and slippage8;
later carried PnL16. The short close pays1.6875 fee plus3 slippage after8 PnL.
Positive funding debits the carried long4 before reversal; the carried short
later receives4. Reducing the losing short leaves equity52 and IM64, so the
next exposure increase stays rejected. Liquidation zeroing is not an ordinary
fill; prior committed fills and the zero tail remain separately observable.

These deliberately large synthetic costs/rates and case11 maintenance above
inverse leverage exercise branches, not a realistic venue schedule. Raw case12
uses three attribution channels without liquidation. No real-market economic
benefit, venue fidelity or liquidation-attribution claim follows from it.

## Real Public Backend And Source Join

Four additional actual `NativeVectorizedBackend.run_target_units` calls cover
the long/short cases with capture off/on, bringing the total to **40**, with
**zero financial retries**. Full public objects were persisted before assertions.
Cold readback checked all twelve financial tuple fields, all seventeen public
result fields across each pair, and independent **four-channel** fee/slippage/
funding/liquidation-attribution goldens. No result/metadata field was excluded.

The first wrapper stopped after account38: its complete physical owner had no
strategy source population because targets were precomputed. The original FAIL
and 37 PASS records stay. Cold recovery verified both saved accounts and exactly
the two source-missing reasons, without replay or pretending aggregate coverage.
Only unexecuted accounts39/40 then ran. Their bounded static target-factory
actually executed once, with its real span ID linked to the physical task.

The linked capture reports strategy evaluations1, commands2, fills2 and
executable scored steps2. Callbacks and Rust execution-FFI are **NOT_APPLICABLE /
null**, not invented measured zeros. The raw owner still returns scored bars
null; the separate versioned Numba ledger supplies its explicit executable-grid
mapping. This does not establish equality with opening-inclusive target counts.
The first pair's aggregate population remains unavailable, correctly.

Verification also includes14pure literal/ownership controls,19cold recovery
checks, six aggregate-counter negative mutations, metadata copy isolation,
whole saved-result roundtrip and architecture PASS. Source review independently
checked all twelve economic/counter goldens without executing the engine.

## Resources And Retention

All commands before cleanup, including the failed wrapper: **57.343248 seconds**.
Initial runtime47.894716 seconds /368,418,816 B sampled owned peak RSS; remaining
two-account continuation2.803217 seconds /236,003,328 B. JIT/cache/setup differ,
so these are cost entries, **not a matched speedup comparison**.

Host cleanup:144PIDs /32,968protected files;7,969original live pins plus eight
exact archived source preimages. Removed24inactive staging/JIT/baseline/temp
files and zero symlinks; scratch0, observed free delta+15,933,440B. Finalfree
8,449,634,304B /5,919,602inodes; retained1,523,712B /32MiB at receipt. Cleanup
7.061379 seconds /local VmHWM38,567,936B. Exact wheel796637c2 was reused without
rebuild; no main-environment install, optimizer, ML fit or Rust financial run.

## Remaining Scope

Target-WFO actual FFI/capsule parity/reset/ownership, public WFO Numbaroute and
complete mixed-route lineage, missing-price/overflow/failure contracts beyond
these controls, matched Mode1/affected benchmarks, remaining native owners and
plateau soak still require their own evidence. A read-only reviewer prepared
a bounded next target-FFI roster; it has **not run**. Q121-16.6 stays scoped
complete; **16.7 and 16.8 remain OPEN**. No CI, push, merge, tag, activation,
release, publication or scope reduction.
