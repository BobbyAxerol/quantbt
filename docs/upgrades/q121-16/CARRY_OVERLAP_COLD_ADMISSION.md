# Carry Retained Native / Wrapper Overlap - Cold Admission

15 November2026UTC. Auto-authorized recommendation under the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[16.7](../../../upgrade/implement.md#q121-16-7) and
[resource inventory](CARRY_FULL_STUDY_RESOURCE_INVENTORY.md). No full study
admission or storage saving has been established.

## Exact Question And Protected Inputs

Read only the one completed live writer control in
`.maturin/q121-16-7/attempt-001/carry-live-writer-pilot-01/cases/center-audit`.
Seal its result, original native packet, complete archive members/manifests and
native/account/supplement journal bindings before decoding. Require its prior
PASS and account0binding, immutable typed arrays and complete original output.
Use the existing packed reader, Objects store and score codec, not native IO,
an account, score recalculation or another representation writer.

Inventory all detached primitive arrays by source path/dtype/shape/raw C-order
SHA256/bytes. For every wrapper array, report exact native dtype/shape/bit matches
and separately dtype/raw-byte matches requiring a reshape; select one canonical
source path and retain candidate counts. Reject mutable/non-byte-backed arrays,
object/structured dtypes, unknown tree objects and input/ownership/hash mismatch.
Keep empty matches separate from nonzero bytes. Report both logical matched
bytes (which may repeat) and distinct referenced native bytes. **Neither is
compressed/disk savings.** This diagnostic does not remove/rewrite old evidence,
introduce references or certify an archive codec, whole-study fit or ETA.

## Gates And Resource Budget

First read14:55:17UTC; hard deadline15:15:17UTC,20minutes wall,<=300combined
command seconds/90percommand. Implement/seal source and pure tests before one
registered cold decode. Pure/architectureRSS<=512MiB; decoded cold packet may
use<=1GiB (a documented cold-only allowance, no native/model work). One worker/
numeric thread, scratch<=64MiB/retained<=16MiB, RAMavailable>=512MiB,
disk>=5GiBplus80MiBremaining forecast/10000free inodes. Full report JSON<=256KiB;
save complete output before assertion and preserve overflow/failure, no truncation.
0native/account/optimizer/fit/build/staging/network/CI/release.

Tests use authored byte-backed arrays/namespaces:exact and reshape-only matches,
dtype/bit/shape differences, zero arrays, duplicate paths, immutability, unknown
objects and bounded-tree failures. Actual cold decode is separately labeled
retained-evidence analysis, not a new financial observation. A new failure
stops, retains source/receipts and needs documented bounded recovery before action.

## Custody And Exit

New ignored lane `carry-overlap-cold-01` under16.7/attempt-001; cleanup only its
registered inactive synthetic pytest scratch after host PID/FD/maps checks.
Preserve original/new evidence, source/artifacts/data/env/offline dependencies,
all logs/JUnit/FAILs; verify protected pins afterward. Exit is a bounded measured
overlap inventory and next design decision. Any new lossless reference codec,
transcode, full-study budget or native execution still needs its own prospective
documented admission under the continuing goal, never a claimed saving here.
