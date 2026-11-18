# Reusable Execution Runner: Source Qualification

18 November 2026 UTC. **PASS_RUNNER_SOURCE_NATIVE_NOT_RUN**.
[Admission](EXECUTION_RUNNER_WORK_SOURCE_ADMISSION.md),
[machine evidence](execution_runner_work_source_result.json),
[cleanup](../../maintenance/Q121_16_7_EXECUTION_RUNNER_SOURCE_CLEANUP.md).
Q121-16.7 and Q121-16.8 remain open.

## Gap And Implementation

The underlying reusable Rust executor already measures authoritative work.
Its PyO3 runner did not expose that producer, and the Python bridge rejected
the runner class. A diagnostic boundary/run count cannot replace account
starts, completed metric observations, submitted commands or committed fills.

| Boundary | New source behavior |
|---|---|
| Existing `execute` / `execute_typed` | Add keyword-only `work_capture=None`; the absent-capture branch delegates to the exact original executor function. |
| Observed execution | Reuse `execute_request_observed` and the existing shared capsule; no new account, ledger, reset policy or metric calculation. |
| Identity | Immutable request fingerprint; GenericExecution unit, opening included. No invented runner-generation or research task IDs. |
| Preflight | Exact runner class, separate marker `EXECUTION_RUNNER_ACTUAL_WORK_SCHEMA_VERSION=1`, existing compatible route/unit handshake. |
| Old/malformed wheel | Explicit unavailable only when permitted; malformed advertised capability rejects before dispatch. |
| Error ownership | Restore the runner after failed capsule preflight; count real dispatches only. Preserve original errors and distinguish committed-result adaptation from native-execution panic. |

Financial accounting, clocks, fees, margin, RNG, selection, output retention and
default execution are unchanged in source. The helper is focused in a separate
module rather than a second engine or a large addition to the main FFI file.

## What Was Verified

**817 current pure tests PASS:** 110 new runner protocol cases, 702 shared
capture/bridge/ledger/source-plan cases and five source-binding harness checks.
These all ran in this lane; the 702 are affected regression checks, not 702
new tests. No failures or skips occurred. Source tests prohibit real native
imports and release their explicit protocol doubles. Current architecture and
format checks on the two new Rust modules also PASS, without threshold changes.

Source checks confirm existing owner branches are unchanged and the default
Rust executor function body is byte-identical to its preimage. Protocol cases
cover marker/unit/type/fingerprint errors, old-wheel consent, capsule identity,
detached snapshots and existing owners. These are not financial executions.

Nine Rust tests are **authored, NOT_EXECUTED**. They cover default/capture full
dictionary parity, repeated reset and fresh probes, stale capsule rejection,
closed preflight, adapter error/panic identity, detached typed arrays through
release/rebuild/close and boundary overflow. Formatting parses source; it does
not establish compilation, borrow-check success or runtime accounting.

Independent read-only review found no actionable source issue. It identified a
remaining coverage item: direct native-execution error/panic composition through
the new owner. That must be addressed in native qualification; shared capsule
tests and source reasoning are not substituted for it.

## Resources And Custody

Guarded commands took 9.072652 seconds; scoped formatting 0.101472 seconds;
host cleanup 17.210151 seconds. Adding a conservative 180-second source/review/
final-publication allowance gives **206.384275 / 600 seconds**, under the
unchanged 06:45 UTC stop. This is a booking, not a latency benchmark.
Largest sampled source-tree RSS was 195,923,968 bytes, below 512 MiB.

Cleanup checked 149 host PIDs and 72,580 protected paths, reconciled four exact
source/document transitions and removed only empty inactive scratch directories.
No files or links were deleted. Scratch is zero; observed free delta was
**-110,592 bytes**, not positive recovered space. All source, artifacts, old
failures, data, private alphas, active environments and offline caches remain.

The protected parent plan content was recovered from Git HEAD plus the owner's
unrelated hunk and verified against the parent's exact hash. Its content archive
is not represented as an original filesystem-stat snapshot. Other edited source
files have direct pre-edit archives. The live owner hunk was not reverted.

## Next Required Work

No compilation, native build, account, optimizer or study ran here. The previous
`6af46c82` wheel does not advertise the new runner marker and is not current
qualification for this addition. Retain its earlier scoped receipts unchanged.

Next: close the native fault-composition witness, inspect/reuse eligible build
cache and register whole-peak capacity; then offline Rust tests, a default exact
wheel and actual reset/cancel/release/soak controls. Preserve the original gates
and historical INCONCLUSIVE results. Remaining owner families, financial metric
authority, whole-WFO joins, matched performance and final artifact/installed
qualification remain mandatory. No CI, push, release or phase promotion.
