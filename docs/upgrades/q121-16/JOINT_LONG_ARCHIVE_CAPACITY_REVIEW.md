# Joint 16.6 Long-Account Archive Capacity Review

Status: SOURCE REVIEW COMPLETE; FIVE LONG ACCOUNTS NOT ADMITTED BY THIS REVIEW.

Baseline supplied and inspected: `4227d87d85e5a57e21a9bf5646836f94708c8a4d`.
This is a storage/resource design review, not an implementation, execution grant,
native-emitter census, accounting certificate, or complete worst-case output bound.
The parent owns the five full-input manifests; a separate review owns emitter counts.
New census results must be reconciled with the formulas below before admission.

## 1. Findings And Recommendation

| Finding | Source-backed consequence |
| --- | --- |
| Aggregate raw defaults to 128 MiB and is capped at the shared store's 192 MiB constant. | Supplying a larger `Limits` value alone is rejected. These are not the 4 MiB per-packet limits. |
| Native and public complete histories are captured separately. | History numeric bytes count twice in logical admission; existing physical blob dedup does not remove that charge or duplicate readback memory. |
| Both histories retain per-snapshot `issues` in the root JSON. | Even all-valid empty issue rows alone exceed the global 256 KiB header allowance at 8,739 snapshots, before other fields. Raising aggregate raw does not solve this. |
| One-MiB chunks bound individual codec operations, not process RSS. | Native adaptation, public sealing, cold array reconstruction and audit-row expansion remain whole-result allocations. |
| Native observation V2 separately limits snapshots/cells. | An archive change cannot authorize a request exceeding those limits or omit requested observations to fit them. |

Recommendation: first derive the five complete input/emitter rosters. Prepare a
versioned, opt-in storage successor that encodes growing issue/reason metadata
losslessly and separates finite account-aggregate limits from existing per-blob
limits. Keep the old codec, defaults, packet caps and financial semantics unchanged.
Only add immutable content/view dedup if its measured resource benefit is needed;
it is not already supplied by current blob dedup. No particular larger aggregate
cap, including 256 or 512 MiB, is proved sufficient by this review.

## 2. Evidence And Its Limits

The [four-pilot report](JOINT_FOUR_PILOT_REPORT.md), lines 17-30, records:

| Account | Snapshots | Archive raw bytes | Archive encoded bytes |
| --- | ---: | ---: | ---: |
| P0 week | 544 | 872,818 | 214,425 |
| Pnew 10% week | 2,140 | 3,269,064 | 311,420 |

The parent additionally supplies 23,240 observation cells for Pnew week. That count
is a handoff measurement, not independently decoded or recounted here. Pilot raw
and encoded values are codec ledger measurements, not peak RSS or allocated disk.
The report's runtime peak RSS 295,903,232 bytes and final free disk
9,862,684,672 bytes are historical measurements, not current resource admission.

For sensitivity only, multiplying the seven-day Pnew measurements by `730/7`
would suggest approximately 223,171 snapshots, 2,423,600 cells, 341 million raw
bytes and 32.5 million encoded bytes. THIS IS NOT A CAPACITY PROOF OR ETA.
Event counts, state cardinalities, activity, gaps, compression and fixed metadata
do not necessarily scale linearly. In particular, this calculation does not
prove that the native 200,000-snapshot/2,000,000-cell limits are sufficient.

## 3. Existing Limits And Accounting

Relevant source locations, relative to the repository root:

- `tools/q121_runtime/joint166_archive.py:34`: raw default 128 MiB, encoded
  default 128 MiB, at most 1,024 segments and 1 MiB primitive chunks.
- `tools/q121_runtime/joint166_archive.py:41`: aggregate raw/encoded validation
  is coupled to `store.MAX_DECODED`/`store.MAX_ENCODED`.
- `tools/q121_runtime/campaign164_store.py:13`: decoded limit 192 MiB and
  encoded/store limit 128 MiB. Pilot encoded 16 MiB is a narrower admission,
  not the archive default.
- `tools/q121_runtime/joint166_archive.py:98`: each segment independently
  checks 256 KiB combined header/record and 4 MiB raw/encoded packet limits.
- `tools/q121_runtime/joint166_archive.py:234`: global root JSON, its record,
  manifest, intent and COMMIT together must fit 256 KiB.

