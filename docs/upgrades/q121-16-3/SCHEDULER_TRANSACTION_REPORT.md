# Native Scheduler And Transaction Performance

Status: **LOCAL_OPTIMIZATION_AND_FIXED_PILOT_PASS / Q121-16.3_OPEN**.
This is a local Q121-16.3 continuation, not parent-phase or release approval.
The [registration](scheduler_specialization_registration.md) fixes contracts,
artifact roles, resource limits and the unchanged 300-second carry pilot guard.

## Measured Cause

Candidate `003` is an explicitly instrumented local build. The fixed real-input
90-day profile retains 3,142 carry events, 360 opportunities, 90 decisions,
367 actual callbacks, 2 fills and all 4,607 physical / 90 daily observations.
Request identity is unchanged from the earlier 90-day control:
`d2473df2ad0c4c2396354631dcc79459039b4d6d86b3c38b2bd8152b1ebb820f`.

| Rust Span | Calls | Seconds | Interpretation |
|---|---:|---:|---|
| Full graph validation | 1,202 | 5.732273 | Rebuilds source edges and topological validation over retained history. |
| Admission clock clone | 1,202 | 1.769653 | Copies retained clock metadata for each admission. |
| Dispatch scan | 4,516 | 1.009289 | Repeated scan over retained entries, including dispatched history. |
| Account-feedback outer clone | 269 | 0.307373 | Additional preflight clone before graph admission. |
| Carry lifecycle clone | 540 | 0.008877 | Not the dominant cost in this fixture. |
| Observation capture | 4,607 | 0.119815 | Requested output is retained, not skipped for speed. |
| Decision-view construction | 367 | 0.225972 | Includes growing known-report projection; not optimized here. |
| Account commit, inclusive | 269 | 4.297848 | Overlaps scheduler work; **do not add to the above**. |

Execution/binding totals 11.815172 seconds under profiling. Instrumented timing
is diagnostic, not the uninstrumented performance gate. Source preparation and
request hashing are separate; no optimizer, Ridge fit or economic study ran.
Source pins and every duration/counter remain in the original profile receipt.

## Changes

- A derived dependency-ready ordered index replaces full-history dispatch scans,
  preserving the original `(time, microstep, phase priority, source, sequence, id)`
  order and source/explicit dependency eligibility.
- Generated source-appends use bounded immutable preparation and atomic publish.
  Unknown/invalid/splicing cases keep the original clone/full-graph validator,
  including error precedence. External arbitrary batches keep full validation.
- Financial preflight validates the complete generated batch without cloning the
  clock on the append path. It remains before financial commit; publication
  repeats checks on the unchanged clock, with no new financial engine or replay.
- Original causal entries, timestamp capacities, actor knowledge, source identity,
  dispatched history and checkpoint/reset isolation remain. The index is derived
  scenario-local state, never a replacement for retained evidence.
- Profiling is non-default. Candidate `003` is `PROFILING_ONLY`; candidate `004`
  must use the default non-profiling build. Both are native `0.4.4` locally, with
  unchanged public Python endpoint/ABI and no primary-environment replacement.

## Correctness Evidence

Under `.maturin/q121-16-3/attempt-001`:

| Invocation | Result | Scope |
|---|---|---|
| `scheduler-profile-wheel-build-01` | PASS | Offline profiling build, source unchanged; not a release build. |
| `scheduler-profile-oracles-01` | 22 passed | Literal carry, continuous boundary and artifact-role/tool witnesses. |
| `scheduler-rust-profile-90d-01` | PASS | Actual Rust timings above, original request identity and VALID measurement. |
| `scheduler-indexed-rust-regression-01` | 382 passed | Entire engine unit suite, including independent original scan/clone/graph differential, exact errors/trace, actor observations, source splices/high-bit collisions, rollback, checkpoint/reset and index reconstruction. Test execution 0.83 s; total 168.03 s includes compilation. |
| `scheduler-default-wheel-build-01` | PASS | Offline non-profiling candidate004 build, 230.27 s including compilation; Rust source pins match the regression invocation. |
| `scheduler-default-candidate-extract-01` | PASS | Exact wheel/member binding; primary environment unchanged. |
| `scheduler-default-differential-30d-01` | PASS | Complete native/financial-score snapshots agree across score/compact/audit; fresh-account determinism, no field omissions or tolerance relaxation. |
| `scheduler-default-differential-90d-01` | PASS | Same complete comparison on 90 days; wrapper 143.16 s includes both artifacts, all retentions and preparation. |
| `public-carry-fixed-pilot-03` | PASS | All three original 730-day controls finish under the unchanged 300-second guard; 22.43 s pilot, 25.05 s wrapper, zero optimizer attempts. |
| `scheduler-default-python-regression-01` | 500 passed | Financial WFO, native carry, public financial packages/orders, recorded reports, observations and candidate/comparison tools; 44.68 s pytest, unchanged source. |
| `scheduler-default-architecture-01` | PASS | Existing module ownership/import-boundary gate; no threshold increase. |
| `scheduler-default-candidate-restore-01` / `scheduler-default-restored-import-01` | PASS | Current-source exact-wheel restoration and cold import after build/import scratch removal; no site-packages replacement. |

