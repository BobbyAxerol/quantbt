# Normalized Read Execution And Source Dispositions

## Result

**The single authorized normalized-read successor PASSed.** Q121-16.5 remains
OPEN; native/account execution is NOT_RUN, not authorized by this receipt.
See [machine result](normalized_read_execution_result.json),
[execution admission](NORMALIZED_READ_EXECUTION_ADMISSION.md),
[host cleanup](../../maintenance/Q121_16_5_NORMALIZED_READ_CLEANUP.md) and
[unified phase](../../../upgrade/implement.md#q121-16-5).

| Requirement | Actual |
|---|---|
| One registered command, <=78.897048s | One command, **35.887194s**, exit0/PASS; no retry |
| W0/W1 exactly once, <=32MiB source expansion | Two intents/two complete reads, **8,010,156B / 7.64MiB** |
| Original source identity/CRC/count/cursors/clocks | PASS; immutable input hashes and executable inventory reconcile |
| Durable debit/checkpoint before expensive lowering | PASS;20stages SEALED,40chain events, no outstanding reservation |
| No native/account/archive/trade decode | QuantBT-native imports/calls and financial calls0; archive/trade decode0 |
| Input dispositions, not financial qualification | Two reused typed controls; six source descriptors retained HELD |

The existing164tests/9subtests and synthetic profile receipts are prerequisites
reused from commit22e72a9, **not rerun**. This command changes no production
Python/Rust, request recipe, money, fee/risk rules, clocks, API or defaults.
The new exit utility only verifies saved metadata/hashes and performs registered
cleanup; it neither lowers source again nor runs a financial engine.

## Source And Clock Coverage

Both cells reuse the same original ETH-USDT400-level archive,2026-11-04:
W0[00:00,00:03)UTC and W1[12:00,12:03)UTC. Availability remains the declared
modeled row-order contract, not independently observed receive/sequence truth.

| Window | Parsed rows | First source row | Expanded source bytes | Normalized-read stage |
|---|---:|---:|---:|---:|
| W0 | 10,629 | 1 | 3,812,102 | 2.903842s |
| W1 | 11,387 | 2,289,031 | 4,198,054 | 2.847958s |

Total22,016rows. W0 retains its missing initial bootstrap/unknown ages;
W1 retains lineage from2,289,030prefix rows and the original saved state.
No archive reparse or prefix reconstruction was needed. No timestamp rounding,
invented exchange sequence, freshness relaxation, gap reset or forward lookup.
Source read reservations are durable before decoder open, CRC/EOF/count checks
precede parsed-row checkpoints. Cold exit verifies the chain and encoded
checkpoint/output hashes without another normalized-source or checkpoint gzip
decode. Controller/entry SHA custody reads compressed source bytes; this is
disclosed I/O, not additional source expansion or archive decoding.

## Actual Case Outcomes

| Case | Prepared source slots /4 | Blocked slots | FX invalidation holds | Disposition |
|---|---:|---|---:|---|
| W0-BASE | 3 | Slot2 stale/unconfirmed | 109 | HELD_FX_INVALIDATION_UNREPRESENTABLE |
| W0-COMPETE | 4 | None | 109 | HELD_FX_INVALIDATION_UNREPRESENTABLE |
| W0-GAP | 0 | All4 quarantined | 21 | HELD_FX_INVALIDATION_UNREPRESENTABLE; source GAP |
| W1-BASE | 2 | Slots2/4 stale/unconfirmed | 191 | HELD_FX_INVALIDATION_UNREPRESENTABLE |
| W1-COMPETE | 2 | Slots1/2 stale/unconfirmed | 191 | HELD_FX_INVALIDATION_UNREPRESENTABLE |
| W1-GAP | 0 | All4 quarantined | 24 | HELD_FX_INVALIDATION_UNREPRESENTABLE; source GAP |

These are **descriptors**, not six executable financial requests. A prepared
slot is not a submitted order or fill. The four BASE/COMPETE cases have
prefix-valid source under modeled clocks but cannot safely lower the required
FX invalidation into the current typed transport. A deleted/stale BBO must not
leave an old positive FX quote silently valid. The two negative GAP cases
correctly quarantine all slots; they are not positive candidates to force open.
Hold counts overlap between scenarios and are not independent observed events.

Across24source slots:11prepared descriptors,5stale/unconfirmed blocks and8gap
blocks. Two existing controls K01/K02 keep their exact request/lowering bytes,
five prepared commands total and native statusNOT_RUN. All eight dispositions
are durably retained. Unknown complete native-output bounds remain unqualified.
Strict source admission remains **0/6**, not a sequence/calibration certificate.

## Timing, Resource And Debit

The complete guarded command took35.887194s including custody checks; sampled
owned peakRSS362,303,488B (345.52MiB), within2GiB. Source stages contain the
nested normalized-read stages; do not add them as independent work. Recorded
lowering-stage times (including checkpoint publication) are:

| Window | BASE | COMPETE | GAP |
|---|---:|---:|---:|
| W0 | 2.388283s | 2.243527s | 0.342299s |
| W1 | 2.461699s | 2.634506s | 0.404514s |

This shows the optimized preparation now completes this registered workload
within its guard. The historical301.777780s attempt ended partially at timeout;
it is not a completed matched baseline. **No exact full-source/native speedup
ratio, p95 regression certificate or financial performance claim is made.**

Historical upper decompression debit1,798,934,685B + new measured8,010,156B =
**1,806,944,841B <2GiB**; reserved incomplete bytes0. Cumulative charged command
time521.102952301 +35.887194139 = **556.990146440 /600s**. Remaining43.009853560s
is accounting headroom, not permission for another read/retry. Original failed
attempts and their costs remain unchanged. The historical REGISTERED_NOT_RUN
receipt is not overwritten: a separate hash-bound owner activation and new
execution terminal record establish the actual outcome.

Cleanup checks166hostPIDs and5,168protectedfiles, zero busy/hash mismatch;
removes only the empty registered05scratch root. Observed free-space delta
**+4,096B**, not a large cache-reclamation claim. At cleanup: scratch0,
combined limited retained16,498,688B<16MiB, phase nonraw28,758,016B<96MiB,
free disk12,502,159,360B. Compact audit reuses the predecessor pin manifest
instead of copying thousands of unchanged hashes. All source, descriptors,
checkpoint/debit/stage blobs, original FAILs, logs, artifacts and environments
remain protected; subsequent compact terminal metadata is measured separately.

## Next Decision

Recommend a separate **cold-only contract/design step** for the BASE/COMPETE
FX-invalidation transport and complete native-output bounds, reusing retained
descriptors/checkpoints. Do not rerun normalized decoding, refresh a stale quote,
drop invalidation events or bypass the guard to admit finance. Any runtime fix,
native staging/handshake/pilot needs its own scope/admission. Parent/package
task/fill support, observed integration/calibration, whole-phase closure and
Q121-16.6/CI/push/release remain outside this one-read approval.
