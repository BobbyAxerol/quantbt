# Canonical Chronological Export Lineage

21 November 2026. Baseline `19d5109`. **SOURCE_AND_SAVED_RESULT_RENDER_QUALIFIED**;
final custody and affected16.8core/installed acceptance remain required.
[Admission](EVENT_EXPORT_LINEAGE_ADMISSION.md),
[machine evidence](event_export_lineage_result.json),
[public contract](../../execution_contracts.md#chronological-audit-exports).

## Confirmed Defect And Narrow Repair

The actual pre-fix `project_result` writer failed a detached-result fixture:
exported metadata retained `campaign_id="stale-metadata"` instead of the
canonical `"campaign-7"`, and omitted tag/cycle/level/parent/OCO attributes.
The full original assertion, baseline source and red export remain. This was
not a financial account run or merely an import/fixture error.

The V4writer now consumes existing canonical public fills rather than the
earlier NativeFillEvent metadata mapping. A small internal rendering helper
also permits checking already saved results. It creates no fills, account,
ledger or metric service. The pre-export result projection and export condition
are AST-identical; all other frozen Python/native financial-source dependencies
remain byte-identical. Rust/ABI/request capabilities/defaults did not change.
The core wheel/sdist/installed consumer must be requalified in16.8because its
Python report producer changed; no new native build or optimizer is justified.

## Verified Results

| Evidence | Result | Scope |
|---|---|---|
| Source/negative tests |27distinct current PASS |21export cases plus6source/cold guards; earlier15/17runs are not added |
| Non-null lineage |PASS |Canonical tag/campaign/cycle/level/parent/OCO override stale raw metadata |
| Multiple fills, nulls, empty ledger |PASS |No collapse by order ID or missing/null substitution |
| Immutable data |PASS |Native/public fills and nonempty canonical lifecycle tables unchanged |
| Collision and partial failure |PASS |Every table in both format branches, original exception and prior artifact metadata retained |
| Parquet routing |PASS with explicit synthetic writer |Not a real Parquet file/dependency certificate |
| Actual saved public results |8re-rendered,24new JSONL tables |Original accounts/exports unchanged; zero account calls |
| Financial/passive-state checks |PASS |All non-metadata fields and non-export metadata unchanged by hash |

The new24tables contain16command rows,16fill rows and36event rows. Complete
canonical metadata is compared without the previous null-lineage stripping.
Largest table3,963bytes; existing public/native caps are unchanged. Float
comparison retains the existing1e-8tolerance; whole-hour fixture timestamps are
exact under the existing millisecond ISO convention. No universal bit-lossless
JSONL or arbitrary timestamp-resolution claim is made.

The saved results are eight original successful public returns from the prior
joint-risk lane, not fabricated account curves or reconstructed public success.
Cold rendering is not a new endpoint run. Non-null lineage is exercised by the
actual production projection in detached synthetic fixtures; a current installed
public endpoint with non-null lineage remains part of16.8qualification.

## Recovery And Resources

The first green attempt had1PASS/1FAIL because a direct-helper fixture omitted
the required canonical lifecycle table. The producer was not weakened; the
fixture was completed, its dependent nodes requalified and its old bytes/FAIL
kept. Independent read-only review found no production regression and prompted
the later-table/two-format failure matrix and nonempty table checks now included.
No account or completed research study was rerun.

Initial custody stopped at a documentation file not previously protected. Keep
the partial ten-file archive; the successor authenticates ten inherited paths
and explicitly adds that existing document, for11genuine pre-edit images.
A multi-file patch validation also rejected an empty documentation hunk before
mutation; source state was verified before applying the intended patch. These
metadata costs are included, not disguised as financial failures or PASSes.
[Publication recovery](EVENT_EXPORT_LINEAGE_PUBLICATION_RECOVERY.md) preserves
the additional pin-check failure and exact admission restoration; the budget
amendment is separate from the sealed admission, not a bypassed source check.

The first host publisher also stopped before deletion on an inherited missing
wheel-label attribute. Source-only bookkeeping now explicitly records no new
wheel. Keep that first synthetic snapshot and exception; use a separate complete
successor snapshot after publication requalification. Charge its full360second
allowance conservatively and admit the further360second tail within the same
1,800second total, without repeating source/account renders or changing caps.

Guarded work through current source/cold qualification53.074521seconds, plus
publication, metadata and two host custody passes; not a speedup measurement.
Source-only512MiBRSS/64MiBscratch/48MiBretained+8publication budget and
5GiBdisk reserve remain. Four publication checks and exact inactive scratch
archive/readback/cleanup are required; see [cleanup](../../maintenance/Q121_16_7_EVENT_EXPORT_LINEAGE_CLEANUP.md).
Original FAILs, all account/native outputs, source images, data/private alphas,
artifacts/environments/offline dependencies remain intact.

No offline Parquet engine was found by the read-only inventory. Actual Parquet
roundtrip therefore remains open; no install/download occurred in this lane.
P2venue/recorded lifecycle, async-action authority, matched performance and
remaining16.7/16.8work stay required. No CI, push, release or default promotion.
