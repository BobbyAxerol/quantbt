# Reactive Scoring Calendar: Source Qualification

19 November 2026 UTC; baseline `012038d`. Implements the
[registered source increment](SCORING_CALENDAR_SOURCE_ADMISSION.md) within
Q121-16.7/R04. **SOURCE_AND_STANDALONE_DOMAIN_PASS; NATIVE_FFI_AND_PUBLIC_OPEN**.
See the [machine-readable result](scoring_calendar_source_result.json).
This is not a whole-WFO, financial-parity or release certificate.

## What Changed

An O(1), default-off domain probe records the validated absolute scoring window
and actual scalar-reducer entry/completion. Both regular and sparse/block native
loops use the existing reducer call. A bar counts as scored only after that
original reduction succeeds; the initial visited bar counts once. It is not
inferred from requested horizon, marks, returned array length or daily samples.

The separate schema `quantbt.reactive.scoring_calendar.v1` declares unit
`reactive_scalar_reducer_calendar_bar_visits_v1`. It retains entered/completed
counts, last coordinates, pending bar, finalization and explicit invalidity.
Successful early liquidation retains a shorter valid prefix. Failed reduction
retains entered/pending work without inventing completion. Full visits followed
by a callback failure do not become successful complete coverage. Counter
overflow becomes unavailable with a reason, never a saturated or fabricated zero.

Existing `ReactiveWorkCaptureV1(binding, scoring=True, calendar=True)` opts in
through the same once-only bridge. Capability/class/getter checks precede capture
attachment; old wheels reject the request. The snapshot is detached, immutable
and copy/pickle-safe. Batch callback ownership carries no candidate score bars;
ordered candidate receipts remain separate. No new execution endpoint, account,
scorer, optimizer, model or RNG state is introduced.

V1 physical/reducer field sets, `scored_bars=None`, `six_counter_complete=False`
and default calls are unchanged. The new calendar also keeps six-counter and
caller-lineage qualification false. Cross-checking physical observations does
not derive or repair missing counts. Original financial exceptions and captured
output custody remain primary if telemetry validation also fails.

## Executed Tests

| Layer | Actual Result | Scope |
|---|---|---|
| Snapshot/strict transport | 396 PASS | Exact types, identity, units, lifecycle, batch, invalidity, bounds, immutability and serialization |
| Existing capture bridge | 33 PASS | Default-off, preflight, once-only dispatch doubles, failure priority, detached custody and physical cross-check |
| Source placement | 10 PASS | Export placement, validated window binding and both reducer call paths; source inspection, not FFI execution |
| Affected V1 regression | 367 PASS | Six existing reducer/capture/process/mixed-batch/physical suites; source/cold doubles |
| Domain producer | 11 PASS | Actual standalone `rustc --test` binary, including early stop, error, overflow and detached snapshots |
| Publication controls | 6 PASS required by exit receipt | Missing/failed/skipped/duplicate assertion-roster rejection |
| Architecture | PASS | Existing limits unchanged |
| Native source syntax | PASS | Rust formatter parser only; not linked type-check or PyO3 runtime proof |

The first four rows are 806 distinct current Python cases, not accumulated rerun
counts. The 11 Rust domain units are separate. Nine native integration/getter
tests are authored but **NOT_EXECUTED** in this source-only admission. Independent
read-only Rust review found no actionable issue in the scoped binding/finalization
logic; that review is not compilation or financial validation.

No native module imports, accounts, optimizer proposals, fits, wheel builds,
installs, financial-data decodes or timing benchmarks were performed. The exact
exercised domain binary and all logs/JUnit/source seals are retained locally.

## Compatibility And Remaining Work

The prior `c65aeaec...` wheel is historical for changed Rust inputs and does not
qualify this new capability. Before public use: compile/link the full native
source, execute the affected native getter/batch/error/reset tests, build and
verify an exact candidate, then run bounded original-owner controls and the
affected process/WFO transport witnesses. Those are still required; a source
snapshot or matching metric count is not a substitute.

Whole-study expected-leaf lineage, other route-specific scoring units, R04
completion, performance measurements, remaining lifetime coverage and final
installed artifacts stay open. Completed optimizers are not rerun to fabricate
lost historical work counters. This lane does not close Q121-16.7/16.8 or P0--P3,
change methodology/defaults, or authorize CI/release.

## Custody And Resources

The [admission](SCORING_CALENDAR_SOURCE_ADMISSION.md) budgets 900 command seconds
including 180 for publication, one worker/thread, source RSS 512 MiB/compiler
RSS 2 GiB, scratch 256 MiB and retained 96 MiB. Preserve 5 GiB disk plus remaining
forecast. The result index and its final host-custody receipt are authoritative
for measured costs, free-space delta, source pins and exact cleanup inventory.

Only this lane's ignored inactive scratch is eligible for deletion. The exercised
compiler binary is copied and SHA-256 verified before cleanup; source, old FAILs,
artifacts, private inputs, current environments and offline dependencies stay.
Two complete host-visible protected hash passes are required at exit. Original
test harness bytes for the publication-only action extension were reconstructed
by an exact reversal and verified against the executed registration hash; this
does not claim their original filesystem stat metadata was preserved.
