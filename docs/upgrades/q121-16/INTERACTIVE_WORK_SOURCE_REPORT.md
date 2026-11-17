# Interactive Work - Source And Offline Qualification

17 November 2026 UTC. **SCOPED_INTERACTIVE_SOURCE_AND_OFFLINE_UNITS_PASS**.
Q121-16.7 and Q121-16.8 remain OPEN. This is source/compiled-unit qualification,
not a current release-wheel, public-account, performance or whole-phase proof.
[Admission](INTERACTIVE_WORK_SOURCE_ADMISSION.md),
[compile-footprint recovery](INTERACTIVE_WORK_STORAGE_SUCCESSOR.md),
[serial-stage recovery](INTERACTIVE_WORK_SERIAL_STAGE_SUCCESSOR.md),
[machine index](interactive_work_source_result.json).

## Implemented Boundaries

| Owner | Actual change and interpretation |
|---|---|
| Prepared Python callback adapter | Count/span begins immediately before invoking the user function, after context and writer readiness. Missing/suppressed callbacks and context/writer preparation failures are not dispatched callbacks. |
| Legacy callback helper | The actual function call receives a source span; command materialization after return remains a separate operation. |
| Interactive FullSession | Separate optional physical-work state on the existing account. Observes valid execution entry, command ingestion, successful attempts and committed steps/fills. No second account or scheduler. |
| Bar transaction | Commands/attempts remain physical work through retry/abort; pending fills are published as committed only at commit. Retry/abort discards tentative fill work, not real command-ingestion history. |
| Native surface | Additive `begin_physical_work_capture`, `physical_work_snapshot`, `finish_physical_work_capture`, plus `INTERACTIVE_PHYSICAL_WORK_SCHEMA_V1`. Snapshot is a detached dictionary with exact integer values. |

The native schema is `quantbt.session.physical_work.v1`. It is deliberately
different from metric-calendar probes. `scored_bars` is null with
`UNAVAILABLE_EXTERNAL_REDUCER_NOT_OBSERVED`; `six_counter_complete` is false.
Execution attempts or committed steps must not be relabeled as scored bars.
The caller supplies the lowercase SHA-256 run identity: native validates its
format, not the derivation of a complete strategy/request fingerprint. Full
caller/input lineage still requires the corresponding bridge qualification.

Attaching and reading a probe executes nothing. First structurally valid
execution entry records one account execution start; a constructor alone is not
counted. Preflight errors occur before this entry. Rejected submitted commands
count, but rejected planning previews do not. Generic liquidation events do not
become invented fill records. No funding, fee, risk or account predicate changed.

Typed metric probes and interactive physical owners cannot overlap. An active
observer cannot silently import a restored account as a pristine invocation.
Snapshot reads do not advance state. Detached values remain unchanged across
later execution/reset; finishing observation does not prohibit later financial
execution. Pending, uncertain and overflowed work stays explicit. A complete
physical prefix is not a successful financial result or complete six-counter
ledger; these statuses remain separate.

## Literal Transaction Witness

One symbol at price 100, multiplier 1, leverage 5, opening capital 10,000,
one-way fee 0.001. These are arithmetic controls, not an economic alpha study.
The baseline bar executes no order. The next bar buys one unit, is retried,
then buys one unit again and commits.

| Point | Attempts | Commands ingested | Committed steps | Committed fills | Pending fills |
|---|---:|---:|---:|---:|---:|
| Baseline committed | 1 | 0 | 1 | 0 | 0 |
| First tentative buy | 2 | 1 | 1 | 0 | 1 |
| After retry rollback | 2 | 1 | 1 | 0 | 0 |
| Second buy committed | 3 | 2 | 2 | 1 | 0 |

The resulting account equals the independent fresh single-buy reference,
including quantity, money and complete step output. A separate abort witness
keeps the ingested command but publishes no committed fill. Buy/close controls
finish flat at 9,999.8; capture-off/on outputs agree by bits across all step
fields. A margin-rejected 100,000-unit order counts one command and zero fills,
leaving equity 10,000. Counter overflow becomes unavailable, not saturation.

## Verification

