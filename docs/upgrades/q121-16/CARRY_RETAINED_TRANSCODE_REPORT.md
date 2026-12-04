# Carry Retained Packets - Full-Tree Transcode Qualification

15 November2026UTC. **PASS_EIGHT_REAL_RETAINED_PACKETS_FULL_TREE_EQUAL**.
[Admission](CARRY_RETAINED_TRANSCODE_ADMISSION.md),
[machine-readable evidence](carry_retained_transcode_result.json),
[original eight accounts](CARRY_CURRENT_PILOT_REPORT.md).

## What Was Proved

All eight complete original V2 packets were read, converted to the explicit
packed dialect, read back and compared across the entire existing capture root:
native,metadata,observation history,exception and getter roster. All **1043logical
data arrays /131,143,959array bytes**, primitive types, scalar float bits,
dtype/shape/F-order/raw array bits and immutable byte-backed ownership match.
The storage metadata carrier arrays are not counted as additional financial data.

There were **zero new native accounts, optimizers or builds**. Original hashes,
accounting/source-clock receipts and packets remain unchanged. The original
real-price/rate plus modeled-execution fidelity is not upgraded to observed
execution, independent OOS or a new economics/alpha-edge result.

The new `retained_packet` provenance explicitly identifies a cold namespace and
the original source path/schema/manifest/native-class metadata. It never pretends
to be a fresh PyO3 owner. Derived reads authenticate source segment/blob hashes,
exact inventory,intent and COMMIT without repeatedly decompressing source arrays.
This profile depends on retaining that source custody; deleting or moving the
source without an explicit resolution contract makes it unavailable. Ordinary
actual-native/synthetic defaults remain unchanged. Provenance alone is not an
accounting certificate; full-tree comparison and original receipts supply the
separate evidence here.

## Storage Results

Directory-accounted allocated bytes include files and directory blocks, not
merely compressed payload lengths. Both representations are retained, so this
table is **not disk space already reclaimed**.

| Case | Source allocated B | Packed allocated B | Files source -> packed |
|---|---:|---:|---:|
|low score |1,728,512 |1,003,520 |247 ->33 |
|mid score |1,687,552 |950,272 |247 ->33 |
|high score |1,622,016 |843,776 |245 ->33 |
|low audit |2,351,104 |1,294,336 |333 ->36 |
|mid audit |2,301,952 |1,224,704 |333 ->36 |
|high audit |2,211,840 |1,101,824 |331 ->36 |
|late audit |2,129,920 |954,368 |330 ->33 |
|continuous audit |2,236,416 |1,101,824 |332 ->39 |
|Total |16,269,312 |8,474,624 |2398 ->279 |

Allocated-directory reduction is **47.91%** across these exact packets. Codec-
accounted encoded bytes decrease8,403,353to7,635,359B; file/block overhead explains
why the physical reduction is larger. No field omission or financial simulation
change was used. This fixed-shape result is not a worst-case study storage bound.

## Phase Costs And Support

Each is one cold engineering observation, with source verification included:
source read0.308--0.371s, packed write0.869--1.162s, packed read0.338--0.370s,
whole-tree comparison0.224--0.290s. The new reader performs additional retained-
source custody checks; these are not identical old/new operations or repeated
public latency samples. No p50/p95 public speedup/regression gate is closed.

In particular, do not subtract these cold costs from the old50--53s live
execution-plus-capture timer and call the difference native latency. Preparation,
request serialization, callbacks/native execution and full-study costs remain
separately unmeasured. One-hour selection feasibility is still required.

## Tests, Resources And Cleanup

All265current cold tests actually ran:236existing store/format/packed nodes and
29new transcode/provenance/ownership/corruption/sidecar/no-overwrite nodes.
Architecture, eight consumers, reconciliation and host cleanup PASS; all native/
execution-import/IO boundary-denial lists are empty. No runtime recovery needed.

Eleven commands used77.983322449s; host cleanup3.179326080s. Peak observed RSS
360,845,312B (source suite), scratch50,966,528B. Host checks covered159PIDs/
5525protected files, then removed11372synthetic pytest files/seven internal
links without following. Observed cleanup free delta+50,958,336B, final free
9,602,031,616B. Retained14,430,208B/64MiB and an empty4096Bscratch parent at
receipt. Source/original and derived packets/artifacts/FAILs/logs/env/offline
dependencies remain, with post-cleanup source/evidence hashes checked.

## Mandatory Next Work

Complete immutable request-byte registry with policy identity separate,
supplemental declared score/wrapper/undefined fields and bounded complete study
ledgers. The codec root alone does not capture `FinancialWfoResultV1.score`.
Native output must persist before later supplement/measurement assertions.
Use these storage observations for prospective admission, not an assumed whole-
study bound or ETA. Full28x128/730D/RidgeV1/mature-meta/continuous-public-return
Carry, legacy owners, matched Mode1/soak and final16.8qualification remain open.
