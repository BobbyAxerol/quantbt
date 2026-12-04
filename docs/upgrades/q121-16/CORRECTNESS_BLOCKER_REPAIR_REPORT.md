# Publication Repair And Union Budget Diagnosis

24 November 2026 UTC. Continuing Q121-16.7/16.8, not a new research phase.
[Admission](CORRECTNESS_BLOCKER_REPAIR_ADMISSION.md),
[unit roster](RUST_UNION_DIAGNOSIS_ROSTER.md),
[storage roster](PUBLICATION_REPAIR_TEST_ROSTER.md),
[two-account successor](UNION_CAPACITY_SUCCESSOR_ADMISSION.md).
The preceding runtime-invariants report and every original FAIL remain unchanged.

## Union: Request Capacity, Not A Demonstrated Scheduler Defect

The original request declared carry.maximum_events=16 and order.maximum_events=128.
Native lowering explicitly takes their minimum. The previous diagnostic description
incorrectly treated128 as the effective cap. The exact Rust reproduction now
exposes `ClockErrorV1::CapacityExceeded` while scheduling the callback following
fill-feedback at35. Decisions22/22/25/28, failed event144115188075855878,
one committed fill and the retained partial match the original native witness.
No causal-clock, financial-accounting or margin predicate repair was justified.

An initial direct fixture omitted native-expanded valuation defaults and failed
before advance. Its successor used128 and did not reproduce the original failure;
that failed diagnostic is retained, not counted as a certified successful account.
One compile hit scratch guard; incremental/debug-symbol output was disabled for
later test builds without changing release settings. All work remains in the ledger.

Two prospectively sealed Python controls changed only carry event capacity16 to128.
Density1024, microstep64, economics, clocks, zero latency and policy were unchanged.
Exact coreee115/native d8f8 wheels were reused after RECORD/origin/handshake and
test-only Rust-source applicability checks. No core/native wheel was rebuilt.

| Control | NAV | Actual fills | Interest liability at25 |
| --- | ---: | ---: | ---: |
| Budget128 baseline | 1085 | 1 | 5 |
| Budget128 future-only prices | 1175 | 0 | 5 |

Independent arithmetic: baseline1000-5-12+3x12+3x22=1085;
mutation1000-5+2x24+3x44=1175. All four FX source events survive in order.
Seventeen complete native-history snapshots and four received decisions through
cutoff28 are identical. Later prices actually change fills/economics. These are
synthetic heterogeneous-calendar/off-bar-obligation controls, not observed market
calibration, a strategy study or a universal proof across all endpoints.
Old incomplete accounts remain incomplete; they were not repaired into PASS.

## Diagnostic Publication: Source Defect Repaired

The original late-directory-fsync failure could leave a visible completion file
which recovery incorrectly certified. New DiagnosticAudit writes a durable pending
sentinel before chunks, publishes versioned V2 completion with the existing
checkpoint primitive, and releases pending only after that completion is durable.
Recovery refuses to certify while pending remains. No historical file is rewritten.

Post-commit pending-cleanup errors are distinct: `PublicationCleanupError` exposes
`data_committed=True`, retains its cause and seals the owner. V1 keeps its logical
status but reports `LEGACY_UNCERTIFIED`; it does not inherit V2 durability.

Fifty actual storage tests PASS, one optimizer test explicitly deselected. They
include success/cancel, late file/directory/chunk/parent failures, missing/malformed
or symlinked records, versions, backpressure/budgets and three actual child deaths:
completion renamed, completion durable, pending unlinked. The original red receipt
is preserved. SIGKILL tests do not emulate power loss. The guarantee assumes trusted
POSIX local storage and its fsync/rename semantics, not NFS or arbitrary hardware.

The source change is confined to the research tool producer/recovery protocol,
not QuantBT core accounting or generic checkpoint CAS. These tools are not members
of the selected public wheels; exact installed financial controls remain separate.

## Counts And Remaining Scope

Six additional pure successor nodes and one exact Rust diagnosis PASS. Rust unit
attempts: three, including two failed diagnostic attempts; four compile attempts,
including one resource-stop. New Python financial accounts: two, not a rerun of the
old accounts. No optimizer, ML fit, JIT, native wheel producer or download.
Runtime/custody bytes, receipts and final source hashes are indexed by the
[machine result](correctness_blocker_repair_result.json).

The new register adopts37 selected literal profiles;273 records still need their
main disposition or a precise witness. These are not273 bugs or mandatory new runs.
R121-16 is qualified only for this synchronous bounded diagnostic-publication
profile, not a universal memory/output theorem or every producer/worker family.
All310 IDs/734 original fields and five manifest identities remain preserved.
16.6 stays scoped complete;16.7/16.8, full manifest reconciliation and handoff stay
OPEN. R05 remains INCONCLUSIVE under its accepted local exception. No CI, push,
release, default promotion or whole-guide PASS. Terminal host custody/cleanup is
an independent required gate, not inferred from the accounting results.
