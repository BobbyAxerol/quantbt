# Reusable Execution Runner: Source Admission

18 November 2026 UTC, baseline `8b350d1`, within Q121-16.7 and the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md). Previous goal turn was
PROGRESS: finite RC06 public wrappers qualified, with all failures preserved.
Read the [phase plan](../../../upgrade/implement.md#q121-16-7), detailed guide
[03](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-03),
[15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-42).

## Confirmed Gap

`NativeExecutionRunnerV1.execute_request_observed` already delegates to the
same authoritative FullSession producer as immutable requests. The mutable
PyO3 runner's `execute` and `execute_typed` do not expose it, and the Python
capture bridge rejects that owner type. Boundary/run counts are not substitutes
for native starts, commands, fills or completed metric observations.

## Exact Change

Add keyword-only `work_capture=None` on the two existing runner methods. Default
calls keep their existing execution/result path. Capture uses the existing
`run_direct` capsule and `execute_request_observed`, with the immutable request
fingerprint and GenericExecution unit. Do not create a ledger, runtime, account
engine, reset policy or alternative metric service.

Use a focused Rust helper module. Failed capsule preflight restores the runner
without execution or boundary-count increment. Native execution errors and
post-commit adaptation errors preserve their original classes and prefixes;
closed/unavailable runner rejection remains before execution. Retained output
and frozen work must outlive reset/close. No implied cancellation API.

Advertise `EXECUTION_RUNNER_ACTUAL_WORK_SCHEMA_VERSION=1`. The Python bridge
recognizes the exact runner class only with that marker plus the existing
GenericExecution route/unit handshake. Old wheels return explicit unavailable
for this new opt-in when permitted; malformed advertised capability rejects
before account mutation. Existing owner branches and default calls stay intact.

## Verification And Scope

Author source tests for old/new/malformed markers, exact owner identity,
fingerprints, route units and untouched existing branches. Author native tests
for default/capture parity, repeated reset, original retained outputs, stale
capsule/closed rejection and post-commit adapter failure. Pure/architecture and
format gates run first. Rust compilation, build and actual native/lifetime
controls require a later explicit capacity admission under the same full goal;
they are NOT_RUN in this source lane. A green source suite cannot certify them.

No financial accounting, clock, request identity, fee, margin, RNG, retention,
methodology or default change. No optimizer, completed scientific replay,
network, CI or release. The old exact wheel remains valid historical evidence
for its qualified routes, but cannot advertise the new runner capability.

## Budget And Custody

Fresh source lane `.maturin/q121-16-7/attempt-001/execution-runner-work-source-01`;
hard stop 06:45 UTC, 18 November 2026. One source worker/thread, RSS <=512 MiB,
commands <=600 seconds cumulative, <=120 seconds each; scratch <=32 MiB and
retained <=32 MiB, disk reserve >=5 GiB plus the whole remaining 64 MiB peak,
available RAM >=512 MiB, free inodes >=10,000. Keep failures and every debit.

Archive exact preimages before edits. Independent writers have disjoint files;
seal only after both finish. Cleanup removes only this lane's inactive scratch
after host owner checks and complete protected-hash readback. Preserve source,
old/new evidence, artifacts, private alphas, data, active environments and
offline caches. Other RC05/09/10/11 lifetimes, full-WFO joins, matched performance
and final 16.8 acceptance remain mandatory; this is not a scope reduction.
