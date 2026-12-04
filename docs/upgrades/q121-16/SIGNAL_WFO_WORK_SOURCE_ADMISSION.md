# Signal WFO Original-Owner Work Capture - Source Admission

Prospective 17 November 2026 UTC, baseline `24cb967`, under the owner
[completion contract](COMPLETION_EXECUTION_CONTRACT.md). Required by
[RC04/RC12](REMAINING_RESET_CANCEL_SOAK_MAP.md#minimum-finite-future-public-roster),
guide [03](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-03),
[09](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-09),
[15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [tests42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan).
This is existing signal-WFO observation, not a new endpoint/account/WFO method.

## Frozen Contract And Write Set

`NativeWfoRuntimeV2` already uses persistent fold runners and a worker pool.
Add keyword-only, default-off capture to its single-batch score/audit surfaces.
Use original `NativeExecutionRunnerV1.execute_request_observed` and the existing
FullSession probe; do not count requested command tapes, rows, metric samples
or FFI attempts as account starts. Keep every default None branch, economic
calculation, worker queue order/cost sort, RNG, optimizer observation and output
field identical. Strategy-generation/callback authority remains separate.

Reuse the current invocation-local candidate/fold custody state for signal and
target owners, with an Arc-backed detached publication sink safe for native
workers. It owns only observations, never account/order/RNG state. Each row
retains canonical input ordinal, request hash, real progress/commits and final
output ordinal. Unknown worker/channel/panic tails remain unknown; explicit
queued cancel, deadline, construction and preexecution budget failures attest
nonexecution only at their actual branches. One used capture cannot be rearmed.

Signal schema is `quantbt.signal_wfo.actual_work_capture.v1`, marker
`SIGNAL_WFO_ACTUAL_WORK_SCHEMA_VERSION=1`, general native capability
`native_wfo_signal_actual_work_v1`, exact native classes
`NativeSignalWfoWorkCaptureV1`/`NativeSignalWfoWorkSnapshotV1` and matrix getter
`actual_signal_work_v1`. It uses `GENERIC_EXECUTION` with
`full_session_metric_calendar_steps_including_opening_v1`; no coercion to target
units/schema. Existing target schema/classes/marker/getter remain unchanged.
Old/missing marker/capability must fail before dispatch when signal capture is
explicitly requested, not inferred from native version0.4.4. Existing financial
envelope descriptor need not claim this nonfinancial observation interface.

Share strict Python row/progress parsing through explicit typed contract
parameters, preserving target defaults and rejection behavior. Signal and target
capsules/expected identities are not interchangeable. Native output and capsule
must be preserved before fallible public adaptation, including original errors;
no execution replay to recover telemetry. No automatic full-WFO/six-counter or
strategy-generation qualification is granted by a valid detached batch record.

Source write set: batch runtime/custody and focused Rust tests, native FFI
delegation/formatter/capability plus focused tests, existing Python WFO capture/
row-parser modules and focused new signal wrappers/tests, related docs/plan.
Keep financial engines, all other endpoints, ML/search/selection, account clocks,
fees, sizing and sampled scientific evidence unchanged. No architecture threshold
increase. Each writer owns disjoint files and stops before source sealing.

## Verification And Invalidation

Pure tests: schema/route/unit/identity/roster negatives, immutable output, unique
call/generation ownership, missing and wrong native capabilities, no-mutation
preflight, once-only boundary, cancellation/nonexecution/partial-unwind records,
post-finance adaptation error preservation. Run all affected target consumers
and parse retained target captures losslessly without account replay.

Author Rust tests for original default/off/on bit parity, score/selected audit,
unsorted IDs/cost dispatch/output mapping, queued cancel/deadline/budget/poison,
reset/reuse/unwind and capacity/foreign-owner failures. Rust execution/build and
actual signal/native controls need a separate measured-resource admission after
source gates; this source grant does not compile or run native accounts.

Current a678b03a cannot gain the new capability from source. Changes to shared
capture lifetime also require affected target/current-native requalification;
the prior144-cycle artifact-bound report remains historical, not silently
promoted. Preserve every old PASS/FAIL, raw/native result and source preimage.
Final wheel/sdist/installed/whole-phase qualification remains in16.8.

## Resources And Cleanup

Fresh source-only hard stop02:00UTC18November, <=600command seconds total,
<=120seconds/command; one source/numeric thread, RSS<=512MiB, new retained<=48MiB,
synthetic scratch<=32MiB, RAMavailable>=512MiB, disk>=5GiB plus remaining80MiB
forecast/inodes>=10,000. Zero native execution/compile/build/optimizer/fit/network/
CI/release. Offline Rust command/build admission will budget existing fixture
worker pools and serial scratch separately, before execution; no assumed cleanup
credit. Current bounded inventory established0new reclaimable bytes.

Archive exact touched preimages before edits; source/hash/negative/architecture
gates before promotion. Only this lane's ignored inactive synthetic pytest/temp
scratch may be deleted after host PID/FD/maps and protected hashes. Preserve
source/Git/artifacts/binaries/evidence/data/alphas/env/offline dependencies. On a
new failure retain output/debit first and document a narrow successor; no blind
retry or old study replay. Q121-16.7 and16.8 remain open, no CI/release.
