# Q121-16.2 Local Registration

Entry commit: `751e3c2`, branch `feat/v1.2.1-economics-apf`.
Status: **LOCAL_SCOPE_COMPLETE / HOST_CLEANUP_PASS / OWNER_REVIEW_READY**.
Only Q121-16.2 is authorized;16.3..16.8 remain unstarted and separately gated.
The unrelated historical owner edit in `upgrade/implement.md` is preserved.

## Authority And Scope

Follow [the approved plan](../../../upgrade/implement.md#q121-16-2) and guide
02/03/04/08/13.A-I plus40. Reuse the existing FinancialAccountV1, CarrySessionV1,
order lifecycle/report normalization, causal clock and typed result adaptation.
No second ledger/matcher, per-prefix execution replay, implicit future valuation,
WFO scorer, optimizer run or new durable recovery contract.

The owner approved opt-in NAV history on explicit opening/event/grid boundaries,
actual committed native snapshots, separate pre/post external-flow snapshots,
existing clocks and explicit missing/stale validity. Legacy remains unchanged.
Transport/report/retention semantics were submitted separately and must be
recorded before expected traces or related financial implementation.

## Approved Continuation (2026-11-08, Asia/Saigon)

Entry `16b14f1`; the owner explicitly approved the remaining four contracts:
versioned envelope with strict unknown field/schema/capability rejection before
mutation; recorded reports through existing dedup/cumulative/correction authority;
requested score observations retained independently of optional audit; and
checkpoint/reset/immutable/source-invalidation isolation without account/order/RNG
sharing. See [transport/report contract](transport_contract.md). This supersedes
the pending semantic-freeze label above, not the immutable NAV receipts.
No16.3, financial WFO, durable recovery, remote or publication is authorized.
Admission for this continuation:14,866,464,768available bytes/6,217,506free inodes.
The existing budget is unchanged; build/test commands remain serial and offline.

Current [phase report](phase_report.md) and [local receipt](local_phase_receipt.json)
close the approved A-Escope:3531final Python cases PASS, exact777-member source
and native candidate, immutable historical receipts, measured cold-path overhead
and host cleanup.133native witnesses are reused against236unchanged engine/
dependency source members, not reexecuted or added to the3531count.

## Resource Admission

Measured available bytes14,448,627,712; free inodes6,217,758.
Budget: one build/test owner and numeric thread; RSS<=2GiB, scratch<=4GiB,
retained<=64MiB, forecast incremental peak<=4GiB, disk reserve>=5GiB,
free inodes>=10,000 and per-command timeout<=900s. Admission is rechecked before
build and consumer work. No new dependency, network/data acquisition or global
environment modification. Exact candidate pair remains1.2.1/0.4.4, unpublished.

## Execution And Output Inventory

Lane: `.maturin/q121-16-2/attempt-001`.
Retain immutable failed/passing logs, receipts, source pins, exact native wheel,
contract/oracle outputs and compact timing/work counters. Freeze source before
each command. Never modify an old receipt or source while a qualifier runs.

Only these ignored inactive scratch children are eligible for cleanup:
`cargo`, `native-import`, `native-import-v2`, `native-import-v3`, `native-import-v4`,
`pytest`, `numba`, `hypothesis`, `matplotlib`.
No external scratch or new full dependency environment is planned. Native wheel
staging must verify exact artifact/import identities without site-packages edits.
Cleanup requires host PID/cwd/fd/maps checks, the common runtime-owner lock and
protected source/evidence/artifact hash readback. Keep all historical evidence,
private inputs, current environment and offline dependencies. No service stop.

## Acceptance Ladder

1. Register contract decisions and component/envelope compatibility before goldens.
2. Structural/fail-closed Python tests, then independent tiny native amount/clock
   oracles and report normalization/retention/prefix/ownership tests.
3. Source-frozen offline native build if required, exact wheel staging and tests
   against that artifact; reuse unaffected historical proofs by exact identity.
4. Current-source/API/architecture/docs gates, bounded packing/FFI/output counters
   and local public controls. No performance claim from changed economics.
5. Preserve receipts, host cleanup, phase report, scope journal and local commits.

CI/push/merge/tags/publication, remote matrices, new strategy studies and future
subphases remain NOT_AUTHORIZED. This registration grants no venue-exact,
observed/calibrated or financial-WFO capability by itself.
