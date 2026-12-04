# Financial Controller Work Producer Admission

20 November 2026 UTC, baseline `54e4299`, under the
[completion authority](COMPLETION_EXECUTION_CONTRACT.md),
[Q121-16.7](../../../upgrade/implement.md#q121-16-7), the linked detailed guide
15.I/37-43 and [actual-work definitions](ACTUAL_WORK_TELEMETRY_CONTRACT.md).
This addresses the real remaining native-controller producer gap, not another
optimizer study or a scope waiver. Previous goal turn: PROGRESS, six actual
RC01 lifetimes qualified; all other requirements remain intact.

## Locked Units And Observation Sites

Keep `FinancialWorkSnapshotV1`, `FinancialActualWorkCore` legacy getters,
`NativeWorkSnapshotV1` layout, default coverage and native scoring definitions
unchanged. Controller work is a separate additive, explicitly versioned frozen
snapshot. It is not a daily-NAV sample, requested calendar, audit-row count,
funding-event count, callback count or universal cross-route bar.

Raw population: `native_bar_controller_completed_ohlc_range_phases_v1`.
Record open/range dispatch attempts before controller validation; unique open
and range installations at their actual state transitions; identical open/range
retries separately; completed unique ranges only at `range_finished` false-to-
true transitions. Direct no-exit/flat/zero-capacity and deferred terminal IOC
paths both count, including rejected/zero-fill IOC completion. Staging an IOC
does not complete a range. Same-source-event dedup before dispatch is not another
attempt. Failed pre-install dispatches have attempts but no invented installation.

Counters live outside `with_bar_state`'s taken controller state so panic/ordinary
errors cannot erase observed work. Ordinary errors do not imply controller
rollback. Preserve completed prefixes even if a later report hook fails;
uncertain-event/panic custody makes capture incomplete, never measured zero.
Checked overflow is sticky null and cannot reject finance. Reading never
advances, values, flushes, fills or reconstructs an account.

Bind account owner/generation and actual configured policy/account/symbol/
instrument identities; retain last installed/completed bar IDs and failure/
uncertainty fields. Before configuration, zero is allowed only from the actual
empty producer state; missing producer/getters/capability never becomes zero.
Checkpoint copies observations with a distinct account identity; inherited
prefix is not newly executed work. Future delta joins must require identity and
an explicit same-branch opening baseline.

## Additive Surface And Qualification Order

Expose the sidecar from frozen financial actual-work output and completed/failed
feedback-session snapshots, with a version/capability marker and exact Python
scalar parser. Event-only owners return no controller sidecar. Preserve original
fills/commands/V1 getters and all financial/order/scheduler behavior. Do not
activate a `scored_bars` mapping in this source lane: a later explicit view must
join request/window/owner/capture identities and advertise this unit, not alter
legacy coverage or pretend equivalence with Python metric observations.

Source/pure tests cover exact types/units/identities, attempted versus installed
and complete phases, duplicate/conflicting input, flat/no-capacity, deferred IOC,
failure/panic prefix, checkpoint isolation, overflow and retention independence.
Reuse unchanged financial equations and fixtures. Rust tests are authored here;
compilation/execution and exact-wheel/public qualification require a follow-up
admission before use. A source suite is not native-account or installed proof.

## Budget And Cleanup

Fresh source/cold stop 20 November 2026 12:00 UTC; <=600 command seconds including
180-second final custody reserve, <=120 seconds/command, one worker/thread,
RSS <=512 MiB, scratch <=64 MiB, retained <=48 MiB plus 16 MiB publication/Git;
disk >=5 GiB plus remaining 128 MiB forecast, RAM available >=512 MiB and
>=10,000 inodes. No compile/build/JIT/native/account/optimizer/network/CI/release
in this source grant. Rust source changes invalidate current-artifact claims
for the affected producer; do not use the old wheel as current by version alone.

Archive every touched source/document preimage before mutation. After all
writers close, seal and run source/adversarial/architecture gates. Host PID/FD/
maps checks and two protected hash passes precede deletion of only
`.maturin/q121-16-7/attempt-001/financial-controller-work-source-01/scratch`.
Parent custody: `direct-target-lifetime-01/publication/final-protected-delta.json`.
Preserve old source/artifacts/FAILs/economics/data/alphas and environments.
