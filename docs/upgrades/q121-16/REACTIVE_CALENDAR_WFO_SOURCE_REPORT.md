# Reactive Calendar Process And WFO Source Qualification

20 November 2026 UTC. Baseline `28359c5`. **SOURCE PASS; ACTUAL PROCESS/PUBLIC
WFO CALENDAR QUALIFICATION PENDING.** This is a bounded increment of
[Q121-16.7](../../../upgrade/implement.md#q121-16-7), not a new financial study,
whole-phase acceptance, or release grant. Follow the [admission](REACTIVE_CALENDAR_WFO_SOURCE_ADMISSION.md),
[detailed guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [current status](CURRENT_ACCEPTANCE_STATUS.md). The machine-readable
[result](reactive_calendar_wfo_source_result.json) requires a final host custody
receipt before exit; intermediate test PASS alone does not complete this lane.

## Implemented

- Add default-off `capture_actual_work(..., reactive_calendar=True)`, requiring
  explicit lineage/reactive/reducer capture, and a separate immutable
  `reactive_calendar_snapshot()` view. Physical V1 and reducer V1 remain intact.
- Carry the option through scalar, original-metric, process, batch and cold-OOS
  source routes, reusing the existing native work owner; no new financial engine,
  scorer, prepared cache or mutable account state.
- Bind process receipts to exact request/session/generation/worker PID and
  source records to the original physical invocation/task/route/host PID. Join
  physical, reducer and calendar evidence; reject stale, foreign, coerced,
  missing or corrupt captures instead of estimating work.
- Retain detached raw transport and error identity before discard. Harvest every
  requested sidecar even when an earlier one fails. Preserve the original
  financial/cancellation exception, with no duplicate financial delegation.
  Independent review found and closed missing calendar rejection custody on
  an outer worker epoch mismatch; that response remains rejected.
- Keep request identity V1/V2 unchanged. Only calendar opt-in uses
  `quantbt.reactive.wfo_request_identity.v3`; process/source schemas are
  `quantbt.reactive.process_scoring_calendar.v1` and
  `quantbt.actual_work.reactive_calendar.v1`.

## Measurement Meaning

Calendar `scored_bars` counts actual completed native scalar-reducer visits.
It is not account steps, submitted calendar length, accepted bar-return samples
or daily-return samples. Owner termination is distinct from reducer population
finalization. Missing/invalid/cancelled prefixes remain explicit. A completed
invocation cannot use an INVALID triplet to qualify its capture.

Scalar-disabled cold audit is NOT_APPLICABLE at this native boundary, not
measured zero and not a certificate for later Python metric work. Legacy V1
`scored_bars=None`, `six_counter_complete=False` and `whole_study_qualified=False`
stay unchanged. No objective, selector, Ridge, RNG, account economics or default
has been changed by this source increment.

## Tests And Evidence

| Roster | Current Distinct PASS | Final Command Executed | Verified Reuse |
| --- | ---: | ---: | ---: |
| New process/source/wiring | 303 | 17 | 286 |
| Affected existing regressions | 938 | 63 | 875 |
| Publication positive/negative controls | 10 | 10 | 0 |

The first two rows total **1,241 distinct current source tests**, not the sum of
every attempted test execution. Architecture PASS without a threshold/exception
change. Tests use isolated namespaces and injected owners/IPC: no native import,
native account, native worker fork, optimizer proposal, model fit, build, network,
installed consumer or performance claim in this lane. Existing library/native
qualification is not counted as newly executed tests.

Coverage includes strict types/units/fields, request identity and default-off
compatibility; all six source routes; triplet/count/owner joins; original-error
priority and every-getter custody; detached copy/pickle and invalid prefixes;
capacity/liveness; stale/foreign/coerced process epochs and hostile objects.
Source doubles do **not** certify actual IPC, child lifetime or public WFO output.

Six failed commands remain retained: five fixture/setup failures and one
harness guard failure on an existing historical `git show` source read. Fixes
kept production guards/assertions, reused unaffected nodes and invalidated all
parameters of changed fixtures. That exact historical read is now supplied
from hash-pinned bytes without spawning a child. All old errors, JUnit, logs,
preimages and costs remain. Earlier append-only admission versions were
reconstructed as exact prefixes matching every used registration SHA-256;
this does not recover or assert their original filesystem metadata.

## Resources And Next Gate

One test/numeric worker; RSS cap 512 MiB, scratch 64 MiB, retained 48 MiB,
600 command seconds including publication, disk reserve 5 GiB plus remaining
peak; hard stop 03:00 UTC. The result records actual peaks, all command costs,
host PID checks, two complete protected hash passes, exact inactive scratch
inventory and observed free-space delta. No broad cache deletion or service stop.

Rust inputs remain unchanged at digest `c808d3f5...`; the exact `c02dc97b...`
native wheel remains retained, not rebuilt/imported here. Native direct terminal
controls retain their earlier [qualified scope](TERMINAL_SCORE_CALENDAR_ACTUAL_REPORT.md).
Next is prospective actual process/public-WFO calendar qualification on that
wheel with original outputs/errors, finite admission and no old optimizer replay.
Expected-leaf/error/unreturned/external-metric reconciliation, whole six-counter
authority, remaining R04/16.7, 16.8, P0--P3 and final installed pair remain open.
No CI, push, release or default promotion.
