# Carry Original-Native References - Qualified Source And Retained Roundtrip

15 November2026UTC. **PASS_OPT_IN_SOURCE_AND_ONE_RETAINED_ARCHIVE**.
[Admission](CARRY_NATIVE_REFERENCE_ADMISSION.md),
[index](carry_native_reference_result.json),
[cleanup](../../maintenance/Q121_16_7_CARRY_NATIVE_REFERENCE_CLEANUP.md).
No new native/account/optimizer/model-fit/build/network execution.

## What Changed And What Stayed

Research StudyArchive now accepts explicit `supplement_encoding="native_refs_v1"`.
Its distinct root/intent/journal/COMMIT schema identifies the dialect; old readers
reject it. Default `inline_v1`, old score envelope/format and native packet caps
are unchanged. The opt-in envelope binds account ordinal, original native
manifest and pre-dispatch binding. Each reference retains path, dtype, native
shape, logical wrapper shape and exact C-order bytes/hash. Same-shaped matches
are preferred; reshape-only matches are explicit. Empty/unmatched arrays and
all original score/metadata/declared fields remain, without recomputation.

Native is independently authenticated before supplement resolution. Mutability,
wrong account/manifest/path/dtype/shape/hash, unknown fields/markers and budget
overflow fail closed. Original native survives supplemental failure; writer
poisons and cannot retry. Reader retains no all-account native-array cache.
An external native dependency must remain available: the derived archive alone
is not a self-contained replacement for that dependency or a WFO checkpoint.
No strategy/account/RNG/model state, metric or execution contract is shared.

## Tests And Pre-Seal Review

**369 fresh executed nodes PASS**, not a reused suite count:
130new reference/adversarial nodes,27coordinator,37provenance,34recorder,
43archive and98old codec nodes. Architecture PASS. Coverage includes exact and
reshape-only arrays, endian/NaN/signed-zero bits, immutable byte ownership,
dataclass extras/unavailable values, cross-account substitution, missing native,
partial/failure custody, complete streamed census and default-inline identity.

Two read-only pre-seal findings were corrected before execution: reference
metadata must not consume the original logical depth, and encode/decode must
enforce the same finite wire expansion budget. New tests preserve32logical
levels including nested declared dataclasses, reject33, and exercise63array
occurrences at a32-component native path under a128logical-node test budget.
The shared private wire validator has optional metadata limits with unchanged
defaults; original logical limits are still enforced after resolution. No runtime
gate failure in this lane; all older failures remain unchanged.

## Actual Retained Archive Result

The completed actual live writer control was read, not executed again. Original
manifest/COMMIT and one-account/native binding authenticate the source. One
derived archive preserves **all11journal records**, request bytes, five source
chunks, original account binding, full wrapper/score supplement and final roster.
Every restored record's kind and declared canonical bytes match the original;
arrays retain dtype/shape/C-order bits. Decoder byte-backed ownership is covered
by the separate source/adversarial tests, not an extra real-account sample. The
supplement's original/restored canonical SHA256 is
`bace53f26829cbb5047318ac1f65f05577016ed3e17814ca0cdc02b9ccca9101`.

| Measured representation | Original | Reference dialect |
|---|---:|---:|
| Supplement raw encoded bytes |22,696,635 |1,740,614 |
| Supplement compressed byte debit |2,099,694 |197,579 |
| Complete representation allocated bytes, including native dependency |4,190,208 |2,154,496 |
| Derived archive alone allocated bytes |Not comparable without its native member |946,176 |
| Common original native dependency allocated bytes |1,208,320 |1,208,320 |

Supplement compressed debit is90.5901%lower; the complete representation is
48.5826%smaller on this one retained control. These have different denominators;
neither is the prior98.0355%logical-array overlap. Original and derived evidence
both remain, **0bytes reclaimed by conversion**. Compression debit counts
encoded parts conservatively; allocated representation includes file/directory
overhead and the complete native dependency exactly once.

Source read1.778361s, reference archive write1.891815s/read1.202984s and whole
declared comparison1.194346s are cold conversion work, not financial latency,
matched speedup or whole-study ETA. Complete command8.293484s. No outcome,
Sharpe/return/forward label, fill or economic sample was added or recalculated.

## Resources And Next Required Work

Three commands20.841398047s/cleanup1.357882883s; cold peakRSS310,947,840B and
scratch peak7,602,176B. Host164PIDs/3346protected files checked; only1260inactive
synthetic files/one internal test link removed without following. Observed
free+7,581,696B, final9,443,315,712B/6,128,113inodes; retained6,709,248B/64MiB,
empty scratch parent4096B at receipt.2163source/input pins and reported refs
verified after cleanup. Source/data/artifacts/evidence/env/offline cache retained.

This closes the registered opt-in representation proof, **not full-study fit**.
Current coordinator/default financial study has not used the new option. Next
qualify its explicit runtime binding, role-specific score/forward/late sizes and
costs, then the whole queue's storage/RSS/readback/one-hour decision margin before
the required28x128Carry study. Do not assume one-control savings or old prune
counts admit4121windows; no smaller trials/horizon or output dropping. Legacy
owners,Mode1matched measurements,reset/cancel/soak and16.8remain mandatory.
