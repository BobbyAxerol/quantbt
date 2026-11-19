# Native Scoring Calendar Source Admission

Continuing R04/Q121-16.7 under the owner's
[full-completion contract](COMPLETION_EXECUTION_CONTRACT.md), baseline `012038d`,
19November2026UTC. Follow
[guide15.I](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[execution ownership](../../architecture/execution-plan.md),
[strategy boundary](../../adr/ADR-RP-002-strategy-engine-boundary.md) and
[WFO chronology](../../adr/ADR-RP-005-wfo-optimizer-schedules.md).

## Scope

Add a default-off scoring-calendar probe beside existing reactive physical and
reducer receipts. V1 payloads keep `scored_bars=None`/six-counter false and their
exact schema. Do not relabel mark/sample counts or infer work from requested
window length, array length, daily population or account steps. No new scorer,
account engine, sampler, Ridge, objective, RNG, order, fee or funding behavior.

The domain probe stores O(1) counters/range watermarks. Native binds the actual
validated `start_bar,end_bar` in `new_run_output`, observes each absolute `bar`
at the existing scalar reducer entry, and completes it only after the original
reducer succeeds. First visited bar counts once even if its return is zero;
there is no extra fabricated opening event. Early liquidation/failure keeps
the actually visited prefix, not the unvisited requested tail. Daily-return
selection/finalization remains in the old reducer receipt and may have a
different sample count. Calendar telemetry must never change numeric or error
behavior. Invalid sequencing/overflow invalidates telemetry, not finance.

Explicit `calendar=True` requires `scoring=True` in the existing once-only
ReactiveWorkCaptureV1. Preflight exact schema/class/getter/enable capabilities
before an account crosses the bridge. Old wheels reject this opt-in rather
than silently dropping it; calendar=False adds no getter/counter calls. New
native getters retain detached prefixes after output consumption and reset.
No new account or speculative metric-finalization during capture/error harvest.

## Versioned Payload

Native marker `REACTIVE_SCORING_CALENDAR_SCHEMA_V1` equals
`quantbt.reactive.scoring_calendar.v1`. Unit for applicable scalar owners is
`reactive_scalar_reducer_calendar_bar_visits_v1`. It is a new qualified unit,
not an alias of daily samples or the V1 observation counter.

Every row has exactly: `schema,request_fingerprint,role,status,candidate_index,
shared_callback_owner,calendar_status,owner_invalid_reason,unit,receipt,
six_counter_complete`. Roles/status/identities match existing ReactiveWorkBindingV1:
SINGLE_RUN, SHARED_BATCH_CALLBACK_OWNER, BATCH_PARTICIPANT; ACTIVE/COMPLETE/FAILED.
Shared root alone adds ordered `candidate_work`, bounded by64participants.
Every `six_counter_complete` remains false; caller/whole-study lineage is not
certified merely by a native snapshot.

Receipt, when bound, has exactly: `window_start_bar,window_end_bar,
entered_scoring_bars,scored_bars,last_entered_bar,last_completed_bar,pending_bar,
invalid_reason,finalized,coverage_complete`. Coordinates/counts are nullable
exact uint64 (never bool/float); bounds are non-null, start<end. Normal counts
describe a contiguous prefix from start; last-entered/completed coordinates
agree with counts, pending is only the unmatched last entered coordinate.
Known counts cannot exceed range width. Invalid/overflow prefixes preserve
known scalars; unknown counters remain null, never zero-filled.

Calendar statuses: NOT_APPLICABLE_CALLBACK_ONLY_OWNER and
NOT_APPLICABLE_SCALAR_METRICS_DISABLED have null unit/receipt; NOT_BOUND has
unit but no receipt and cannot certify a successful scalar run; PREFIX has a
valid bound receipt without full successful coverage; COMPLETE requires owner
COMPLETE, finalized, no pending/invalid reason and both counts equal width.
INVALID requires an owner/receipt invalid reason and never complete coverage.
Applicable bound owners use the declared unit. Active receipts are unfinalized;
terminal bound owners are finalized without calling the metric reducer again.
Disabled/shared owners do not acquire fake zero counts. An invalid shared root
may expose its explicit owner reason, but no receipt or unit.

## Work And Tests

Main owns domain/native producer, FFI plumbing and the existing capture bridge.
One delegated worker owns only the new strict Python snapshot module and its
pure tests. Freeze writers before qualification. Snapshot validation is exact,
canonical, immutable/detached and pickle-safe; overflow/bad IDs/roles/branch
mixes/foreign units/counters/defaults must fail explicitly. Consumer does not
derive the count or claim whole-WFO completeness.

Execute pure snapshot/capture/affected V1 regressions and architecture. Compile
the actual standalone domain probe with `rustc --test` and run its full unit
roster after source gates PASS; this is primitive-source proof, not FFI/native
account qualification. Author integration tests for window/batch/error/reset/
output custody and parity; native linkage/wheel/public controls remain a
separate admission after source gates. Current c65aeaec wheel and prior Rust
unit receipts are historical for changed build inputs, not the new capability.
Do not rerun old optimizer studies to backfill lost counters.

## Budget And Custody

Lane `.maturin/q121-16-7/attempt-001/scoring-calendar-source-01`; parent the final
protected delta of carry-applicability-01. Opening22:18:15UTC, hard stop
00:00UTC20November;900total command seconds including180publication; source
commands<=120s, source tests<=300s combined, standalone compiler/test<=300s
combined. One worker/thread; source RSS512MiB, compiler RSS2GiB. Scratch<=256MiB,
retained<=96MiB (including8MiBpublication), disk>=5GiB+whole remaining352MiB
forecast, RAMavailable>=512MiB, freeinodes>=10,000. Analysis/source read budget
24MiB including the delegated worker; protected custody/preimages/hash passes
separately<=32GiB each. No wheel/install/account/optimizer/fit/network/timing
benchmark/private alpha/CI/release. Keep exact source preimages, compiler binary,
all FAILs/costs and original evidence. Two host protected hash checks precede
deletion only of this lane's reviewed inactive ignored scratch and local commit.
Full R04/16.7/P0--P3/16.8 remain open until their actual wider evidence exists.
