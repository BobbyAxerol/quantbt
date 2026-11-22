# Financial Request And Committed-Owner Binding

22 November 2026 UTC; baseline `01e491f`, Q121-16.7 EXM-04/05 source increment.
[Admission](FINANCIAL_EXECUTION_BINDING_SOURCE_ADMISSION.md),
[result index](financial_execution_binding_source_result.json),
[page/count foundation](FINANCIAL_OUTCOME_SOURCE_REPORT.md).

## Change And Meaning

The existing static financial replay and static/feedback orders adapters now
prepare an immutable request-content witness **before their original execution
call**. After that call they recheck the request before/after reading one native
audit header and bind the actual owner, generation, scope and header contents.
Transport capability identity remains separate from request-content identity.

The new typed witnesses have exact versioned identities and validated
copy/deepcopy/pickle. They do not retain mutable request/account references.
Direct adaptation of a free audited request/result pair without the before
witness is explicitly unavailable for this provenance claim. Extra metadata
cannot inject reserved binding fields. A failed post-execution check retains the
same native output on the original exception, without retrying an account.

This is trusted-Python boundary provenance, not authentication of supplied
market/fill data or arbitrary Python callback behavior. The initial callback
request does not pretend to contain commands generated later. Those commands'
actual committed facts must still be qualified by the outcome producer.
Capture/financial status is retained, not converted into action completion.

## Current Tests

| Source Root | PASS Cases | Scope |
|---|---:|---|
| Execution binding | 320 | Literal identities, clocks/types/version, request/units/future-fact mutation, owner/header/status, error custody, immutable transport and mocked adapter propagation |
| Existing audit feature roots | 507 | Current compatibility, strict ingress and explicit getter behavior |
| Audit pages | 168 | Current raw section/schema/cursor/budget/ownership regression |
| Native-count episodes | 198 | Current literal/property/fee/reversal/open-state regression |
| **Total** | **1,193** | Source namespace and mocked delegates; not financial accounts |

All1193current cases and architecture PASS. Old test receipts are not added to
these counts or called independent experiments. Static/order/feedback wiring
tests use mocked delegates; they do not certify an actual native execution.
Default V1/score tests verify no request hashing or audit getter. Legacy result
fields and official report keys remain unchanged in this source increment.

## Saved Headers

Cold validation reuses the 12 original public-control filemaps and genuine
request/header bytes. Nine complete headers pass structural scope validation;
two legacy results have no witness, and A11 partial capture remains unavailable.
A06 remains UNPRICEABLE and A10 remains INCOMPLETE, despite complete raw capture.
None becomes a successful financial request or a closed outcome population.

These are explicitly **retrospective structural checks**, not proof that the old
accounts had this new before-execution witness. No witness is attached to an old
result. Zero new native imports/accounts/sessions/JIT/builds/optimizer proposals
or network calls. No prior study, optimizer or account is rerun.

## Custody And Resources

Genuine pre-edit bytes of the two adapters and plan are retained. The plan's
unrelated owner hunk is inherited as-is, not replaced by committed Git bytes.
Source gate1193PASS/architecture/cold have no failed command in this increment.
All original prior-lane FAILs and costs remain protected. New publisher tests,
two inherited full-hash passes, host PID/FD/maps checks and exact ignored scratch
cleanup are required by `required_exit_custody` in the index, with final numeric
counts and resource/work observations in that immutable receipt.

Source600seconds, RSS512MiB, scratch64MiB, retained96+16MiB,5GiB reserve plus
remaining forecast and12:00UTC stop are unchanged. No broad cache, environment,
historical-evidence, private-source or data deletion. Commit is local only.

## Remaining Work

Actual current public/native and installed-consumer qualification is **OPEN**;
the native binary itself is unchanged, but these adapter paths have changed and
are not relabeled runtime-qualified by unit tests. Combine the necessary short
actual controls with the remaining outcome/report integration where practical,
instead of executing another complete optimizer or replay for a receipt.

This witness is not a ledger. The executed-outcome producer must still reconcile
raw operation/fee/position/cash populations, units, cost/vintage and scope, then
use the shared reporting reducers. Funding, correction, carry-in and asynchronous
action authority remain mandatory where applicable. No official closed-trade/
action metrics, methodology, Ridge, sampler or default promotion is claimed here.
Remaining16.7/16.8and release handoff stay OPEN; no CI/push/release/publication.