For logical array occurrence `j`, let `B_j` be primitive bytes and `c=1 MiB`.
Current supported primitive scalar widths divide this chunk size. Then:

```text
S = 1 root segment + sum_j ceil(B_j / c), with zero chunks for empty arrays
S <= 1024
G = bytes(intent) + bytes(manifest) + bytes(COMMIT)
D = sum_segments [header bytes + max(NPZ bytes, expanded NPY-member bytes)
                  + segment-record bytes] + G
E = sum_segments [gzip(header) bytes + gzip(NPZ) bytes
                  + segment-record bytes] + G
G + root-JSON bytes + root-segment-record bytes <= 256 KiB
```

These follow from `joint166_archive.py:84`, `:98`, `:133`, `:230` and `:387`.
The manifest's `raw_bytes` and `encoded_bytes` omit `G`, although admission adds
it. Empty arrays still need root descriptors. Segment count alone does not prove
the global header fits. Current segments have one numeric chunk each; the
256-array allowance is per packet, not a 256-array whole-account restriction.

`campaign164_store.py:167` deduplicates identical encoded blob bytes on disk.
However, `joint166_archive.py:128` charges each logical segment/reference again.
Thus physical storage is instead the sum of UNIQUE encoded blob sizes, all
segment-record files, intent/manifest/COMMIT, plus filesystem allocation and
separate receipts. Dedup cannot be subtracted from the current logical `D/E`.
NPY/ZIP/gzip envelopes also mean encoded size is not universally bounded by
primitive bytes alone; a pilot compression ratio is not an upper bound.

## 4. Exact History Primitive-Byte Formula

`rust/native_event/src/financial_observations.rs:49` declares the full SoA;
`:114` appends exact field widths; `:172` clones each getter into a readonly array.
Let `N` be snapshots and `A/W/P/R` the TOTAL account/wallet/position/present-price
rows over the complete history, respectively. One history's primitive bytes are:

```text
H = 106*N + 32 + 13*A + 64*W + 33*P + 48*R

106*N + 32 = per-snapshot clocks 32, identities 24, kind 1, NAV 8,
             validity 1, flow count 8, plus four int64 offset arrays of N+1
13*A       = account ID 4 + NAV 8 + validity 1
64*W       = wallet key 8 + seven int64 buckets 56
33*P       = position key 8 + lots 8 + basis 8 + value 8 + validity 1
48*R       = price key 8 + clocks 24 + revision 8 + value 8
```

This is exact for numeric payload, excluding issue strings, JSON descriptors,
NPY/ZIP envelopes, compression and every non-history output component.

`src/quantbt/backends/financial_observations.py:128`, `:181` and `:265`
validate and reshape the same 24 arrays; `:80` and `:256` seal copies. Reshaping
does not reduce bytes. `joint166_archive_columns.py:159` captures both native
history and public `observation_history.buffers/header`, so current history
primitive bytes are **2H**, with separate view shapes retained.

For the declared joint scope of one account, three currencies and two instruments:
`A=N`, `W<=3N`, `P<=2N`, `R<=5N`, hence `H<=617N+32` and `2H<=1234N+64`.
These conditions must be rechecked against the final five request manifests.

The tighter cell constraint matters. Native observation source
`rust/crates/quantbt-engine/src/account/native_currency/observations.rs:199`
counts balances, positions, account slots, FX slots and instrument-mark slots,
including absent price slots. With fixed three-FX/two-mark slots:

```text
C = 6*N + W + P; C <= 2,000,000; N <= 200,000
H <= 359*N + 64*W + 33*P + 32
```

For fully populated wallet/position keys, `C=11N`; at `N=181,818`, one history
has 112,181,738 primitive bytes and both have 224,363,476 bytes. This permitted
count configuration already exceeds 192 MiB (201,326,592 bytes), before audit
or other outputs. It is not a claim that the five accounts attain these counts.

More generally under these joint-layout constraints, maximizing the formula
gives `H<=116,800,032` and `2H<=233,600,064` bytes. The maximum uses
`N=200,000, W=600,000, P=200,000, R=1,000,000`. This is a layout/budget upper
bound, not a complete-result bound or an emitter prediction. Changing native
observation allowances requires recomputing it; storage cannot bypass them.

## 5. Independent Root-Header Blocker

