# Financial Controller Work Source Qualification

20 November 2026 UTC. **Source/cold qualified; native runtime and phase open.**
[Admission](FINANCIAL_CONTROLLER_WORK_SOURCE_ADMISSION.md),
[machine index](financial_controller_work_source_result.json),
[actual-work definitions](ACTUAL_WORK_TELEMETRY_CONTRACT.md).
The index requires its final host custody/cleanup receipt before lane closure.

## Gap Addressed

Financial accounts already expose actual commands/fills, but a controller's
OHLC phases were not independently observable. Python daily NAV input samples
cannot supply that native population. Add a separate frozen sidecar, not a
replacement scoring definition:

`native_bar_controller_completed_ohlc_range_phases_v1`.

| Observation | Actual source boundary |
|---|---|
| Open/range dispatch attempts | Entry to the corresponding dispatcher, including failed validation |
| Installed open/range phases | Successful unique installation in controller state |
| Identical retries | Separate duplicate counters; no additional installation/completion |
| Completed range phases | Actual transition to `range_finished`, direct or deferred terminal IOC |
| Last bar IDs | Identity of observed phases, never used to infer a count |

Staging a stop/TP IOC is not completion. Its terminal processing can complete
the range even with a rejected/zero-fill IOC. Flat and zero-capacity ranges
still perform real controller work. Conflicting retries retain attempts but
do not invent installations. Dedup before dispatch is not another attempt.

## Ownership And Failure

Counters are outside the temporarily taken controller state. Ordinary errors
retain observed mutated prefixes; they do not imply rollback. Panic/uncertain
events or lost configured state make capture incomplete. Overflow is sticky
null and does not reject finance. The frozen snapshot carries account owner,
commit-generation cursor, four configured identities, counters, last bar IDs
and failure/uncertainty. Event ID zero is legal.

Checkpoint copies the observed prefix into a new owner; inherited history is
not newly executed work. Reading does not advance, value, fill or reconstruct
an account. Python validates exact scalar types/units/invariants, reads each
getter once and retains no producer reference. It does not authenticate native
provenance merely because the values fit a typed class.

## Compatibility

The new explicit capability is `financial_bar_controller_actual_work_v1`.
An old wheel must reject a request requiring it. The additive sidecar is
available from frozen financial work and feedback snapshots in source; the
old 22 getters and Python `NativeWorkSnapshotV1` layout/defaults are unchanged.
The legacy controller `scored_bars` remains unavailable and event-only bars
remain not applicable. No collector/scored-bar mapping is activated here.

The previous `c02dc97b...` wheel remains retained historical evidence. These
Rust edits invalidate a claim that it implements the current controller-work
producer. Compilation, new exact-wheel qualification, static/feedback public
accounts, failure prefixes and explicit request/window/source/unit joins must
precede any current-runtime or whole-WFO claim.

## Verification

There are **1,441 distinct current source/cold nodes**: 718 focused/source,
716 affected regressions and seven new guard controls. Exact dependency/body
checks reuse 717 focused nodes and 522 regression nodes; one changed roster
node and 201 remaining/new regression/guard nodes execute under successors.
These are distinct IDs, not a sum of every historical successful attempt.

Cold proof compares seven affected files to their archived preimages after
removing only whitelisted telemetry statements, all 22 original native getter
bodies exactly, and five unchanged V1/measurement sources. Negative controls
ensure financial price/debit changes cannot disappear through that projection.
Architecture and final host custody are separate required exit gates.

Fifteen Rust witnesses are **authored, NOT compiled or executed**: 13 controller
cases, one overflow/frozen counter control and one FFI snapshot control. They
cover direct/deferred/rejected/zero-capacity completion, retries, pre/post-install
failure, panic uncertainty, checkpoint isolation, retention and frozen getters.
This source result is not substituted for their native execution.

Three regression FAIL receipts stay: two outdated getter-roster assertions and
one overly broad source guard rejecting an exact mock wrapper. Fixes preserve
V1 fields and financial guards. Only the exact compiled wrapper with the pinned
Python-double namespace/loader is exempt; real/changed/foreign code remains
blocked. The reuse-manifest basename lookup failure and its source preimage
also remain. Native imports, JIT, account execution, optimizer, process/network
work and builds are zero in this lane.

## Resources And Next Gate

Keep the admitted 600 command-second cap including custody, one worker/thread,
512 MiB RSS, 64 MiB scratch, 48 MiB retained plus 16 MiB publication/Git,
5 GiB disk reserve and original deadline. The index records actual costs,
all failed receipts, two full protected hash passes, host-owner inventory and
exact scratch deletion. No blanket cache cleanup or repeated evidence dedup.

Next is a prospective Rust-test/build/exact-wheel admission, then bounded
native/public controller proof. No completed optimizer/account is rerun to
manufacture missing old telemetry. R04/R05/R07, remaining Q121-16.7 and final
Q121-16.8 stay open. No speedup, new economic edge, default promotion or
CI/release claim.
