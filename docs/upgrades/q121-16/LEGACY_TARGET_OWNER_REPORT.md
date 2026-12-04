# Legacy Target Native Owners - Source And Offline Rust Result

15 November 2026 UTC. **PASS_SCOPED_SOURCE_AND_OFFLINE_RUST** under the
[admission](LEGACY_TARGET_OWNER_ADMISSION.md) and
[16.7](../../../upgrade/implement.md#q121-16-7). This closes the direct/shared
target owner implementation, not their Python transport or all legacy routes.
The [index](legacy_target_owner_result.json) binds the retained exact receipts.

## Implemented Behavior

An invocation-local probe in `quantbt-domain` contains counters/identity only;
no account, order, strategy, RNG or global mutable state. The two existing target
owners offer opt-in `execute_observed`; default `execute` still uses the same
financial delegate without a probe. Public output layouts, score columns,
fingerprints and existing accounting/trade-count definitions are unchanged.

| Observation | Authority and measured distinction |
|---|---|
| Account start | After market preflight and actual mutable account initialization; not queue/request creation. A metric-initialization failure can have one real start and zero completed bars. |
| Scored bars | Successful native metric-calendar observations, including opening bar0 and processed liquidation tails. Opening-baseline work is separately counted; neither daily sample count nor retained paths supplies this counter. |
| Commands | Resolved nonzero target-delta submissions before admission, including rejected submissions. Hold/no-op and preview/internal policy phases do not add commands. Shared requests count after complete candidate resolution. |
| Fills | Nonzero live commits; reversal/reduction/residual-lot splits count separately. Rejected atomic previews and liquidation clearing do not count as fills. Live commits survive a later reporting/metric error. |
| Terminal capture | Complete/failed/unwound/abandoned status, entered/completed progress and original error/panic preserved. Checked overflow makes affected counters unavailable; no saturation or financial change. Reuse requires a fresh probe. |

Snapshots are detached Rust values. This is not a live client-visible getter or
Python immutable-export certificate; ownership/receive-frontier rules for that
transport remain to be implemented and qualified separately.

## Executed Proof

All writers finished before the source seal. Three harness review findings were
fixed before execution: enforce source command/cumulative limits, authenticate
Rust logs against successful receipts, and pin the imported test package.
Their negative tests passed; they were review findings, not failed executions.

| Gate | Actual result |
|---|---|
| Source/pure | 13 new Python nodes PASS, no collection/skip/boundary failure. |
| Architecture | PASS, no threshold exception. |
| Rust owners | Domain34 + execution48 = 82 PASS. |
| Named new witnesses | Domain16 + target22 = 38, each found exactly once in the authenticated owner log. Included in82, not additional82+38. |
| Dependent Rust unit regression | Batch9 + engine503 + package7 + portfolio15 + strategy-IR4 = 538 PASS. |
| Combined execution | 620 Rust unit tests +13 Python tests =633 fresh nodes, zero failed/ignored. No assertion of integration/doc-test/FFI coverage from `--lib`. |
| Host cleanup | PASS; source/evidence/toolchain/preimages preserved. |

The new target tests cover flat/opening-only/windowed accounts; no-op/invalid
targets and admission rejection; all four shared policies; atomic rollback and
pro-rata residual commits; every target liquidation branch/tail; preflight,
metric, partial-progress and panic failures; detached/reused probes. Default
versus observed score/compact/audit results, attribution, metrics and financial
fingerprints compare exactly, including explicitly bounded audit retention.
No optimizer, Python financial account, wheel build, benchmark or network ran.
Existing compiler visibility warnings remain outside this counter change;
successful compilation is not a warning-free or whole-workspace claim.

## Resources And Custody

Five commands consumed56.107716667seconds; host cleanup1.235908916seconds.
Observed peak owned RSS821,329,920B and scratch96,821,248B fit their limits.
Host164PIDs/2,054protected files checked. Removed only91Cargo and29synthetic
pytest files plus one internal test symlink, without following it. Observed
free-space gain86,093,824B; final cleanup free9,370,890,240B/6,125,126inodes.
Retained at cleanup1,183,744B including exact old source preimages, within32MiB;
empty scratch parent4,096B remains. Later report/index metadata is additional,
not a change to the cleanup receipt. All1,983sealed pins verified again after
cleanup; no original data/artifact/account/FAIL/env/offline-cache deletion.

## Required Follow-On

PyO3 direct/prepared capture and error custody, remaining session/intrabar/Numba
owners, WFO/package route census and complete disjoint leaf joining are still
open. The old exact wheel does not contain these new target counters. Changed
native source invalidates affected artifact provenance; final build/installed
qualification is not obtained by updating a hash in an old receipt.

Full current Carry28x128 with whole-queue cost/storage/clock admission, matched
Mode1/affected performance, reset/cancel/soak/resources and16.8remain mandatory.
No universal speedup, all-route telemetry, whole16.7PASS or release claim.
