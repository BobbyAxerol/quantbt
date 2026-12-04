# Joint Risk And Chronological JSONL Qualification

21 November 2026. Baseline `2d95f2c`. Nine new once-only accounts: eight
successful original public returns and one intentional post-commit export
error. No account, optimizer or completed study was replayed.
[Admission](EVENT_JOINT_RISK_EXPORT_ADMISSION.md),
[cold recoveries](EVENT_JOINT_RISK_EXPORT_COLD_RECOVERY.md),
[machine evidence](event_joint_risk_export_result.json),
[supported routes](EVENT_JOINT_RISK_EXPORT_SUPPORTED_MATRIX.md).

## Account And Risk Results

Existing event V4, one shared gross-cross/netting account, capital1,000,
leverage10, MM0.5%, multiplier1, zero fees/funding/slippage. Prices are explicit
synchronized modeled OHLC/OLHC segments, not observed intrabar timestamps.

| Test | Python | Rust | Meaning |
|---|---:|---:|---|
| Matched long10A/short10B, OHLC | 1,000 | 1,000 | Same price path cancels net PnL; positions10/-10 remain open |
| Matched long10A/short10B, OLHC | 1,000 | 1,000 | No fictitious joint loss from incompatible extrema |
| Real breach19/-19, OHLC | Liquidated | Liquidated | At A100/B151.37470542, equity=MM23.88059701 |
| Real breach19/-19, OLHC | Liquidated | Liquidated | At A48.10896588/B100, equity=MM14.07035176 |

All eight have two actual entry fills at opening100. The matched account's
closing gross IM200/MM10 is retained. True breaches occur in the first path
segment, before close, with positive equity reaching maintenance. The existing
zero-equity liquidation convention then sets equity/inventory to0; it does
not produce invented market liquidation fills or exchange-exact bankruptcy.
An always-exit-first policy or disabled liquidation is not used.

Python/Rust equity, positions, fees, funding and margin paths match. Four Rust
successes directly reconcile the complete native batch/journal, captured ID
mapping, fills, command dispositions, event ordering, phase, opening/closing
clocks and financial paths with public data. Pure negative mutations of ID,
clock, position and policy are rejected. This is not merely final-equity parity.

## Export And Failure Custody

Eight successful accounts produced24actual JSONL tables:16command rows,
16fill rows and36event rows. Complete readback retains identity/schema/order
and uses the existing1e-8financial tolerance for pandas finite float rendering.
JSONL is not bit-lossless f64 or arbitrary nanosecond serialization; original
native/pickle packets preserve full bits. Whole-hour fixture clocks are exact
under the existing millisecond ISO export convention.

Q09intentionally raises `Q121_INTENTIONAL_EXPORT_FAILURE` after beginning the
first export. Its account has already committed equity1,000/positions10/-10
and two fills. The full native return, stopped owner, original traceback and
partial file remain. A separate cold comparison reconciles the saved owner
with native facts, without inventing a successful public result or rerunning
the account. Failure custody is distinct from a valid completed export.

Q01's first comparison failed because final public Fill objects add six null
lineage fields after the native-event export. Only those named null additions
are normalized; non-null values and unrelated missing fields are never dropped.
The original account/export was cold-recovered in place. **Non-null enriched
lineage needs its own producer/export witness before a general export claim.**
Parquet engines are absent: its explicit missing-dependency preflight passed;
positive Parquet roundtrip remains unqualified, to complete with the optional
installed consumer in16.8. Neither missing item is relabeled PASS.

## Evidence, Resources And Remaining Scope

Twenty-nine current source/cold/negative tests and architecture PASS. Earlier
15/17/18/20node runs are historical subsets, not added to29. All9original
accounts were charged;18actual entry fills, zero financial retries/builds/JIT/
optimizer proposals/production edits. Exact current native060028d6was freshly
staged and authenticated before financial use; no wheel rebuild was needed.

Three guarded FAILs remain: pre-staging inherited codec import, Q01null-lineage
assertion, and a refreshed surface wrapper sandbox bind-mount failure. Source
recovery removed an unused import; the original all-nine constructor PASS
remains, with each unused worker independently checking exact origin/artifact.
Independent review strengthened native error-prefix custody and direct journal
comparison before any Rust account. Final cold tests cover all saved packets.
All source versions, partial exports, failures and elapsed costs remain.

Guarded commands through the final stopped-owner audit111.342105s, plus
publication/metadata/custody; no speedup claim. Native/public outputs remain
under unchanged256arrays/256KiBheader/4MiB and public2MiB caps. The final index
records actual maxima, host checks twice, two full inherited hashes and exact
inactive scratch cleanup; see [cleanup](../../maintenance/Q121_16_7_EVENT_JOINT_RISK_EXPORT_CLEANUP.md).

The named joint-risk and JSONL/failure witnesses are qualified only in this
scope. P2venue/recorded lifecycle, asynchronous closed-action authority,
execution/performance gates, outstanding export details and16.8remain required.
No CI, push, merge, tag, release, publication or default promotion.
