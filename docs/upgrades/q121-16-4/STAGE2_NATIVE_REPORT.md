# Stage 2 Native Pilot Report

Date: 9 November 2026, Asia/Saigon. Phase: **Q121-16.4, still open**.

Current disposition: **PASS_BOUNDED_STAGE2_NATIVE_PILOTS_AND_COLD_PARITY**.
Eight native sessions were spent exactly once. The first saved packet was
reconciled without rerunning its account, then seven unspent cases completed.
All four family/generic pairs have full numeric/policy/reason parity. This is
not a whole-phase, long-campaign or venue-calibrated acceptance.

## Authority And Unchanged Inputs

The [original admission](STAGE2_NATIVE_ADMISSION.md) authorizes preparation then
at most eight pair/cross-venue x base/adverse x family/generic short pilots.
The owner subsequently approved the [clock-only cold recovery](stage2_native_recovery.json)
and [actual-buffer cold consumer V2](stage2_native_recovery_v2.json), without
rerunning the first financial account. Four complete request/spec/policy
seals remain those in the [pure report](STAGE2_PURE_REPORT.md) and
[provenance followup](STAGE2_PROVENANCE_FOLLOWUP.md).

No core/Rust, recipe, source clock, fee, loan, sizing, lot grid, tolerance or
native artifact was changed. The exact candidate is
`508b37af930f3d3c9846ddc2cfa057f1ecf063474227b7aa5891da9ae12f1c03`;
wheel SHA-256 is
`0554d6dedfcd4238155fb5ffe5103e792b3b9c816947b08561bf95ed4bbc244c`.
Restoration is not a rebuild or site-packages replacement.

## Tests And Execution Journal

Evidence root: `.maturin/q121-16-4/attempt-001/stage2-native/`.

| Step | Result | Meaning |
|---|---|---|
| `commands/tests-01` | 380 passed | Initial pure actual-shaped oracle/packet/guard coverage; no financial or native imports. |
| `commands/preflight-01` | PASS | Four original seals, source, exact artifact and complete output forecast. |
| `commands/restore-01` | PASS | Exact certified wheel members restored. |
| `commands/pair-base-family` | FAIL_RETAINED | One completed financial session; packet saved before the new oracle failed. No retry. |
| `cleanup-01` | Operational PASS | Host-checked scratch removal before current-source requalification; not a financial certificate. |
| `commands/tests-02` | PASS | Clock correction and fail-closed recovery tests. |
| `commands/tests-03` | **486 passed** | Final current roster also includes the shared Stage 1 native guard regression. No failures/errors/skips. |
| `commands/preflight-02` | PASS | Same four full seals and artifact; no new financial session. |
| `commands/restore-02` | PASS | Same wheel restored after cleanup; no build. |
| `commands/reconcile-first-01` | FAIL_RETAINED | Zero new sessions; corrected clock check passes, then actual borrow-posting lineage fails. Queue remains stopped. |
| `cleanup-02` and `metadata-01` | Operational/custody PASS | Both failures and all inputs retained while the broader cold correction awaited approval. |
| `commands/tests-04` | **496 passed** | Current-source clock, actual operation lineage, resource, packet, loan, two-wallet and guard tests; zero failure/error/skip. |
| `commands/preflight-03`, `restore-03` | PASS | Same four full seals and exact wheel; no account execution. |
| `commands/reconcile-first-02` | PASS_SAVED_STAGE2_PACKET_RECONCILED_NO_RERUN | Full intermediate/terminal accounting on the first original packet; zero new sessions. |
| Seven later finance commands | PASS | Only the seven unspent cases; no further finance failure or retry. |
| `commands/readback-final-01` | PASS_EIGHT_STAGE2_NATIVE_READBACK | Eight saved packets and four full numeric/received-policy/reason-text comparisons in a fresh consumer. |

The final test count is one current-source suite, not the sum of repeated runs.
The complete conditional numeric-history bound is 37,597,816 bytes for eight
cases. Including the other declared semantic groups, the forecast is 47,559,288
bytes, below the 48 MiB increment. This is a forecast plus live guards, not a
proof of compression or a certificate for output not yet generated.

## Failure 1: Exchange Knowledge Is Not Client Receipt

In the original saved packet, fill report 8 for task 1,000,000 has economic,
available and received time `1641776400001000000` (EXIT+1 ms). Its registered
opportunity is exchange-available at `1641776400000000000` but client-received
at `1641776400002000000` (EXIT+2 ms).

The first cold matcher wrongly required opportunity client receipt before
exchange fill. The approved correction removes that condition only. It retains
exchange availability, unique finite opportunity, staleness, consumed capacity,
fees, source IDs, callback activation and resource checks. The callback uses
received balances/principal/interest, not an unreceived quote getter.

