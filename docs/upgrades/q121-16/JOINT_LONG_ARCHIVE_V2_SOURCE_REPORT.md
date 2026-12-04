# Joint Long Output - Archive V2 Source Qualification

## Disposition

**PASS_CODEC_SOURCE_NOT_LONG_FINANCE.** Current evidence covers 128 distinct
nodes: 114 source-verified reused tests from source-05 and 14 fresh integrity
tests from source-06. Architecture and all six host cleanup receipts PASS.
All earlier FAILs, superseded passing cohorts and costs remain unchanged.

Zero native imports, new accounts, optimizer proposals and native builds occurred
in this package. The [eleven controls and four actual pilots](JOINT_FOUR_PILOT_REPORT.md)
were not rerun. Five full 730-day joint accounts remain NOT_RUN. This report
closes the demonstrated storage/header source defect, not accounting, economics,
whole-result RSS, long replay or whole Q121-16.6 acceptance.

## Storage Contract

The explicit `joint166_archive_v2` entry reuses the original getter traversal,
audit columns, numeric codec, segment chain and custody checks. The complete
captured tree is represented as declared `utf8-json-v1` uint8 chunks. No issue
rows, reasons, null masks, exceptions, future metadata or history view is dropped.
Both histories and all audit data still count toward logical storage.

| Boundary | Current contract |
| --- | --- |
| V1 format/defaults | Preserved; V1 and V2 readers reject one another's schemas. |
| V2 default decoded aggregate | 128 MiB, unchanged from V1 default. |
| V2 explicit decoded aggregate ceiling | 512 MiB; storage ceiling only, not a five-account sufficiency certificate. |
| Encoded aggregate/store | At most 128 MiB. Original shared blob limits are unchanged. |
| Metadata | At most 64 MiB decoded, explicitly segmented, not claimed to be a 256 KiB header. |
| Packet | At most 256 arrays, 256 KiB combined header/record and 4 MiB payload. |
| Global small envelope | Intent, manifest, root descriptor and COMMIT together remain under 256 KiB. |
| Segments/chunks | At most 1,024 segments and 1 MiB primitive chunks. |

The reader preserves dtype/endian/shape/order/float bits and readonly ownership.
It rejects duplicate JSON keys, noncanonical metadata, unknown encodings,
bad hashes, lost/reordered/reused chunks, aliases, orphan data and unsafe paths.
Exceptions/getter failures remain explicitly uncertified. A post-publication
failure may leave COMMIT present; a dominating failure marker still prevents
successful readback. Original-owner retention remains required on partial capture.

## Executed Evidence

The 114-node cohort includes every existing V1 test, V1/V2 decoded parity, i128,
negative zero/NaN payloads in numeric arrays, empty/Fortran/strided/big-endian
arrays, growing issue/reason metadata and complete aggregate readback above the
old 192 MiB shared-store ceiling. Four already captured native pilot outputs
were cold-read and losslessly repacked as explicitly authored storage fixtures;
their reconstructed namespaces were not mislabeled as new native owners.

The 14 fresh nodes cover multi-chunk metadata, later chunk removal/reordering/
reuse/corruption, metadata-ID/root aliasing, unreferenced original array data,
missing COMMIT, failure dominance, interrupted metadata publication, wrong or
absent actual owner and nested getter-error arrays. They import no native wheel
and invoke no account or optimizer. Source-06 authenticates source-05's receipt,
log and unchanged codec/test dependencies before reusing its 114 nodes.

## Retained Stops And Review Corrections

Source-01 stopped in collection: the new test imported a packaged sibling as a
top-level module. Its narrow package-relative repair did not change the codec.
Source-02 had 52 PASS / 1 FAIL: the refactor incorrectly required a schema in
the private V1 partial-custody reader. Its original default was restored while
both complete public readers continue to validate their explicit dialect.

Independent review found that empty arrays and V2 metadata could exhaust the
reader's logical-array budget without exhausting segments. The writer now
checks `256 * declared max_segments` BEFORE allocating another logical ID.
The parent's source-04 initially added a stricter final guard based on emitted
segments; 112 green tests did not justify that compatibility change. It was
removed, and source-05 recertified the correct boundaries: V1 256/257 with
max_segments=1, V2 511/512 with max_segments=2, plus positive default-budget
257/512-array archives. No reader cap was loosened and no array was dropped.
Historical 107/112 passing cohorts are superseded, not extra current evidence.

See the [independent review](JOINT_LONG_ARCHIVE_V2_REVIEW.md),
[corrected compatibility contract](JOINT_ARCHIVE_COUNT_COMPATIBILITY_SUCCESSOR.md)
and [integrity continuation](JOINT_ARCHIVE_METADATA_INTEGRITY_CONTINUATION.md).

## Native Observation Admission

The separate [tightened emitter review](JOINT_LONG_EMITTER_TIGHTENING_REVIEW.md)
proves the following conditional uppers for the exact five frozen requests:

| Arms | Snapshots upper | Charged cells upper |
| --- | ---: | ---: |
| P0 | 72,273 | 650,457 |
| Pcash5 / Pcash10 | 72,282 | 722,820 |
| Pnew5 / Pnew10 | 122,568 | 1,348,248 |

They fit existing observation V2's 200,000 / 2,000,000 limits; do not introduce
a larger native budget or rebuild Rust merely because a short-week extrapolation
was larger. The bound uses the unchanged shared 4,096-order guard. It does not
prove every necessary policy action finishes within that order budget. Full
completion, total output bytes, failure reserve, RSS and runtime remain separate
launch-admission obligations; no compression ratio is a worst-case proof.

## Resource And Custody Ledger

Authoritative summary:
`.maturin/q121-16-6/attempt-001/joint-archive-v2-source-06/qualification.json`.
All six source lanes and source preimages remain. Ten guarded commands including
both FAILs cost **100.641609844 seconds**; four lossless fixture archives cost
18.500015399 seconds; six host cleanups cost 8.279895574 seconds. These are
qualification/housekeeping costs, not uninstrumented engine benchmarks.
Peak guarded RSS was 350,773,248 bytes, below the source 512 MiB cap; this
authored workload does not certify peak RSS of the five long accounts.

Complete source-03/04/05/06 authored fixture trees were archived with per-member
hash verification before cleanup. Earlier source-02 cleanup removed reproducible
synthetic fixture files; its FAIL/log/JUnit/source preimages remain, but those
removed fixture bytes are not falsely claimed retained. No financial packet
was removed. Retained allowance was prospectively amended 16 to 24 MiB, without
changing packet caps or the original 22:21 UTC deadline.

Final host cleanup checked 150 PIDs and 3,394 protected files, removed only
registered inactive synthetic scratch and observed +5,992,448 free bytes.
After the generated qualification summary: combined retained 23,592,960 bytes /
24 MiB, empty scratch parents 24,576 bytes and free disk 9,835,065,344 bytes.
Exact native wheel, original financial outputs, all FAILs, sources, datasets,
environments and offline dependencies remain. No CI or release occurred.

## Next Required Work

Admit the unchanged five long accounts with exact request identity, current
native origin/handshake, whole-output/failure storage and measured resource
guards. Native observation V2 stays unchanged. Persist complete finance output
before cold assertions and plots; never rerun a completed account because a
renderer or oracle needs recovery. Then finish registered shared-capital
economics, uncertainty and visuals before Q121-16.7/16.8 closure.