| Executed scope | PASS |
|---|---:|
| Python callback/source-capture/cold wiring | 175 |
| Rust workspace targets, excluding native | 794 |
| Rust native FFI unit target | 76 |
| Total Rust | **870** |
| Architecture, including final source | PASS |

All thirteen authored interactive owner tests and two native identity/payload
tests executed. The workspace includes 528 engine units and affected integration
targets; no skipped/ignored tests are counted as support. Python tests cover
success/raise, missing/suppressed callbacks, context/writer failures, post-return
failures, lifecycle/context identity, staged rows and literal nested parentage.
Rust tests cover passive reads, actual counts, structural/business rejection,
retry/abort/commit, overflow/uncertainty, absolute window starts, reset/fresh
equivalence, typed-observer exclusion and frozen snapshots. The FFI payload
preserves `u64::MAX`, null scoring status and copy isolation.

Source dependencies for the already completed Python/workspace gates were
verified before reuse during controller-only recoveries. They were not rerun
to manufacture newer dates. Exact executed engine and native unit binaries are
retained with SHA-256. Rust financial fixtures ran; their account-start population
is not inferred from the number of tests. No Python financial account, optimizer,
research replay, release-wheel build, network, CI or release occurred.

## Failures And Resources

The first workspace compile omitted the previous producer's symbol-free test
profile and stopped at disk guard before any Rust test ran. Scratch sampled at
729,088,000 bytes; a later observation found free disk below the 5 GiB reserve.
This remains an operational FAIL, not retrospective resource PASS. Host-checked
cleanup removed only 111 unqualified Cargo files, recovering 728,563,712 bytes.

The symbol-free workspace then PASSed, sampled at 295,866,368 scratch bytes.
FFI compilation initially shared this tree and hit the 448 MiB combined cap
before FFI tests started. Its failure remains. The executed engine test binary
was retained, then 709 stage-local Cargo files were removed with host checks,
recovering 475,410,432 bytes. Fresh FFI compilation needed only 263,352,320 sampled
scratch bytes and PASSed. No test or accounting criterion was reduced.

Guarded commands total **286.621992 seconds**, including both failed compiles.
Separate measured recoveries took 6.523005 and 4.114390 seconds; final cleanup
took 17.408135 seconds. Conservative planning/report bookings are 600/120 seconds,
not a measured speedup. Sampled tree RSS peak was 1,136,623,616 bytes in the first
failed compile; no instantaneous process-tree peak or matched latency claim.
Test-symbol removal and serial scratch lifetimes did not change release flags,
financial algorithms, fees, RNG, callbacks or requested output.

Final cleanup checked 175 host PIDs and 50,934 protected files, including eight
authorized source/plan transitions backed by exact preimages. Only 553 inactive
scratch files were removed, no links; scratch zero. Observed free recovery
243,363,840 bytes; final free 5,902,000,128 bytes / 5,887,237 inodes. Retained at
cleanup 35,778,560 bytes within 64 MiB, before report/preimage publication.
[Cleanup](../../maintenance/Q121_16_7_INTERACTIVE_WORK_SOURCE_CLEANUP.md).
All historical/current source, wheels, outputs, failures, logs, test binaries,
data, environment and offline cache remain.

## Remaining Required Work

The previous `7c97b682...` native wheel is retained historical evidence for its
source, not qualification of these new native methods. A current artifact and
actual direct/public controls remain required; batch further Rust source work
before rebuilding where dependencies permit, rather than rebuilding per helper.

Feedback-session, numeric/block/batch and process-worker attachment/export and
full WFO joins remain. The independent numeric call-site map specifically found
that one batch callback can be repeated in per-candidate logical diagnostics;
those values must not be summed as physical dispatches. Metric observations,+sparse-gap execution, terminal path padding and cancellation need separate joins.
Existing field names are not a substitute for those actual observations.

Remaining Numba/portfolio owners, financial bar-controller scoring calendar,
active cancel/reset/plateau soak, affected matched performance and final 16.8
artifacts/installed consumers/310 records/96 work packages also remain OPEN.
This source tranche does not waive any family, promote a performance verdict
or establish economic superiority.