No receipt was rewritten. The previous negative 30-day performance result and
both 730-day timeouts remain valid historical results. A microbenchmark or Rust
test PASS does not replace current-artifact output parity and full pilot timing.

## Matched Default-Build Measurement

Historical candidate002 and current candidate004 execute the same fixed real-input
request independently. One warm-up precedes five measured score runs per artifact;
compact and audit each run once for complete output comparison. Timing includes
execution/binding and financial reduction, not source preparation or snapshot
comparison. The 90-day comparison is secondary bounded evidence, not a new
all-workload gate. No model, optimizer, recipe or financial data changed.

| Horizon | Historical p50 | Current p50 | Historical p95 | Current p95 | Peak process RSS, historical/current |
|---|---:|---:|---:|---:|---:|
| 30 days | 1.337313 s | 0.199082 s | 1.631636 s | 0.231304 s | 253,710,336 / 253,349,888 bytes |
| 90 days | 15.848975 s | 0.647575 s | 17.079832 s | 0.661225 s | 277,561,344 / 275,648,512 bytes |

The 30-day p50 ratio is 0.148867 (about 6.72x faster); the secondary 90-day
ratio is 0.040859 (about 24.47x faster). These are fixed-control measurements.
Five measured samples give descriptive p95, not a statistically certified tail
latency bound. RSS is process high-water including shared preparation/imports,
not an isolated allocation count for the scheduler.

Default candidate004 has Rust-source-pin SHA-256
`fd5c6ed8706c8c44094c7512b61116f5d4e2e172629b22c646d0b0885eead843`,
wheel SHA-256
`40cf9f192d5d0764907917314ef186ce0c4ee435aab408331fcca3d559599576`
and extension SHA-256
`c7e5bfa0ad1a18354d7cc6792f98338645500623ae8dfd9bbad3547f4c3ac016`.
Historical candidate002 is retained as a historical artifact, not relabeled as
matching current Rust source. Profiling candidate003 is not used for this timing.

## Original 730-Day Pilot

The original 2020-01-02 through 2022-01-01 window, exact source facts, policies,
retention and 300-second guard are unchanged. Shared source preparation is
2.512327 s; total pilot is 22.432737 s. The native account is not forcibly flat
at the end. Process high-water RSS is 394,608,640 bytes (376.33 MiB).

| Lookback / entry bps | Prepare + execute + reduce | Daily / physical observations | Fills / callbacks | Status |
|---|---:|---:|---:|---|
| 3 / 0 | 7.104128 s | 730 / 37,304 | 2 / 2,957 | VALID |
| 30 / 1 | 6.255944 s | 730 / 34,264 | 0 / 1,214 | ZERO_VARIANCE |
| 60 / 2 | 6.108866 s | 730 / 33,826 | 0 / 1,068 | ZERO_VARIANCE |

Control0 retains terminal short15,300 lots, NAV34,387.53972574 and exact NAV-path
hash `8e43953f841183ef8287f6c4821e367c9fd6f69ccf23ba851b856c551201a734`.
These are fixture outputs, **not an economic promotion or venue calibration**.
Two fills do not establish campaign-level robustness. The flat controls retain
NAV20,000, null Sharpe and their explicit zero-variance reason. They are not
profitable observations or score0; only the separately approved IS optimizer
policy may prune such attempts, counting them within the unchanged128budget.

The two old first-control timeouts remain censored failures. They give no exact
old 730-day runtime, no result for the other two controls and no matched 730-day
speedup ratio. In particular, do not divide300by the new pilot total or infer
full-WFO speed from the 30/90-day comparisons.

## Ownership And Coverage

The Rust suite compares generated scheduling against independent original
header/clone/full-graph/scan logic and compares rebuilt indexes after each
transition. Existing generated-batch tests additionally cover accepted batches,
receipt delays, same-instant watermarks and failure rollback. This is a bounded
tested corpus, not a proof over every possible event graph.
Read-only independent review found no actionable correctness defect; its test
suggestions are not counted as executed tests. No new engine, Python callback
policy, data repair, sampler draw or Ridge target was introduced.

## Remaining Before Long Study And Parent Exit

Seal the long-queue work/output forecast using this actual fixed-pilot evidence.
Fixed-pilot runtime is no longer
blocked, but activity support, complete per-fold native/meta measurement,
remaining mode/schedule/sampler and mutation matrices, obligations/accounting,
final source qualification and phase closeout are still open. No long optimizer
has started; its completed full-workload latency/RSS cannot be inferred here.
No installed-core, remote, release or later-subphase certificate is made.

## Resources And Cleanup

Serial builds/tests respected the one-thread,2GiBRSS/4GiBscratch/64MiBretained
and5GiBfree-reserve limits. Build high-water RSS was1,027,776,512bytes;
current-candidate fixed pilot used394,608,640bytes process high-water.
These are separate process/workload measures, not one summed RSS number.

The [terminal cleanup](../../maintenance/Q121_16_3_SCHEDULER_CLEANUP.md)
verifies5,000then5,010protected files against host ownership, preserves every
artifact/data/failure and records174.71MiB immediate free-space recovery across
two removals. Final available space was13.63GiB; retained evidence22.64MiB.
Exact-wheel restoration/cold import passed between removals. All round workers
are terminal; cleaned staging is not advertised as a still-installed consumer.
