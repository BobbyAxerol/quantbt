# Carry Original-Native References - Source And Cold Admission

15 November2026UTC. Auto-authorized under the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md) and
[16.7](../../../upgrade/implement.md#q121-16-7), guide15-W02/W04/W05/W06.
The [retained overlap](CARRY_OVERLAP_COLD_REPORT.md) is evidence of duplicate
logical bytes, not compressed savings or a whole-study budget.

## Exact Contract And Implementation

Add a research-only, explicit `native_refs_v1` supplement option to StudyArchive;
default inlineV1 bytes/schema and old archives remain unchanged. The new root
archive schema identifies this opt-in dialect, so old readers fail closed.
No endpoint, account, metric, scorer, model, sampler, clock or financial source
changes. References may only target the same account's authenticated original
native packet, with account ordinal, native manifest and pre-dispatch binding
SHA256. Each array reference preserves source path, native dtype/shape, logical
wrapper shape, C-order byte count/hash; reshape is explicit. No slices, numerical
equality substitution, mutable owner, external URI, score reconstruction or
cross-account result reuse. Empty arrays remain inline. All unmatched score
arrays, scalar bits, declared types, metadata, fields and unavailable states stay.

Use existing immutable native reader and declared-value codec. The private wire
validator gains explicit metadata-budget arguments with unchanged defaults;
original logical depth/node/byte budgets still apply to the restored value.
Reference-envelope metadata must not reduce the logical value's admitted depth.
Resolve at most
one native account per supplement, not an all-study cache. Decoder validates
the complete envelope, original binding/path/dtype/shape/bytes/hash and finite
tree/decoded-byte budgets before returning a cold immutable tree. Missing or
corrupt source fails; failure retains native and writer is poisoned, no retry.
Adversarial tests include shape/dtype/bit/binding/path/schema tampering, unknown
objects/reserved-marker collision, mutable owners, budgets and partial custody.
Exercise complete new archive journal/final census and default compatibility.

## Gates And Resource Admission

Opening read15:13:39UTC; harddeadline16:13:39UTC,60minutes wall including source
work. At most600combined command seconds/180percommand, one worker/thread.
Source/pureRSS<=512MiB; one retained-packet cold roundtripRSS<=1GiB explicitly.
Scratch<=64MiB, retained new lane<=64MiB, RAMavailable>=512MiB, free inodes>=10000,
disk>=5GiB plus128MiB remaining peak forecast. Source/negative tests and
architecture must PASS before the one cold real-packet transcode/readback.
Full result JSON<=256KiB; preserve full output/overflow/failure before assertion.
0native/account/optimizer/fit/build/staging/network/CI/release. Source may be
delegated with disjoint writes; seal only after every writer finishes.

Cold input is the same completed actual live writer control's original archive,
native packet and full wrapper/score supplement. Authenticate original manifest,
COMMIT, account/native binding and all member hashes; no financial rerun. Create
one derived supplement representation, read it back against original native,
compare all fields/types/scalar bits/array dtype/shape/C-bytes/immutable ownership
and canonical original declared bytes. Measure full actual encoded and allocated
representation, dependency bytes and cold cost; raw overlap is not disk saving.
Original evidence remains intact. Whole-study fit/ETA and actual default runtime
still require a separate complete forecast/admission after these results.

## Custody, Cleanup And Exit

New ignored lane `carry-native-reference-01` under16.7/attempt-001. Only its
registered inactive synthetic pytest scratch is disposable after host PID/FD/
maps checks. Preserve source, all packets/blobs/FAILs/logs/JUnit/pins/artifacts,
data/env/offline cache. Verify protected hashes after cleanup and commit only
this work, excluding the owner's unrelated plan edit. A new failure stops;
record exact diagnosis and a finite successor before action, never blind retry.
Exit is qualified lossless opt-in representation plus one actual retained-packet
roundtrip/size result, not full Carry,16.7,16.8or release PASS.