Native `financial_observations.rs:123` appends one issue sequence per snapshot,
even when empty. Public `financial_observations.py:229` preserves all N rows.
Only controller audit receives a special codec at
`joint166_archive_columns.py:147`; other lists remain literal JSON. Therefore:

```text
native.$object.observation_history.$object.issues         has N empty rows
observation_history.$object.header.issues                 has N empty rows
```

With `campaign164_store.py:30` (`indent=2`), those list elements have 12 and 10
leading spaces respectively. Their row lines alone use at least
`(16N-1)+(14N-1)=30N-2` bytes, excluding surrounding keys/closures and all other
metadata. At `N=8,739`, that is 262,168 bytes, exceeding 262,144 bytes.
Nonempty issues only increase it. Gzip does not fix a decoded JSON-header cap.

A versioned ragged/dictionary representation can preserve every row, repeated
issue, order, empty sequence and exact string without per-row JSON. Remaining
linear lists must also be inventoried: e.g. `order_output/execution_api.rs:158`
early rejections, `:382` report reasons, and `order_output/decision.rs:309`
received-report reasons. Fixing issues alone is not proof that the entire root
header fits. Neither hiding a large JSON header in an array without declaring
its decoded metadata budget nor omitting fields is equivalent qualification.

## 6. Other Full-Output Components

The complete bound must add all exposed getters and public metadata, not only H:

| Component | Source-backed primitive payload term | Remaining dependency |
| --- | --- | --- |
| Controller audit | `153*T + D_reason + D_status + 8*(U_reason+U_status+2)` bytes | T rows, unique non-null string counts U, exact UTF-8 dictionary bytes D |
| Wallet postings | `72*J` | Actual maximum posting rows J |
| Position postings | `80*K` | Actual maximum position-posting rows K |
| Carry trace | `72*F` | Actual maximum trace rows F |
| Carry liquidity | `80*L` | Actual maximum liquidity rows L |
| Orders/reports, products, terminal state, schemas, metadata and errors | Not closed by this review | Full emitter roster, multiplicities, string bounds and descriptors |

Audit formula source: `joint166_archive_columns.py:12` and `:46`. The 153 bytes
include three uint64 fields, seven int64, three exact 16-byte int128, float64,
bool, two uint32 dictionary codes and eight validity masks. At 200,000 rows,
numeric/codes/masks alone use 30,600,000 bytes. The existing row cap is explicit;
dictionary strings still require source bounds. All V2 scalar budget metadata
must remain in the controller dictionary, not disappear during columnization.

Posting/trace formulas follow `rust/native_event/src/financial_output.rs:214`,
`:240` and `:277`. A 256 MiB aggregate has only 4,235,392 bytes left after the
joint history upper bound plus 200,000 audit rows, before dictionaries, orders,
postings, descriptors and codec envelopes. That arithmetic does NOT certify
256 MiB; selecting 512 MiB without completing the ledger would not certify it
either. No universal arbitrary-exception string bound has been proved here.

## 7. Peak Memory Is Not The Archive Raw Counter

- Native history retains linked snapshot nodes and their vectors/strings:
  `native_currency/observations.rs:99`, `:128` and `:213`. Those heap objects are
  not accounted for by the primitive H formula. `rows()` at `:172` also allocates
  a full vector of references when adapting.
- `financial_output.rs:294` adapts a fresh history object on getter access.
  Public adaptation can transiently retain the native SoA, all getter clones,
  and sealed public buffers, approximately three H-sized numeric sets in that
  stage, in addition to original account/history/input/order storage. This is
  an allocation-lifetime observation, not a proven numeric RSS bound.
- Archive capture walks getters again while the public history remains alive.
  `bar_controller_output.rs:29` materializes full audit row dictionaries before
  the archive converts them into columns.
- Cold readback at `joint166_archive.py:314` retains chunk byte parts, joins
  another full array, then retains reconstructed arrays. Native/public copies
  are reconstructed separately. `joint166_archive_columns.py:79` expands audit
  columns into Python lists and then T dictionaries of 17 fields each.
- `joint166_pilot_worker.py:138` retains original and cold results for ownership
  checks. Do not assume that pilot object lifetime is safe for long accounts.

Chunking bounds individual packet decoding, not these whole-result allocations.
An RSS admission therefore needs measured worst-layout codec fixtures and an
explicit lifetime/ownership plan, with native memory and inputs included. Never
release the original owner after incomplete capture merely to meet RSS. Preserve
the partial/error custody and fail-closed status already defined at
`joint166_archive.py:156` and `:190`.

