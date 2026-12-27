# Packed Native Capture - Source Qualification

15 November2026UTC. **PASS_PACKED_NATIVE_CAPTURE_SOURCE_NOT_FULL_STUDY**.
[Admission](CARRY_PACKED_ARCHIVE_SOURCE_ADMISSION.md),
[mapping recovery](CARRY_PACKED_MAPPING_SUCCESSOR.md),
[fixture recovery](CARRY_PACKED_FIXTURE_SUCCESSOR.md),
[result/evidence](carry_packed_archive_source_result.json).

## Implemented Contract

The explicit `quantbt.q121167.packed.full_output.v1` dialect uses the existing
getter/error/audit-column capture, bounded decoder and create-only blob store.
It packs multiple independently captured array chunks into shared physical
packets. It does not reinterpret V1/V2 or change their public entry points.
Shared internal writer/reader factories retain their defaults; final physical
field consumption is checked in addition to logical array and packet totals.

Every array keeps its own ID,dtype,shape,order,raw hash and ordered packet/field/
element-offset pieces. Bytes are frozen when the getter returns, before any
later getter can mutate its owner. Reconstruction uses immutable independent
storage even when original values/content are shared. Reader registry mutation
is private: neither decoder mappings nor their arrays become writable.

Each packet remains <=256arrays,256KiBcombined header,4MiBraw/encoded;
buffered chunk data<=2MiB and each logical chunk<=1MiB. Actual encoded, expanded,
header, aggregate and inventory checks still gate publication/readback. Decoded
packet data are released once all their fields are consumed. Duplicate/aliased/
orphan pieces cannot produce a complete result. Publication failure poisons
writer reuse and records bounded pending-custody metadata, not fake completion.

The new codec captures exactly the existing native/history/metadata/exception
root contract. **Financial score supplements, request registry and complete
study ledgers are not yet implemented by this module.** They remain mandatory
for the full Carry writer; this source increment is not a substitute.

## Tests And Retained Failures

Current distinct qualification is **236nodes**:200existing store/packet/V1/V2
nodes plus36packed nodes. Final successor reused220exact-source nodes and ran
16nodes. Three older fixture PASS were invalidated and requalified, not added
again to the distinct total. Architecture PASS; all import/native/account/
optimizer/IO boundary lists are empty.

The authored packing witness retains257logical arrays in two actual array-data
packets (256+1), preserving independent ownership. This is a structural fixture,
not observed native/account output or a timing/speedup claim. Tests also cover
bit-exact endian/NaN/signed-zero/scalar/empty/F-order/strided arrays, controller
i128/nullable/text columns, metadata/history, getter timing, multi-packet element
offsets, four cross-version rejections, descriptor/header/corruption/aggregate
negatives, exact pending custody, supplied/getter errors and no overwrite/retry.

Two failures remain unchanged. First, the new reader tried to delete from the
decoder's mappingproxy: repaired by copying only its registry. Second, a new
negative fixture tried to insert into that mapping: repaired only in the test.
Original source preimages/logs/JUnit/node receipts are preserved. Registered
authored pytest output was disposable scratch; no original native packet was
executed, rewritten or claimed cold-recovered by these source tests.

## Resources And Cleanup

All commands including both failures used56.005061043s; three host cleanups
used4.640445170s. Peak observed RSS360,562,688B/scratch37,908,480B stayed within
512MiB/64MiB. Combined retained cap16MiB and12:21:39UTC deadline were unchanged.

Host checks covered164/162/162PIDs and2566/2037/2019protected files. Only
8440/322/55synthetic pytest files and seven internal test links were removed,
without following links. Observed free deltas+37,892,096B/+1,552,384B/+417,792B;
final free9,352,798,208B. Combined retained5,349,376B and three empty scratch
parents12,288B at receipt. All source/data/artifacts/FAILs/logs/env/offline
dependencies remain. Final source/evidence hashes were checked after cleanup.

## Still Required

Qualify cold transcode/full-field comparison and phase-cost/storage measurements
from retained actual packets before accepting its real-data/storage forecast.
Then complete request dedup, score/wrapper/undefined records and all attempts,
folds, labels and actual-work ledgers. No eight-control or completed optimizer
rerun is required for those cold checks. Full28x128/mature-meta/continuous-public
Carry still needs its own feasible clock/output/time admission; no backdating,
smaller horizon or invented ETA. Legacy native owners, Mode1matched/soak and
16.8final artifacts/installed/coverage/docs remain separate open requirements.

### AG91 · Packed custody of retained native financial audit

New packed writes with a retained financial audit store detached
`native.financial_audit_metadata_v1` and `native.financial_audit_page_v1`
as data. The latter maps each section to ordered pages of one row each.
An empty section retains one identity page. The reader requires no financial
runtime. It receives no executable methods or authority to submit operations.
The writer checks section, horizon, owner, generation and contiguous coverage.
The capture limit is 4,096 pages and 8 MiB of JSON page payload before the
existing archive limits. On incomplete audit, overrun or identity mismatch
retain the original owner and the failure receipt. For older archives without
these fields, `complete_output` alone cannot establish financial audit coverage.
The packed file contract remains separate from financial qualification.
