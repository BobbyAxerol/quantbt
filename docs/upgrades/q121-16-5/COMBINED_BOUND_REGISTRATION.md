# Q121-16.5 - Source Bound Breakdown Registration

## Owner-Approved Scope

The owner approves [source-bound breakdown and proven refinement](COMBINED_BOUND_DIAGNOSIS_PROPOSAL.md)
after `b726fec`. Preserve output limits, every audit/getter/history/alias/mask,
all old evidence and costs. No native/account, source-payload read/decode, build,
network, optimizer, CI/release or phase 16.6. Detailed guide remains the
[Q121 execution contracts](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-09)
and [package contracts](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-11).

## Sequence And Claims

1. Authenticate the complete prior manifest plus reviewed source hash delta;
   compact references reconstruct both full pin and historical-stat tables.
   No old table/receipt is deleted or rewritten. Synthetic codec tests are
   required before final source qualification.
2. A guarded, sealed diagnostic exports all seven preflight results and
   per-field/constraint contributions before capture. HOLD/REJECT is a valid
   diagnostic outcome, **not** source/output qualification PASS. Numeric facts
   are stored losslessly as compressed JSON, not truncated reports.
3. Only tighten failing domains with reviewed source/math proof. Any source
   amendment after a completed diagnostic needs a distinct seal/delta, retaining
   the old diagnostic. No retry after a failed sealed command.
4. Only when source bounds fit: affected/new and unrun packet tests, seven
   certificates, architecture, docs, custody and exact scratch cleanup.
   Reuse unaffected source-matched tests; do not rerun optimizer/native.

## Resource And Cleanup Admission

Carry 708.7619268579059 / 900 source seconds. At most 57 seconds remain in the
original 180-second allocation, including 30 seconds final diagnostic/metadata/
cleanup reserve; do not reset old costs. One worker/thread, RSS <=512 MiB,
scratch <=32 MiB; all combined lanes <=2 MiB, phase nonraw <=96 MiB. Existing
retained 1,970,176 bytes leaves 126,976 bytes. Use complete authenticated
manifest references and lossless compressed tables, not duplicated full tables
or evidence deletion. Disk reserve >=5 GiB+512 MiB; RAM available >=512 MiB.

Create-only diagnostic lane `g-bounds-diagnostic-01`; optional source successor
`g-bounds-source-01` only after reviewed refinement. Only their exact ignored
synthetic scratch under `.maturin/q121-16-5/attempt-001/scratch/` is disposable,
after host PID/cwd/FD/maps and hash/stat review. Keep source/data/wheels/envs,
all PASS/FAIL and original manifests. Stop before any inadmissible command;
cleanup success does not certify output/accounting/native/observed capability.