## 8. Storage-Only Options And Smallest Justified Scope

| Option | What it solves | What it does not solve |
| --- | --- | --- |
| Larger finite aggregate only | Logical D/E overflow if the full bound fits | Root metadata overflow, duplicated RSS, native observation budgets |
| Versioned issue/reason columns plus independent finite aggregate budgets | Root growth and larger complete logical payload, while retaining both histories | Getter/Rust heap and full readback/audit expansion |
| Immutable content table plus separate logical view descriptors | Exact native/public byte dedup, repeated physical/logical decoding when explicitly designed | Original native collection and all Python audit-row allocations |
| Streaming verified readonly content/readback | Limits reconstruction copies and permits incremental cold processing | A claim that current full-object APIs are already streaming |

The smallest justified next scope is the second option, conditional on the full
emitter/header/encoded/segment ledger and admitted peak RSS. Keep 1 MiB chunks,
4 MiB packets, 256 arrays per packet and 256 KiB global metadata; change none of
the accounting, clocks, fields, defaults or native event collection. Introduce
finite aggregate limits in a separately versioned archive contract rather than
globally increasing the shared store's per-blob constants. Existing small-packet
readers/stores must continue rejecting their former invalid inputs. A larger
aggregate encoded store, if required, needs its own explicit finite budget too.

If dedup is necessary, a V2 content table must distinguish unique immutable byte
content from logical array/path/view IDs. Preserve each dtype, endian, shape,
ordering, null mask, int128 byte encoding, uint64 domain and float bit pattern.
Native flat/public reshaped views may share verified immutable bytes, not mutable
account/order/RNG state. Dedup must be based on exact bytes, not semantic equality
or an assumed correspondence between getters. Verify all content hashes and the
complete declared logical-view roster; distinguish legitimate sharing from
reused/orphan segment/view references. V1's reuse/orphan checks must not simply
be disabled. No object dtype, pickle loading, symlink or path traversal.

Current physical CAS dedup is NOT that content/view schema. This broader change
needs separate source/codec/ownership proof; no measured benefit is asserted.
If verified readonly mapping/streaming is introduced, preserve durable intent,
incremental custody and final COMMIT, full errors, provenance and all getter
fields. A storage writer's origin/complete flag remains no financial proof.

## 9. Admission And Handoff

Before five 730-day replays, the parent must join:

1. Exact five request identities and zero-account input census with authoritative
   upper bounds for snapshots, cells, controller audit, orders/reports/postings,
   native/public metadata, reasons and partial/error capture. Unknown stays HELD.
2. Complete primitive plus codec-envelope ledger, global root/manifest/intent
   bound and segment count. Label measured-output gates explicitly if used;
   do not call a forecast a source-proven static bound.
3. Versioned lossless codec proofs, including empty/nonempty issues, all getters,
   V2 metadata, nullable int128/uint64, NaN/signed-zero bytes, view shapes,
   incompressible boundaries and independent packet/aggregate/header caps.
4. Negative corruption/missing-COMMIT/orphan/reuse/overflow/partial-owner tests,
   and an admitted RSS lifetime plan. Reuse existing financial results where
   identity permits; a storage-only change does not itself require optimizer or
   successful-account reruns.
5. Sequential account execution if admitted. Peak active RSS is not the sum of
   five concurrent accounts, but retained output is cumulative over all five.
   Free disk before launch must cover 5 GiB reserve plus INCREMENTAL peak new
   retained outputs, active scratch/staging and failure allowance. Already-used
   protected files are preserved, not charged twice against current free space.

Only the small pilot sizes are measured archive evidence here. Exact numeric
history/audit formulas and the header counterexample are source derivations;
the complete long-account storage/RSS bound remains open pending census and
emitter join. Native snapshot/cell changes, if necessary, remain separate from
this storage-only scope. Nothing here authorizes field truncation, dropping
invalid observations, audit draining, account reset/replay or forced flattening.

## 10. Review Custody

Only this new document was authored. No module import, test, decode, account,
optimizer, build, data acquisition, environment or commit was performed. No
scratch, consumer or runtime resource was created, so none requires cleanup.
Implementation and test files were not changed. Writes stop at this handoff.
