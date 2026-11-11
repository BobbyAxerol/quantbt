# FX Invalidation And Output Bounds: Cold Design Admission

## Scope And Budget

Owner approves **contract/design only** in Q121-16.5, on baseline `edf612a`.
No implementation of the proposed transport, Rust change, native import/staging,
account, optimizer, tests of the financial runtime, download or later phase.
No decode of raw, normalized, checkpoint, request or output payloads. Read text
source and existing plain JSON only; source metadata is not another pilot.

Deliver a versioned FX-invalidity contract, complete-output proof obligations,
independent expected-value examples, source/evidence reconciliation, and an
ordered implementation/test handoff. Existing guards/HELD statuses stay active.
No cap increase, request rewrite, economic retune or automatic retry.

One metadata verifier, <=30s / RSS<=512MiB, one worker/thread; new design
evidence<=256KiB and phase nonraw<=96MiB. The earlier limited execution lanes
keep their16MiB cap. This separate small design inventory does not move old
evidence outside that cap or reset the old command/decompression budget.
Require disk free>=5GiB+512MiB, RAM available>=512MiB, inodes>=10,000.
Pre-design inventory: disk12,489,699,328B, RAM6,973,726,720B, inodes6,204,227.

New metadata lane:
`.maturin/q121-16-5/attempt-001/fx-output-design-01`.
Disposable scratch inventory: **empty**. No environment/cache/data deletion;
exit records no owned worker remains and no resource-reclamation claim.
Preserve all source, failed/successful receipts, stage chain, encoded payloads,
artifacts and original registration/activation. Reuse prior payload hashes;
do not claim fresh payload integrity certification without reading those bytes.

Old financial-free read ledger remains556.990146440/600s and decompression
upper debit1,806,944,841B. Current design does not consume a new read intent;
remaining43.009854s is not execution authority.

## Evidence And Exit

[Normalized read report](NORMALIZED_READ_EXECUTION_REPORT.md) and
[machine result](normalized_read_execution_result.json) are historical inputs.
20stages SEALED, two reads/22,016rows, six source descriptorsHELD; not six native
requests. Check numbers/identities directly from those plain JSON records.

Exit requires source-grounded design, explicit UNKNOWN bounds, independently
checked arithmetic, current document links/anchors, exact unchanged runtime/
receipt pins, reviewer closure and a metadata-only cleanup receipt. These checks
do not become Rust/native/financial acceptance. New future-runtime test cases
remain PLANNED_NOT_RUN. Implementation/build/pilot admissions are separate.

Read [phase](../../../upgrade/implement.md#q121-16-5), guide
[08](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-08)/
[09](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-09)/
[10](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-10)/
[11](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-11),
[data6/12](../../../upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md),
[execution ownership](../../architecture/execution-plan.md) and
[strategy boundary](../../adr/ADR-RP-002-strategy-engine-boundary.md).
