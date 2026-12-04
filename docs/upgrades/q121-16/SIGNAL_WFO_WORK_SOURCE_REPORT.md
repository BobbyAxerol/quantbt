# Signal WFO - Original-Owner Work Capture Source Qualification

17 November 2026 UTC. **SOURCE_PASS / NATIVE_TESTS_AND_ARTIFACT_NOT_RUN**.
Under the [admission](SIGNAL_WFO_WORK_SOURCE_ADMISSION.md),
[import recovery](SIGNAL_WFO_SOURCE_IMPORT_SUCCESSOR.md),
[review successor](SIGNAL_WFO_REVIEW_SUCCESSOR.md) and owner
[completion contract](COMPLETION_EXECUTION_CONTRACT.md).
Operational [publication](SIGNAL_WFO_PUBLICATION_SUCCESSOR.md),
[custody reader](SIGNAL_WFO_CUSTODY_MEMORY_SUCCESSOR.md) and
[current-image RSS](SIGNAL_WFO_HOST_RSS_SUCCESSOR.md) recoveries retain all FAILs.
[Machine index](signal_wfo_work_source_result.json),
[cleanup](../../maintenance/Q121_16_7_SIGNAL_WFO_SOURCE_CLEANUP.md).
Q121-16.7/16.8 remain open. No CI/release or completed-study replay.

## Implementation And Use

Existing `NativeWfoRuntimeV2` fold workers now have default-off work capture on
six single-batch shared/per-fold/prepared score and selected-audit surfaces.
The implementation observes the original `NativeExecutionRunnerV1` and its
FullSession probe, not a substitute account or a command-count estimate.
Signal records use a distinct versioned schema, `GENERIC_EXECUTION` and
`full_session_metric_calendar_steps_including_opening_v1`. Native execution
starts, completed calendar steps, commands and fills remain separate from
queued/construction/budget failures and unknown tails.

Prospective API, requiring a newly qualified native artifact:

```python
from quantbt.backends.native_wfo import SignalWfoWorkCapture

capture = SignalWfoWorkCapture()
matrix = runtime.score_prepared_batch(batch, work_capture=capture)
work = capture.snapshot()
```

Use a fresh capture for each physical score/audit invocation. Default calls do
not inspect optional capabilities or pass a native capture keyword. Explicit
signal capture fails before dispatch on missing/wrong capability; native version
0.4.4 alone is not proof. Native marker, exact classes and general capability
`native_wfo_signal_actual_work_v1` must agree. The financial descriptor retains
its original22capabilities. Signal and target capsules/units are not coerced.

Raw output and the invocation capsule survive adaptation errors. A pre-admission
validation/ingestion/budget rejection leaves the capture unarmed; once admitted,
it cannot be rearmed. Detached publication storage is shared safely with workers,
but account/order/RNG state is not shared between candidates. Late workers cannot
reopen a frozen failed invocation. Score/reset/close now share an RAII activity
lease through capture finalization; generation cannot change during that lease.

## Actual Verification

| Gate | Evidence / Limit |
|---|---|
| Current pure source tests |721PASS; eight source suites plus four harness nodes. Exact parser/adapter bodies, strict schema/identity/unit/roster, once-only/error custody, default delegation and pre-admission reuse. No installed facade/native/JIT import. |
| Architecture |PASS at unchanged1000line threshold; runtime facade993lines. Validation and capture/adaptation moved to existing focused modules. |
| Custody/RSS tools |17current pure PASS: nine differential/hash-chain cases and eight explicit-unit/invalid-RSS cases. Earlier nine PASS are not added again. |
| Historical target readback |All299calls,295captured calls/888captured slots, four off calls/12unknown slots. Full native/parser wire equality and original request/status joins. |
| Original measured target counters |881starts/openings,57,737,216opening-inclusive steps,1,762commands/fills; seven queued nonexecution rows. These are old captured accounts, not new executions. |
| Independent review |Two initial read-only reviews and one final challenge. No unresolved source finding; inherited lifecycle race and coverage gaps addressed in source. |
| Rust/FFI |Tests authored, **NOT_RUN**. Includes off/on financial bits, worker plans, selected audit, cancel/deadline/budget/poison, identity contention and lifecycle admission. Compilation/native concurrency remain unverified. |

The cold consumer compiles the frozen numeric codec once and reads retained
packets; it does not import the old runtime worker or execute an account. Its
0.757369967seconds is a cold-proof cost, not a matched performance speedup.
The721count is the current suite, not721plus the earlier713PASS run. Initial
eager-import collection FAIL and oversized-facade architecture FAIL remain
unchanged in the work ledger. Neither involved a native execution.

## Resources And Custody

Guarded commands17.146415806seconds including both FAILs; maximum observed tree
RSS91,496,448B for those original source gates. Later guarded ledger153.428544740
seconds includes the initial publication's conservative120second alarm booking,
not a measured120second run. Add original cleanup15.802814614seconds, failed
cleanup0.590817066seconds, successful cleanup0.445721725seconds, final publisher
13.006935146seconds and120seconds planning/publication:303.274833291seconds
before the last append-only custody. Cap600seconds/RSS512MiB unchanged.
New finance/native/compile/build/optimizer/fit/network
calls: **zero**. No source-data/alpha/artifact/evidence deletion.

Host157PIDs/63,718protected paths and11authorized preimage transitions checked;
zero files/links deleted, scratch zero. Retained6,037,504B before publication
within48MiB. Observed cleanup free delta **-45,056B**, final5,777,907,712B and
5,872,555inodes. This is not new reclaimable capacity or another429-group dedup.

Subsequent publication retained two terminal resource FAILs, one pure setup
FAIL and one nested-owner FAIL, plus a cleanup FAIL. The startup/terminal
counterexample shows raw `ru_maxrss=575,373,312B` is not the current image's
procfs HWM; it must not be interpreted as proved575MiB account/harness usage.
The original measurements/FAILs are unchanged, not retrospectively PASS. An
additional prelaunch refusal occurred before child execution when pure was red.

The qualified publisher now has one original lock owner and current-image
VmHWM74,936,320B; raw rusage575,373,312B remains in its packet. Host150PIDs/
63,767protected files verified,1,838source pins checked, scratch0, retained
10,932,224B before final docs and free5,769,060,352B/5,872,482inodes. The corrected
test-scratch cleanup removed257files/five internal links, preserved all source
pins, freed1,122,304B and measured VmHWM21,725,184B. An earlier cleanup removed
the first test scratch too but failed its rusage predicate; no deletion is
replayed or relabeled. The iterative reader bounds decoded history but is not
claimed as the cause/cure of the launcher's raw high-water counter. No benchmark
speedup is claimed from these cold operational recoveries.

## Invalidation And Remaining Work

The a678b03a wheel remains historical and cannot acquire this new capability
from Python source. Shared capture/activity changes require current batch/FFI
tests, a separately admitted native producer, exact-wheel surface/ownership
proofs and affected signal/target actual controls/lifecycle qualification.
The previous target144-cycle report remains valid for its original artifact,
not a current-source certificate. Scientific accounts/outcomes are preserved;
no optimizer rerun is justified by these telemetry-only changes.

This module observes single-batch execution, not full strategy generation or
the entire public WFO six-counter lineage. RC04signal/target current-source
runtime, other RC owners/soak, full WFO, strict matched performance and final
16.8source/artifact/installed/coverage/handoff remain mandatory. Next action is
prospective serial Rust-test/build resource admission; old peak forecasts must
not be assumed to fit the remaining disk headroom. No full-phase PASS claimed.
