# RI follow-on phase 8 — Recoverable dossier publication and failure review

Quick and Research publish through their existing export writer. The
optional generation directory binds a reviewed stream, source watermark,
diagnostic role and exact dossier identity. Its atomic `CURRENT` pointer
references one durable export. Readers verify its intent, manifest, report
bytes and dossier identity. The viewer grant and minimum watermark are
checked before opening report members.
[Approved phase](../../../upgrade/implement.md#ri-follow-on-p08-dossier-publication) ·
[Public Python, CLI and recovery workflow](../../diagnostics/RI_DOSSIER_PUBLICATION.md) ·
[Guide](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#s09) ·
[Machine receipt](ri-follow-on-p08-dossier-publication.json)

## Source-linked reviews

- The original Quick `CHOP_LIKE` episode loses 22 USD from the 110 and 88
  account marks. Both original mark times, sequences, original bundle ID
  and source witnesses are retained. Its event ledger has disposition
  `EVENT_REFS_NOT_RETAINED`.
- The Research `failed` origin binds its original decision, QMS revision
  and failed `forward-6-1` operand. The QMS readers reopen the sealed
  decision and revision at their recorded cutoff. The failed operand's
  original observation digest matches its dossier reference.
- The `missing_observer` origin keeps the registered roster row and
  `RETAINED_OBSERVER_NOT_AVAILABLE_AT_CUTOFF` reason. The review keeps the
  absent ledger as null.

## Recovery and ownership

Tested interruptions include an exception after writing the first chunk,
a short member write, and failure to replace the pointer after the new
dossier had sealed. The prior committed generation stays readable during
and after the interrupted successor. A fresh reviewed attempt with the
same source watermark commits after verifying its predecessor. Stale
watermarks, wrong predecessors, denied audiences and a tampered generation
marker fail closed.

Entry RI `4dcc926` was composed with terminal Q121 /57 `2a4ddcc` in
candidate `3d77acc`. The plan is the only shared tracked path and its
hunks are distinct. RI/APF owns the report writer, reader, and evidence
linking. QMS owns the original decision and revision. Q121 owns the
financial ledger, including gross margin changes in /57.

The three exact environments reproduce seven cold readback files and all
eight original export members byte for byte. Source passes 57 cases.
The direct wheel and sdist-rebuilt wheel each pass 56 applicable cases.
The first installed run retained a failure from one source-only
absolute-path assertion. Both installations use the exact installed
module origin and source-byte check for that reader. Cleanup verifies
124 protected paths, increases observed free space by 127,762,432 bytes
and leaves zero scratch.

- RI-11 owns retry orchestration for external stores and longer event
  windows. This exit covers a local filesystem and two named dossier
  schemas.
- Original market event and campaign links for the Quick loss require the
  upstream account producer and its exact scope. Those fields stay open.
  Original observer evidence belongs to the QMS and study owners.
- Q121 and original custodians own the inherited missing and changed
  paths. The verified local scope needs no additional approval. Phase 9
  has advance local approval. Holdout, new replay, CI, merge and release
  have separate gates.
