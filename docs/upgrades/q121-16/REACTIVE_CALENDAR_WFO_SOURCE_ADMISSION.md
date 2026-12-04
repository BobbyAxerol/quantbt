# Reactive Calendar: Process And WFO Source Admission

Baseline `28359c5`, within [Q121-16.7](../../../upgrade/implement.md#q121-16-7)
and the [completion authority](COMPLETION_EXECUTION_CONTRACT.md). Follow the
[detailed guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
execution ownership, causal WFO and cleanup rules. Previous goal turn was
PROGRESS: eight actual terminal controls, not whole-WFO qualification.

## Identified Missing Link
The current WFO scalar, original-metric, process, batch and cold-OOS owners
harvest physical/reducer work but never request or transport the new calendar
receipt. Direct native proof does not fill that gap. No optimizer replay is
needed to implement the missing producer/transport/source connection.

## Additive Contract
Add `reactive_calendar=False` to existing `capture_actual_work`, requiring exact
bool and explicit reactive+lineage+reactive_scoring opt-ins. Add a separate
`reactive_calendar_snapshot()` with versioned source records. All old defaults,
V1 payloads/snapshots and V1 `scored_bars=None` stay unchanged. Use the existing
`ReactiveWorkCaptureV1(..., scoring=True, calendar=True)` owner, not another
account/scorer/cache. Old wheels lacking the requested capability fail before
execution mutation; missing work remains unavailable, never guessed zero.

Carry `calendar_work=True` only when opted in through scalar sessions, original
witness executor, worker requests/responses, batch and selected cold replay.
Use a separate versioned process calendar envelope. Bind exact request/session/
generation/PID/fingerprint and validate physical, reducer and calendar triplets;
reject stale/foreign/coerced/missing/corrupted data. Retain detached raw response
and original error before worker discard, even when another sidecar is invalid.
Never use a getter/copy protocol on arbitrary objects or expose a live owner.

Source records reserve with the original physical invocation/task/generation,
harvest exactly once before reset, freeze raw captures/transport/errors and
preserve callback/cancellation/finalization prefixes. All requested getters
must run even if another harvest fails; original financial error has priority.
New request identity V3 includes calendar-capture contract only for this opt-in;
existing V1/V2 request identities and capture-local reuse behavior stay intact.

Calendar visits are actual reducer calls, **not** daily-return samples or account
steps. A scalar-disabled cold audit keeps NOT_APPLICABLE native scope; it does
not certify later external Python metrics. No new scorer, objective, selector,
Ridge, RNG, worker scheduling, account lifecycle or default promotion. New
source custody still does not by itself certify every expected WFO leaf or a
complete six-counter/whole-study ledger; those reconciliation gates remain.

## Work, Tests And Boundaries
Main owns existing API/collector/dispatch/executor wiring. Independent workers
have disjoint writes: (A) strict process calendar codec + shared validation +
tests; (B) new immutable source-record module + tests. Each reads <=2 MiB from
named source files, runs no tests/native/account/build, and freezes before seal.
Main source analysis<=16 MiB; <=20 MiB combined, hash streaming separate.

Test exact types/units/identities, all route options and request identity,
default-off compatibility, scalar-disabled cases, stale epochs, schema/field
and counter mutations, failed prefixes, hostile objects, copy/pickle/reset,
capacity/liveness, error priority and no duplicate delegation. Reuse existing
fixtures only within their real scopes. Run affected source/cold regressions,
architecture and source syntax with native/finance imports guarded.

This lane authorizes zero native accounts/forks, optimizer proposals, ML fits,
wheels or installed consumers. Existing c02dc97b native artifact stays unchanged;
actual process/public WFO controls require the next prospective runtime admission.
No claim of actual IPC/fork/public behavior from injected source tests.

## Resources And Exit
Lane `.maturin/q121-16-7/attempt-001/reactive-calendar-wfo-source-01`.
Opened 20 November UTC; hard stop 03:00 UTC. <=600 command seconds including
180 publication reserve, <=120 seconds per command; one test/numeric worker,
source RSS<=512 MiB, scratch<=64 MiB/retained<=48 MiB, disk>=5 GiB+remaining
peak, RAM available>=512 MiB. Preserve exact production/test/doc preimages,
all prior errors/accounts/artifacts and the owner's unrelated plan hunk.
Parent is terminal-score-calendar-actual-01's final protected delta. Two
host-visible protected hash passes and exact inactive scratch cleanup before
local commit. No broad cache deletion, private alpha, network, CI or release.

## Fixture Successor
The first pure command retained 41 PASS/one FAIL: the newly added invalid-owner
fixture incorrectly claimed complete calendar coverage, so parsing correctly
rejected it before the intended join assertion. Correct only that fixture's
coverage flag. Preserve the original source/JUnit/log/receipt and all costs;
AST-verify unchanged tests, reuse those 41 nodes, then execute remaining nodes
under a successor seal. No runtime/account/build, cap or deadline change.

The successor then retained 157 additional PASS/one FAIL: a rebinding fixture
violated the physical record's own typed binding invariant before testing the
calendar source join. Rebind its typed native snapshot consistently, preserving
all counters, then test the intended cross-record mismatch with the same strict
assertion. All parameters of this revised function are invalidated; reuse 194
other distinct nodes after AST verification. Preserve both FAILs and all costs;
no production, account, resource or deadline change.

The next command retained four PASS/one FAIL in the same fixture: the physical
snapshot also binds its nested `physical.request_fingerprint`; correct both
identity fields together, without relaxing parsing or assertions. All prior
FAILs/costs remain. Independent read-only review then found a genuine missing
calendar-custody path on outer worker epoch rejection. Add bounded raw rejection
custody before discard, never accepting that snapshot; require exact outer
integer clocks only when calendar capture is opted in. Add stale/coerced/hostile
response tests. Preserve default-off execution and original stale error. Reuse
194 unaffected nodes after source verification; revalidate revised fixture
parameters and new tests. Still zero IPC/account/build and unchanged caps.

The new parent test fixture initially lacked the transitive `native_cold`
fixture import; collection/setup stopped before any newly selected test. Add
that explicit import, keep the setup ERROR/log and all costs, reuse the same
194 unaffected nodes and execute the outstanding roster under seal s04.

Seal s04 passed 92 remaining process/source nodes then found the same missing
transitive fixture import in the new wiring module. Add its explicit `cold`
import, keep the setup ERROR/costs; reuse all 286 current process/source nodes
and run only the 17 wiring nodes. Production remains unchanged.

The original regression command retained 875 PASS/one guard FAIL: an existing
compatibility test reads `git show 3e65ebc:src/quantbt/optimization/work_capture.py`.
Retain that exact Git output/hash as a reference and supply bytes only for that
exact command/cwd, avoiding a child process. Keep the original financial/fork
guard and test body/assertions unchanged. Reuse 875 exact nodes, execute the
remaining regression nodes under a successor seal; preserve FAIL and costs.
