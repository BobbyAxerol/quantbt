# Bounded Actual Checkpoint Inventory Read Report

12 November2026, Asia/Saigon. **CHECKPOINT_INVENTORY_PASS_NATIVE_HELD.**
[Registration](CHECKPOINT_INVENTORY_READ_REGISTRATION.md),
[machine facts](checkpoint_inventory_read_result.json),
[cleanup](../../maintenance/Q121_16_5_CHECKPOINT_INVENTORY_READ_CLEANUP.md),
[phase](../../../upgrade/implement.md#q121-16-5).

## 1. Status And Actual Scope

The approved derived-checkpoint read/inventory completes. Exactly two saved
checkpoint blobs and their two bootstrap sidecars opened once each; no original
raw/normalized archive reread. Encoded/raw hashes, exact sizes, gzip CRC/EOF/
single-member contract, original identity/cursor/member/half-open clocks and
bootstrap lineage PASS. Six source cases scanned, **zero native accounts**.
Phase16.5 remains OPEN, not whole-guide/observed-liquidity/calibration PASS.

Owner approved decode/native conditionally. Native is held by missing complete
output/admission proofs, **not by missing owner execution permission**. No gate
was bypassed or relabeled; no native wheel staged or rebuilt unnecessarily.

## 2. Baseline, Source And Protection

Baseline1c47124, core1.2.1/native0.4.4 unchanged. The predecessor source task has
fresh571primary/16subtests/architecture/cleanup PASS; its old failure stays.
Add only checkpoint165_read.py,11synthetic protocol tests and registration.
Seal1,231source pins,153old/task-metadata hashes and974historical stat identities.
All previous source unchanged; four payload stat identities bound before reads
and verified again at exit. Unrelated owner plan edit remains excluded.

## 3. Planned Versus Actual

| Work | Actual |
|---|---|
| Successor two expected strings and6MiB retained amendment | Committed1c47124; source/synthetic scope PASS |
| Read harness protocol/architecture |11primary PASS,0FAIL/SKIP; architecture0violations |
| Actual checkpoint/bootstrap access |2checkpoint +2bootstrap intents/completions; no retry |
| Decoder | W0/W1 exact hashes/CRC/EOF/identity/rows/bootstrap PASS |
| Scanner |6case inventories and lossless output roundtrips PASS |
| Native |0staging/accounts; HELD finite-output/emitter/admission prerequisite |
| Cleanup/custody | PASS; only registered synthetic scratch deleted |

## 4. Authority And Contracts

The fail-stop harness reuses the qualified bytes decoder/scanner and strict
filesystem/JSON/blob helpers. It does not execute money or infer fills. Native
imports, endpoint/account execution and network are denied throughout tests/
read. One durable/fsynced16MiB reservation precedes all payload access; ordered
create-only intents precede safe no-follow opens. Failure retains full debit.
Successful whole-run completion replaces the reservation with the exact byte
charge in a new exit receipt; the original reservation is never rewritten.

One decode/window feeds three scenarios in memory. Compact compressed inventory
outputs are lossless and capped by actual bytes; no original source data copied
or truncated. Their compression is not a future native-output sizing proof.

## 5. Actual Data And Source Measurements

OKX ETH-USDT spot,4November2026UTC, same saved three-minute W0/W1 windows.

| Window | Rows/groups | Encoded checkpoint B | Decoded checkpoint B | Bootstrap levels |
|---|---:|---:|---:|---:|
| W0 |10,629/10,629 |399,111 |5,875,250 |0, explicitly missing |
| W1 |11,387/11,387 |434,062 |6,492,658 |800, individual ages unknown |
| Total |22,016/22,016 |833,173 |12,367,908 |No freshness invented |

The two bootstrap files total21,821B; these are uncompressed inputs, not added
to checkpoint decompression bytes. Maximum rows in a source timestamp group1
in both windows. These archive clocks do not certify venue sequence or receive
continuity. No additional source/date/rules coverage is claimed.

| Case | Peak/terminal retained keys | Terminal zero/tombstone keys | Prepared/blocked slots | Arrival eligible depth upper |
|---|---:|---:|---:|---|
| W0-BASE |2,048/2,048 |1,248 |3/1 |1,1,5 |
| W0-COMPETE |2,048/2,048 |1,248 |4/0 |1,1,1,1 |
| W0-GAP |852/852 |52 |0/4 |No prepared arrivals |
| W1-BASE |2,457/2,457 |1,657 |2/2 |1,1 |
| W1-COMPETE |2,457/2,457 |1,657 |2/2 |1,1 |
| W1-GAP |1,002/1,002 |202 |0/4 |No prepared arrivals |

Total11prepared/13blocked of24slots, **not11orders accepted or fills**. Stale/
unconfirmed per-price evidence blocks W0-BASE slot2, W1-BASE slots2/4 and
W1-COMPETE slots1/2; labeled GAP blocks all its slots. COMPETE arrivals share
the same displayed source upper bound; duplicated bounds cannot be added as
independent liquidity or used as fill evidence. Source union over the entire
window is2,048/2,457keys; GAP lowering correctly quarantines later rows rather
than retaining their executable state. This is why its retained peak is lower.

W0/W1 BASE and COMPETE emit10,630/11,388liquidity events and8,035/8,834FX events.
FX invalidation event counts246/225 respectively; GAP counts2/4. These are
emitted modeled V2 events, not the repeated historical V1 hold sidecars.
Different definitions/expiry processing forbid one-to-one comparison with old
hold counts. Dependencies and source causes are retained in lossless inventories.
Projected input/command-clock density maxima2--3 are **not** internal scheduler
fanout. No bound is inferred for scheduler-generated actions or getter bytes.

## 6. Tests, Roundtrip And First Divergence

Fresh11protocol cases PASS: pre-open reservation/intent durability; hash/stat/
alias failures retain intent and full debit; no retry; fixed index/order/four-
open cap; create-only reservation. Guarded architecture PASS,0violations.
Prior571/16subtests PASS is reused by exact old-source equality, not rerun or
added to the11new cases. No new execution failure/skip in this lane.

All six newly generated inventory blobs pass encoded/raw hash/length/gzip/JSON
roundtrip and summary joins. Their combined raw metadata3,443,854B compresses
losslessly to319,977B. This is output-metadata decoding, not another source
checkpoint read/debit. Original payload reopens0. First missing native term in
every case: shifted_internal_scheduler_fanout; complete getter/error/codec
certificate also absent. No actual native preflight success is claimed.

## 7. Native Disposition And Economics

Read authority was sufficient and used. Native conditional authority remains
unused because actual-source guard_output_bound()/admit_output_bound() still
HOLD without a trusted artifact-bound actual emitter and complete finite bound.
The synthetic emitter/STORE codec cannot certify actual NPZ/JSON/gzip/error
capture; source retained-key/density counts cannot prove native reports,
postings, reservation/sweep staging, callback/partial/error or full-output bytes.
See source-bound native-preflight.json for exact blocker symbols/pins.

Next engineering work is finite case-specific cardinality/clock derivation,
actual emitter/error/codec certificate and enforcement before mutation; then
fresh exact-wheel identity/cold oracles before any already-conditionally-approved
native run. Do not simply remove the hardcoded HOLD, lower fidelity, truncate
requested audit data, reuse a synthetic ID or count caller integers as proof.
This report does not request native permission again or pretend those proofs exist.

Decoded row objects were worker-owned and released at exit; no live-cache or
full native-input recovery claim. Inventory blobs retain measurements/dependencies,
not complete executable V2 requests. Later input custody must reuse an applicable
qualified frozen request or register any necessary bounded re-read explicitly;
this completed two-read grant is not automatic permission to decode again.

No economic PnL/fill/Sharpe/decay/calibration measured here. Three-minute windows
do not meet broader multi-date/algorithm-task acceptance; public trades stay
display-only. Native financial authority and existing economic defaults unchanged.

## 8. Performance, Budget And Cleanup

Pure harness2.231667s; actual complete read/scan32.156673s; peak sampled owned
RSS258,985,984B (about247MiB), below512MiB. No matched product-speedup benchmark.
Cold inventory audit0.458036s, completed cleanup command0.719933s; final metadata
costs are additional within reserved allowances.

Source grant600s carries310.818596s; new preparation0.502967s + pure2.231667s +
30s cleanup/static/metadata allowance gives343.553230s upper debit, separate
from the read amendment. New read120s has32.156673s +20s allowance =52.156673s
upper charge. Old read556.990146s is kept; combined upper609.146820s is not a
reset or a measured cumulative elapsed time. The120s amendment is explicit.

Reservation upper1,823,722,057B is retained unchanged; successful exit charges
12,367,908B exact, cumulative1,819,312,749B. Bounded-native45/64 and previous
qualification622.419160s remain unchanged. No free historical work/retry.

Host cleanup161PIDs/0busy,1,231source pins,153old hashes/974stats and31current
files reconcile. Only scratch/checkpoint-inventory-read-01 removed:139,264
allocated B; observedfree+303,104B, separate quantities. At cleanup scratch0,
lane790,528B/2MiB, phase nonraw51,470,336B/96MiB; diskfree12,171,223,040B,
inodes6,202,931, RAMavailable7,159,914,496B. Compact metadata is additional.
Every original payload/source/artifact/evidence/environment/cache/service stays.

## 9. Handoff And Artifact Index

Create-only checkpoint-inventory-read-01 holds source/evidence/stat entry,
protocol JUnit/log/receipt, reservation/four intents/completions, two window
certificates, decode-complete, six inventory blob refs, cold/native gate,
cleanup/budgets/final metadata. Machine facts bind hashes and measured counts.
Original sealed metadata admission is preserved with its old false flags;
the separate read entry records new authority, never rewrites historical rights.

Local source/report commit only. No native staging/build/account, HTTP,
optimizer,CI/push/merge/tag/release, package publication or16.6. Rollback is
disable the research orchestration, not erase scientific or failed evidence.
