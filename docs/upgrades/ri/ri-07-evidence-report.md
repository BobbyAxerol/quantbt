# RI-07 — Retained Forward Origin And Label Evidence

**Status** `EVIDENCE_SCOPE_REVIEW_READY / FULL_TRACK_OPEN`. The approved
read-only slice is complete and awaits owner acceptance. The owner accepted
RI-06 evidence and authorized RI-07 on 27 November 2026 UTC.
[Unified plan](../../../upgrade/implement.md#ri-07) ·
[Public preflight](../../diagnostics/FOLD_DECISION_REPORTS.md#forward-origin-evidence-preflight) ·
[Machine report](ri-07-evidence-report.json)

## Verified contract

`ResearchDecisionReport.qualify_forward_origin` reads one original Mode 4
fold through its `FoldDecisionEvidence`, QMS task, decision and sealed revision.
It joins a separate pre-cutoff registration for the exact origin, family,
half-open forward mark window, native anchor and proposed or applied comparison
role. The report carries the original information cutoff, decision seal and
readiness, and recorded first forward action. The latter is QMS clock
metadata. Actual orders or activation effects require their own evidence.

Both catalog grants bind exact source bytes, role and clocks. The reader
rechecks current grants and verifies the original revision ID and decision ID.
It applies the QMS publication predicate to the revision and all its labels.
At cutoff equality, the declared read order must follow both publication
orders. Nominal maturity, actual label availability and sealed revision
publication remain distinct.

The reader keeps failed, missing, unapplied and same-evaluation comparison
dispositions. Both arms share their original family, metric, economics and
forward mark window. Matched labels are evidence for the recorded pair.
The report carries separate blockers for forward response and whole-policy
outcomes. RI-07 qualifies the development diagnostic archive route.

## Verification

| Gate | Result | Evidence |
| --- | --- | --- |
| RI-07 evidence | **26 passed** | Original clocks, held grants, equality microsteps, arm identity, failed and missing outcomes, original vintage and source tamper. |
| Owner regressions | **386 passed** | Shared completed-report readers, RI-06 catalog, QMS history and Q121 information vintages. One known purge `xfail` and one historical source-pin deselection remain recorded. |
| Public synthetic readback | **PASS** | Reloads one original decision and revision with QMS readers and resolves the anchor and proposed labels on the same window. |
| Source layout and documentation | **PASS** | Current source inventory and scoped links. |

The first owner run retained one failure in Q121's historical source-pin
assertion for `src/quantbt/endpoint.py`. The exact files tested there match
both the RI admission and Q121 base commits. An independent AST readback
confirmed 1, 1 and 4 existing `research_report` accessors in `endpoint.py`,
`types.py` and `results.py`. The old manifest mismatch remains open under
Q121. A successor checked the remaining source controls and preserved the
strict expected failure for target-interval grouping and purge.

The public fixture keeps native anchor `evaluation-0-0` and proposed
`evaluation-0-1` on the original forward window beginning 1 January 2021
UTC. Independent literal tests distinguish the nominal, actual label and
revision clocks, and cover later publication and unavailable peers. The
attempt used synthetic retained metadata with zero new execution, fitting,
optimization or builds. [Runnable readback](../../../examples/ri_forward_origin.py)

## Parallel checkpoint and custody

RI started at `88db498` on Q121 `353fa51`. At review, parallel Q121
`ed410fe` owned the pending live-risk and bracket-protection work, and
detached `f2636b3` owned WFO capture. The RI-07 reader uses the archived fold contracts and shares
the content-bound catalog helper with RI-06. The unified plan hunks are
independent. Apply the accepted Q121 base first and rerun the affected
archive, decision and RI gates at integration. [Q121 handoff](../q121-16/SESSION_HANDOFF_2026_11_24.md)

The attempt admitted 128 MiB peak with 5 GiB headroom and one worker.
Peak command RSS was 208,936 KiB. Cleanup inspected 170 host process entries
and reverified 82 protected paths twice. Observed available space increased
by 3,383,296 bytes and 282 inodes. Scratch is zero. Retained evidence includes
the synthetic inputs, original reports, prior artifacts and command logs.
[Resource and custody receipt](ri-07-evidence-report.json)

## Debt, gaps and owner decision

| Owner | Debt or gap | Disposition |
| --- | --- | --- |
| RI-07 with QMS | Independent confirmation, origin-group purge/embargo and whole-procedure cutoff | Qualify the complete origin population and matched masks before statistical use. |
| RI-07/08 and evaluators | Matched actual-policy arms and activation, migration and costs, response baselines and inference | Register complete comparable paths, rights and separate evaluation before computing effects. |
| Q121 | Historical endpoint source-pin drift | Retain exact-byte discrepancy and requalify current source on the accepted integration base. |
| RI-12 | Installed and integrated-base proof | Qualify the exact later artifact and preserve this source evidence. |

**Owner review requested.** Accept the RI-07 evidence slice and separately
approve the proposed initial read-only RI-08 integration inventory.
[Next owner approval](../../../upgrade/implement.md#ri-next-approval)
