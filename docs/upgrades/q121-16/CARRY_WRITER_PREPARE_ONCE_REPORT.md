# Carry Writer Prepare-Once Source Qualification

15 November2026UTC. **PASS_LOSSLESS_WRITER_SOURCE_NOT_FULL_STUDY**.
[Admission](CARRY_WRITER_PREPARE_ONCE_ADMISSION.md),
[result/evidence](carry_writer_prepare_once_result.json),
[existing eight controls](CARRY_CURRENT_PILOT_REPORT.md).

## Change And Limits

The archive segment writer previously compressed each payload once to admit
its encoded bytes, then `BlobStore.put_many` compressed the same bytes again
for publication. The store now owns a prepare-once path with optional admission
of detached references. Writer packet/header/record/aggregate checks run before
publication using those exact references. Callback mutation cannot alter the
store's references; rejection preserves the original error and publishes no
new blob. Exclusive locking, collision/corruption checks, store caps, create-only
writes and fsync stay in the same publication path.

The existing V1/V2 format and every cap remain unchanged. Existing callers do
not need the new optional keyword. No core/native/account/model/sampler/clock
code changed; old packets/receipts and all eight controls remain untouched.
The change removes one redundant compression per writer payload; it does not
halve total execution, prove a public speedup, remove the compatibility copy,
or implement the complete lossless full-study writer.

## Current Verification

All **200distinct cold nodes actually ran**, with no reused test count.

| Group | PASS |
|---|---:|
|Existing content-addressed store / campaign packet |26 /32 |
|Existing archive V1 /V2 /V2integrity |72 /42 /14 |
|New prepare-once/admission/format tests |14 |

The new controls prove one preparation per payload with/without admission,
detached-reference mutation isolation, exact exception identity, rejection
before directory/publication, unchanged packet/store budgets, invalid callback
preflight, and byte-identical prior segment format for both header-only and
array segments. Existing suites retain dtype/shape/order/NaN/signed-zero,
large aggregate/metadata, exact inventory, corruption, overflow, symlink and
interruption/failure-custody coverage. Architecture PASS and all native/import/
account/optimizer/IO boundary lists are empty.

No native, account, optimizer, market decode/download, build, timing benchmark,
CI or release occurred. Source tests are not financial-study qualification.

## Resource And Cleanup

Commands40.997165238seconds; cleanup1.796768422seconds. Peak observed tree
RSS359,575,552B and scratch37,851,136B stayed within512MiB/64MiB. Host checks
covered163PIDs/2565protected files and removed8431synthetic pytest files/seven
internal links without following them. Observed free-space increase37,834,752B,
final free9,365,618,688B. Retained3,346,432B/16MiB and one empty4096Bscratch parent
at receipt. All source/data/artifacts/FAILs/logs/JUnit/env/offline dependencies
were preserved and source/evidence hashes rechecked after cleanup.

## Remaining Full-Study Work

The pilot's execution-plus-capture timer is not native latency. Compatibility
retention and repeated immutable request packing still duplicate bytes. Next
qualify one authoritative capture plus supplemental score/wrapper/undefined
records, an immutable request registry, and complete attempts/fold/label/lineage
ledgers. A new packed study schema needs its own reader and negative tests;
do not silently reinterpret V2 or drop native fields.

Cold phase-cost/allocated-disk readback can reuse retained packets without
rerunning the controls. Actual execution/short-forward and one-hour selection
feasibility still need prospective measurement/admission. Preserve the full
28x128/730D/RidgeV1/mature-meta/continuous-public-return requirements; do not
backdate decisions, shrink support or revive an unqualified old forecast.
Legacy owner counters, Mode1matched measurements, soak/resources and final
16.8artifacts/installed/coverage/docs remain separate open requirements.
