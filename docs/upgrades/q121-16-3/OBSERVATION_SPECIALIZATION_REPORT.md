# Native FX/Mark Observation Specialization

Status: **CORRECTNESS_PARITY_PASS / PERFORMANCE_NOT_CLOSED / Q121-16.3_OPEN**.

Historical round result, retained unchanged in meaning. The separately approved
[scheduler/transaction successor](SCHEDULER_TRANSACTION_REPORT.md) now passes
bounded artifact comparisons and the original730Dfixed pilot. It does not turn
this round's negative timings/timeouts into PASS or certify the parent phase.
Local candidate only; not a phase-wide performance certificate or release.

## Implementation And Artifact

Commit `fa3aa88` avoids cloning unrelated lifecycle/funding metadata when an
event only observes FX or a mark. It borrows lifecycle state, stages the valuation
frame and uses the existing validation, commit, report and package transaction
tail. Other economic actions still stage the original cloned lifecycle state.
There is no new execution engine, FFI bridge, production reference switch,
API/ABI/version change, strategy change or retention reduction.

Native `0.4.4`, candidate `002`, was built offline from source-pin set
`a8fd2f979132985744dd8589c19c7f32a0dd2837a8cf39fab305700312d9d545`.
Wheel SHA256: `5d88290d5ccfe20fc29db2e68f13568be2bb09dc4077ff444f954729196aa4bc`.
Extension SHA256: `5580e01fca68427f59e5f704b10aaad56059f14447165a3e4666f15f62549d25`.
The primary environment and historical candidate `001` are not replaced.

## Correctness Evidence

All invocation paths below are beneath `.maturin/q121-16-3/attempt-001`.
Overlapping tests are not added into a unique phase-wide test count.

| Invocation | Result | Meaning |
|---|---|---|
| `native-observation-rust-oracles-01` |4 passed |Includes 1,152 seeded differential cases over three retentions; original clone-path reference, shares/overflow/invalidity, rollback, fees and funding continuation. Compile + test: 159.02 s; actual four tests: 0.05 s. |
| `native-observation-lifecycle-regression-01` |41 passed |Carry lifecycle/review, funding history, product lifecycle and native financial observations. 342.72 s including release compilation/linking. |
| `native-observation-wheel-build-01` |PASS |212.06 s offline source-bound build; peak tree RSS: 1,016,623,104 bytes. No publication. |
| `native-observation-candidate-extract-01` |PASS |Exact wheel/extension staging, no site-packages modification. |
| `native-observation-artifact-differential-01` |PASS |Historical/current artifact subprocesses: every exposed native output field and the complete financial score snapshot match across score/compact/audit, including all physical/daily buffers. Repeated fresh accounts are deterministic. |
| `native-observation-python-regression-01` |498 passed, 57.11 s pytest |Current candidate `002`: financial WFO, carry, financial packages/orders, recorded reports, observation contracts and artifact-tool controls. Source unchanged; this is test execution, not financial-study runtime. |

The artifact differential explicitly verifies the only Rust source differences
are the two approved implementation files and their test module. The old wheel
is a historical reference, not a current-source-qualified artifact after this
change. Missing/changed artifact members cannot fall through to site-packages.

## Bounded Performance: Not A Universal Speedup

Predeclared fixed 30-day real-input control, one warm-up then five score repeats per
artifact, serial independent processes; timing includes execution/binding and
score reduction but excludes one-time source/request preparation and snapshot
comparison. Both keep the same requested observations, callbacks and economics.

| Measurement | Historical | Specialized |
|---|---:|---:|
| p50 seconds | 1.001632 | 1.210455 |
| p95 seconds | 1.273729 | 1.342547 |
| Process high-water RSS bytes | 253,894,656 | 254,738,432 |

Observed p50 is 20.85% slower and p95 about 5.40% slower in this bounded run. Do not
report this as performance PASS or dismiss it as proven noise. Five repeats,
fixed artifact order and one fixture do not establish an all-workload regression
model either. All timings are retained; no threshold or repetition was changed
to make them green. Correctness PASS does not override this performance result.

The historical 730-day carry pilot was stopped at 300.54 seconds before its first
control completed. That is a censored runtime, not an exact baseline or a valid
speedup denominator. The same registered 730-day controls were repeated with
candidate `002` through `public-carry-fixed-pilot-02`. This invocation also reached
RESOURCE_GUARD at 300.435 seconds during control 0 (lookback 3 / entry 0 bps), before
any completed account receipt; controls 1 and 2 were not reached. Preparation
completed in 2.458 seconds; peak observed tree RSS was 332,230,656 bytes. Both
failures remain retained. There is no completed 730-day paired runtime or speedup claim.
The long carry study is **NOT_ADMITTED**; do not raise the guard, reduce scope
or call the operational stop a PASS.

### Next Profiling Target, Not A Proven Root Cause

The narrow change removes one unnecessary clone, but did not establish a useful
public performance improvement. Source review finds additional global work in
causal-clock admission: `causal_clock.rs` stages `self.clone()` and calls
`validate_graph()`, which rebuilds streams, predecessors and the topological
check over retained entries for each admitted batch. Carry still clones lifecycle
state on non-observation actions. These are **profiling hypotheses**, not measured
attribution percentages. No scheduler, funding transaction, capacity or clock
semantics were changed in this approval. A broader performance patch needs a
separate bounded profile, original-path differential and explicit scope approval;
candidate `002` is not a release/default performance promotion.

The additional bounded 90-day profile (`carry-observation-profile-90d-01`) completed
with VALID measurement, 2 fills, 90 daily and 4,607 physical observations. It reports
12.565 s execution/binding, of which 368 native `advance_orders` calls account for
11.286 s (about 89.8%); reduction is 0.808 s. Source/reference preparation (6.235 s)
and request/hash (0.663 s) were measured under cProfile and are not compared as an
uninstrumented speedup. This localizes the remaining cost inside native advance,
but does not measure individual Rust function attribution or prove the scheduler
hypothesis. This is not a shortened replacement for the 730-day study.

## Cleanup And Recovery Proof

Two host-verified cleanup rounds preserve 4,904 / 4,914 protected files with no
mismatch and no busy owners. Exact native wheel/data/logs/failed receipts remain.
Actual observed free-space recovery totals 176,881,664 bytes (168.6875 MiB); no
environment or service was removed. Between rounds, candidate `002` staging was
restored from the exact wheel and cold-imported successfully with a new
source-bound receipt; the original candidate receipt was not rewritten.
Staging and build caches are now removed and require verified restoration
before reuse. Retained lane: about 15 MiB, below the 64 MiB cap.
See [cleanup receipt](../../maintenance/Q121_16_3_OBSERVATION_CLEANUP.md).

## Scope And Remaining Gates

No optimizer attempt, parameter/range/horizon change, ML retraining, new data
download, CI or release is part of this specialization proof. The real 128-trial /
28-fold studies, representative 256-attempt Mode 5 control, remaining mode/schedule/
sampler qualification and final Q121-16.3source/cleanup closeout remain separate
open gates. See [integration progress](INTEGRATION_PROGRESS.md).