This follows the existing [exchange/client contract](../q121-08/compatibility_notes.md#times-and-facts)
and [liquidity information rights](../q121-09/liquidity_replenishment_contract.md#causality-reset-and-reporting).
Positive/negative literal tests cover delayed receipt, future exchange
availability, stale/missing/duplicate opportunity, capacity and received-feedback
restrictions. Original clocks and the saved packet remain unchanged.

## Failure 2: Carry ID And Financial Operation ID Are Different

The saved borrow trace uses carry event ID `144115188075855880`. At its clock,
the packet contains two postings with operation/source ID `6917529027641081984`:
available ETH increases from 0 to 26,120,000 counts, and principal increases
from 0 to 26,120,000 counts. Currency quantum is 1e-8, so both are **0.2612 ETH**.

The cold resource oracle joins `posting_metadata.source_event_id` directly to
the carry trace ID. It therefore finds no postings and raises
`actual borrow base/principal postings differ`, despite those two actual rows
being present. The existing native carry operation encoder uses a separate
operation/source namespace and retains the carry ID as correlation. No native
accounting defect has been established by this mismatch.

The current literal resource fixture used the same identifier for both layers,
so the pure suite did not expose this actual-buffer join error. Completing
the actual-output oracle requires a precise lineage contract and negative
tests; it must not infer identity by selecting whichever amount makes a check
pass or waive money/clock/capacity checks.

**Resolved in the approved cold-consumer successor:** the bounded first,
fee-free draw binds slot zero of the existing operation-V1 namespace
`2^62 + carry_event_id * 16`. Both operation and source IDs must match before
checking the exact money deltas. The actual-shaped fixture now uses separate
carry/operation IDs; wrong source/operation/clock/account/currency, missing
principal and one-count asset/liability mutations reject. No amount-based
identity search, tolerance relaxation or native change occurs.

The second failure also remains immutable. `reconcile-first-02` independently
passes the original packet on current source, with no native import/session;
only then did the seven remaining cases run. The failed parent/child/readback
receipts are not relabeled PASS. New recovery authority pins their original
bytes, the previous approval and the separate passing reconciliation.

## Actual Pilot Results

Each row represents two independently executed facades with exact full numeric,
received-policy and reason-text parity. Amounts below are USDT unless marked
ETH. These are conformance controls, not fitted alpha performance claims.

| Family / scenario | Fills per run | NAV snapshots per run | Terminal NAV | Trading increment versus opening holdings marked at close | Native fees | Remaining principal |
|---|---:|---:|---:|---:|---:|---:|
| Pair / base | 4 | 1,141 | 20,057.98612434 | +57.98612434 | 1.48003073 | 0 ETH |
| Pair / adverse | 3 | 1,136 | 19,971.52587260 | -28.47412740 | 0.95404647 | 0.13155046 ETH |
| Cross-venue / base | 4 | 392 | 18,647.33376084 | -0.06623916 | 0.05533916 | 0 |
| Cross-venue / adverse | 2 | 383 | 18,641.24258447 | -6.15741553 | 0.01821553 | 0 |

Across eight packets, **6,104 observations** are checked against independent
fill/loan/common-FX arithmetic, physical-account NAV and observed posting
continuity. Maximum NAV absolute difference is **3.637978807091713e-12**,
below the unchanged 1e-8 threshold; wallet/fee/principal counts are exact.

Both pair scenarios accrue 0.00025046 ETH interest. Base repays all principal
and interest and retains 0.00004954 ETH lot-rounding dust. Adverse consumes only
0.1313 ETH of the actual 0.2612 ETH borrowed output; the remaining 0.1299 ETH
is used for interest-first repayment. Interest is paid, while 0.13155046 ETH
principal remains explicitly valued as a liability, not erased or forced flat.
The long BTC exit spends only the actual 0.021253 BTC predecessor output.

Cross-venue starts with one ETH in each prefunded wallet. Those opening holdings
marked at the terminal common price are worth 18,647.40 including cash, rather
than the opening 20,000. The base trading increment is therefore -0.06623916,
not the entire opening-inventory MTM loss. Base ends with one ETH per wallet.
Adverse ends with 1.0075 ETH in account 0 and exactly one ETH in account 1;
the missing leg and partial exit remain local, with no pooled cash or invented
borrowing. This explicitly distinguishes inventory MTM from trading economics.

## Session And Resource Ledger

| Item | Actual through final eight-packet cold readback | Approved ceiling |
|---|---:|---:|
| New financial sessions | 8 | 8 cumulative |
| First account reruns | 0 | 0 |
| Aggregate charged wall time | 148.033175 s | 1,200 s |
| First public simulate | 0.029399 s | Not a standalone speedup benchmark |
| First finance command including preparation/audit/guard | 4.535247 s | 120 s/run |
| Sampled peak process-tree RSS | 244,609,024 bytes | 2 GiB |
| Sampled peak registered scratch | 18,997,248 bytes | 64 MiB |
| Retained at final cold check | 86,126,592 bytes | Whole-phase 128 MiB |

Aggregate includes the failed account, all current successor commands, the
first cleanup and a conservative five-second charge for read-only diagnosis;
earlier pure and other family ledgers remain separately retained, not reset.
Terminal cleanup/final metadata add their measured costs to this subtotal.
No network, build, optimizer, dependency, service stop, CI, push or release ran.

## Remaining Work And Limits

1. The registered eight short pilots, current-source pure tests, full cold
   reconciliation and all four facade comparisons are complete. Historical
   failed receipts remain; a separate successor certifies the original packet.
2. Calendar/shared composition and other parent 16.4 data/lifecycle blockers
   remain separate. These are short hybrid conformance pilots, not long-run
   activity/economic support or venue-calibrated matching. 16.5/16.6 have not
   started under this grant.

The [cleanup journal](../../maintenance/Q121_16_4_STAGE2_NATIVE_CLEANUP.md)
keeps both earlier operational receipts and the terminal cleanup separately.
Terminal `cleanup-03` verifies 169 host PIDs and 7,737 protected files, zero
busy owners/mismatches, removes the two inactive registered roots and observes
20,905,984 additional free bytes. Scratch is zero; retained is 87,224,320 bytes
and disk free is 13,870,841,856 bytes. Charged time through that cleanup is
154.191790 / 1,200 seconds; final metadata verification adds its measured cost.
Operational cleanup does not turn either failed financial/cold receipt into PASS.
