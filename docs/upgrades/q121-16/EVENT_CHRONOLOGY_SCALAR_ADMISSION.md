# P0 Prepared Static Chronological Scalar Scoring

19 November 2026 UTC; baseline `98a9155`. Continue the
[approved P0--P3 plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan)
and [execution ownership](../../architecture/execution-plan.md).

## Scope And Contract

Connect `NativeEventBackend.run_compiled_tape_score` to the existing V4
chronological Python/Rust account owner. Static public execution and scalar
scoring share command validation and the same bounded chronological driver.
Score retains the existing online reducer, not dense accounting paths, pandas
reports, full ledgers or a second account replay. Rust uses the already
qualified bounded session batching; compiled commands are prepared data, not
a claim of Numba-compiled financial execution or a whole-tape native request.

Validate explicit opens, complete window clocks, account overrides and tape
binding before account creation. Primitive arrays must agree with their source
commands. A separate timing fingerprint includes exact expiry nanoseconds and
the chronology profile; it is not a replacement for a full WFO request identity.
Preserve legacy V2/V3 behavior and identities. Typed prepared runtime, Strategy
IR, Numba V4 and whole WFO remain separate required work, not silent fallbacks.

## Qualification

Pure/negative tests cover source/array mismatches, exact expiry and policy
separation, invalid market/account/configuration, prelaunch limits, routing and
failure custody. Existing unaffected guards stay in place. Reuse the exact
native wheel from the preceding qualification after RECORD/source/descriptor
verification; no native source change or wheel producer is authorized here.

Bounded matched controls cover solvent opening exits and gaps, genuine opening
maintenance failure, both modeled paths, funding, expiry, parent suffixes,
multiple symbols, nondegenerate daily returns, empty tapes, account overrides,
future mutation and fresh-state reuse. At most 96 account executions total,
including all Python/Rust audit/score comparisons and failed attempts; no
financial retry or optimizer. Save complete results or stopped owners before
assertions. Independently reconcile dense audit accounting, then compare scalar
metrics and terminal facts; do not infer correctness from terminal equity alone.

## Resources And Cleanup

Opening read 05:36 UTC; wall limit two hours from lane initialization. Commands
at most 1,800 seconds cumulatively, 600 per command; one financial worker and
numeric thread. Source RSS <=512 MiB, native <=2 GiB; available RAM >=512 MiB.
Scratch <=256 MiB, retained <=64 MiB plus 8 MiB publication; free disk must exceed
5 GiB plus the entire remaining 328 MiB forecast. Native arrays/header/raw caps
remain 256 / 256 KiB / 4 MiB and public complete objects <=2 MiB. No truncation.

Only this lane's exact inactive `scratch` is disposable. Keep all source,
preimages, artifacts, complete outputs, failures and dependencies. Host owner,
FD/maps and protected-hash checks precede cleanup; record actual free bytes.
No network, build, CI, push or release. PASS is this route's qualification,
not completion of P0--P3, 16.7, 16.8 or final installed artifacts.

## Pre-Execution Source Finding

The existing native command ABI does not carry CANCEL_ALL tag, tag-prefix or
campaign/cycle/level filters. Silently ignoring them would not be equivalent to
Python. Reject these Rust requests before static account creation (and before
callback command dispatch); keep Python V4 metadata because it affects matching.
The registered metadata control therefore has two Python accounts and two Rust
prelaunch rejections, not two fictitious Rust parity successes. Remaining
controls retain both backends: 96 requests, at most 94 accounts. Native scoped
cancel support remains an explicit unresolved capability; this guard is not
its implementation or a whole P0/P3 PASS. No native/Rust source change is made.

## Oracle Successor And Cold Recovery

The first two Python accounts returned complete outputs, then the new oracle
incorrectly required additive cold-report fields in the frozen streaming score.
Existing `scalar_report_assertions.py` explicitly separates those contracts.
The initial missing-producer diagnosis was wrong; the provisional unqualified
metric-source change is withdrawn before any further runtime. Preserve original
packets, FAIL and preimages. Reuse the shared numerical-score/cold-population
assertions, add pure observation tests for that separation, and cold-audit both
saved returns unchanged. No repaired public result, account replay or estimator
change is needed. Continue only the other 94 requests after source,
architecture, exact-wheel and cold gates; total accounts still at most94.

## Exact Expiry Completion Within The Account Ceiling

Use the two remaining account slots for native scalar GTD limit-buy controls:
open expiry gives no fill/equity1000; close expiry permits the prior path fill
at95, one residual contract and equity1005. Three bars, zero fees/funding,
opening100/high105/low90/close100 on the eligible bar. Old primitive expiry-bar
identity collides, so the exact timing identities must differ. No old account
is rerun; total requests98 include two unsupported prelaunch rejects and total
accounts remain96. Raw terminal facts must support the scalar expiry count.
Projection initializes/resets this counter and counts actual kind5 facts;
no native financial change. Move the scope guard to the existing lightweight
order-protocol module so cold projection imports do not acquire a Numba/compiler
dependency. Requalify all affected source/cold tests and architecture before the
two new accounts. Previous94 outputs stay unchanged and are cold rechecked.
