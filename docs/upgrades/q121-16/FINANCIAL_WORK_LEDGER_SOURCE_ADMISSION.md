# Financial Work Ledger - Shared Counters And Disjoint Source Units

15 November2026UTC, first-read08:23:41/hardstop09:23:41. Source/cold-only under
the owner completion contract. No account/native execution, optimizer, build,
dependency install, network, benchmark, CI/release or16.8activation.

## Contract And Necessary Representation

Keep existing `WorkLedger`/`InvocationIdentity`/`InvocationWork` schemas, request
SHA requirements, definitions/authorities/defaults and output unchanged. Extract
their pure counter reduction into one shared helper, preserving legacy output.
Do not fabricate a financial-request hash for work that happened before a
financial request existed or assign shared strategy dispatches to every account.

Add versioned `FinancialWorkLedgerV1` over explicit disjoint work units:

* `strategy_dispatch`: exactly one captured source delegation, including raises;
  request identity is explicitly absent, source span/run/revision is its actual
  observation identity. One unit regardless of how many task/account consumers.
* `financial_account`: one actual bridge invocation with its original prepared
  request identity, native owner/generation, Python/native provenance and six
  counters from qualified producers. Never a sampler trial, alias or history row.
* Pre-account preparation/factory failures: separate source attempts with nullable
  prepared request identity and original outcome/exception. No fake account,
  request hash or zero-fill assertion. Missing/unbound/incomplete cases retain
  their known prefixes and prevent complete totals.

Task dispositions, alias/cache references, unstarted tasks and orphan/unknown-role
generations remain explicit alongside units. Logical expectations come from the
planner/source allocator before success, not successful metric rows. Each observed
generation appears once; each native invocation appears once. Detect duplicate
IDs, request/span/task conflicts and repeated native owners. A different commit
generation is not a fresh account or an admitted same-session delta contract.
Preserve metric failure after completed account separately from account failure.

Same six `CounterEvidence` definitions/authorities: generation from actual source
dispatch, callbacks/crossings from the Python bridge, fills/commands from detached
native schema1. Event-only scored bars are NOT_APPLICABLE only under the native
declared applicability contract; unsupported/missing native producers UNAVAILABLE,
never NAV observations/requested bars/advance calls. Non-owning unit counters use
explicit NOT_APPLICABLE, not copied parent values. Reuse the shared reduction
for status/sums; unresolved lineage/capture makes whole totals unavailable while
retaining individual measured prefixes. No claim of producer/causal attestation
or complete-study success merely from a reconciled immutable ledger.

## Integration And Tests

Focused production module and additive lazy
`capture.financial_work_ledger_snapshot()` on the existing opt-in capture only;
no endpoint, account engine, new financial bridge/cache or default activation.
Building/exporting never invokes strategy/native/RNG, reads getters or reruns work.
Inputs/results/counters are immutable and JSON exports detached. Bound complexity
by source/task/bridge records and links, not quadratic per-generation scans.

Tests: exact old reducer behavior; measured0/unavailable/N/A; shared generation /
IS shards/alias/cache; all roles; preparation and generation failures; failed /
cancelled/partial account; completed-account metric failure; missing/orphan/unstarted
prefixes; binding/identity/duplicates/ownership conflicts; mutation and disabled
capture; no native/getter/RNG calls. Pure/negative/architecture gates first.
Then cold-reduce already retained current snapshots and verify numerical census;
do not rerun the completed nine accounts. Bad old clock remains an independent
unqualified source fact; counter reconciliation does not repair or certify it.

Pre-seal review correction: independently require generation links except the
existing exact selected-replay prebuilt contract, and reject partial/mismatched
source-window joins even when supplied reason tuples are empty. The lineage
collector recognizes terminal prepare-phase factory failure after request binding
as pre-account work; it does not invent a bridge/account or suppress any native
dispatch. Historical supplied failure reasons remain preserved, not rewritten.

Second pre-seal review correction: ledger units/reasons are derived init-false
fields, so direct construction or dataclass replacement cannot drop a work unit
and still claim a complete total. Cache hits must reconcile the original attempt
identity as well as the execution key; unknown references block totals. Native
route/dispatch and account error provenance are checked against the saved joins.

## Resource And Cleanup

New `.maturin/q121-16-7/attempt-001/financial-ledger-source-01` lane. One cold
worker/thread,RSS<=512MiB,source commands<=600s,individual<=180s,retained<=16MiB,
scratch<=64MiB,RAMavailable>=512MiB,disk>=5GiBplus remaining80MiBforecast.
Existing evidence/costs stay additional protected custody, not recharged away.
Seal all writers before tests. Preserve all FAILs/receipts/source/artifacts/data.
Cleanup only registered ignored inactive pytest scratch after host PID/FD/maps
and protected hashes. No environment or dependency-cache removal.

Exit: source/cold contract and retained-evidence mapping qualified, no invented
hashes or duplicate generation/account work. Actual full current Carry, legacy
owners, Mode1matched performance, soak and16.8remain mandatory; this source
admission does not certify those scopes or change any historical verdict.
