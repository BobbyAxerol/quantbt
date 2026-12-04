# Adverse Source-Clock Successor Report

Date: 10 November 2026 UTC. Phase: **Q121-16.4 OPEN**, not16.5.
Historical checkpoint status: **INPUT_CLOCK_CORRECTION_PASS / FINANCIAL_PACKET_SAVED /
INDEPENDENT_ADVERSE_ACCOUNTING_BLOCKED_BY_ORACLE_PROVENANCE / GENERIC_NOT_RUN**.
Current approved successor: [cold recovery and full generic parity PASS](STAGE3_SHARED_CLOCK_RECOVERY_REPORT.md).
The checkpoint below and every failed receipt retain their historical meaning.
This follows the [owner admission](STAGE3_SHARED_CLOCK_ADMISSION.md), not a new
Rust build or completed two-pilot acceptance. Earlier receipts remain unchanged.

## What Changed And What Did Not

The new research input version `modeled_source_sequence_v2` changes exactly
`order_bundle.opportunities[3].source_sequence`:40001->30000. Original adverse
request SHA-256:
`d82076f9877136d578d13ad073f94fdd981c146858b1907ccd4dfdb34892f308`.
Corrected request:
`76969bbf1fb42b06741860b1a87d4197af5c9ed8bdebd5dffd61c665cbf53855`.

The structured whole-request diff proves all event/liquidity IDs, side, prices,
quantities/capacity, fees/risk/currencies/debt/locked cash, all economic/
available/received/microstep clocks and horizon are unchanged. Policy/spec/
decisions and all opportunity facts available at/before cancel cutoff are
identical. This is an **input-prefix proof**, not execution-prefix parity against
the invalid old request, which could never pass native admission.

Legacy builder/requests remain available solely to reconstruct exact historical
seals. The certified fresh path is `clock164_inputs.corrected()`, which validates
the one-field patch and complete external source order. It rejects duplicate/
conflicting IDs/sequences, retrograde streams and row-clock violations; base
returns unchanged. No core/Rust, public endpoint, money estimator, tolerance,
alpha logic, price, execution clock or methodology changes.

## Artifact And Preparation

Same native0.4.4 CPython3.12 wheel, no rebuild:
`7b0fc622079364bc9523fb3801eb3fa1d1352c1343afa817bc4c363ac7c1f19c`.
Exact extension/Rust/core/RECORD/source/loaded origin checks pass; source-core
plus staged-native local qualification is not installed-core/PyPI/remote proof.
Only private control helpers gain explicit runtime bindings to reuse existing
owner/child/restore/cleanup machinery. Fresh mutable account/order state is not
shared; the two base accounts are cold-read, never executed again.

Current source: **738 pure tests PASS, zero failures/skips**. These include21
new clock/control tests and one saved-packet provenance reproducer, alongside
the previous716tests. A passing reproducer confirms the remaining oracle gap;
it does **not** certify adverse accounting.

Historical failures remain: tests01 was refused before pytest because the new
child imported contracts before installing the pure boundary; lazy handlers
fix that ordering and have a regression. Tests02 has734PASS/3FAIL because three
negative fixtures were rejected by lower-level timestamp validation before
their intended assertions. Tests03 has737PASS after fixing those tests;
tests04 has738PASS including the saved real late-fill reproducer. No financial
slot was consumed by these preparation failures; no thresholds were relaxed.

Preflight independently re-audits both saved base accounts,413snapshots each,
their full facade parity, original request/spec/policy/source/native identities
and live-to-cold proofs. Their previously certified four fills, NAV/fees/debt/
inventory remain intact. It seals both original/corrected request identities
before new finance. Actual native source-clock admission now succeeds.

## New Pilot And Oracle Blocker

Exactly one new adverse/family intent is spent: historical8+new1=**9**. Native
`simulate` completes and the complete financial packet, immutable history,
received policy, metadata/reasons and lossless live-to-cold check are saved
before the oracle fails. **Adverse/generic is NOT_RUN**, no account retry.

The saved fill facts are:

| Report | Task/order | Command | Lots /side | Time |
|---|---|---:|---|---|
| 3 | 201 /51456 | 51456(place) | 1313ETH lots /buy | Entry |
| 4 | 201 /51456 | **301(cancel pending)** | 1ETH lot /buy | Cancel requested+0.5ms |
| 8 | 401 /102656 | 102656(place) | 1314ETH lots /sell | Registered exit |

Each ETH lot is0.0001ETH. All three reports retain revision1. Cancellation is
effective at requested+1ms; the late fill is economically between request and
effect and received1ms after its fill. BTC rejection reason is
`INSUFFICIENT_NATIVE_CURRENCY`, consistent with the intentionally cash-limited
scenario, not invented BTC activity or disappearance of the old dust error.

The financial kernel already sets `last_command_id` when a cancel is submitted
in `orders/execution_v1/submission.rs`; `carry/orders/emission.rs::fill_report`
publishes that latest command ID. Thus report4is compatible with pending-cancel
provenance while retaining its original order/task/revision/side. The cold
shared oracle instead requires `command_id==task*256` for every fill, producing
`shared fill differs from bounded callback identity/side`. The separate cold
lifecycle audit also needs to distinguish cancel **responses** from late fill
reports carrying that cancel command, rather than treating both as responses.
Latest-command provenance does not mean the cancel caused the fill: execution
opportunity identity and economic/receive clocks must still be joined separately.

No raw ID, fee, fill, timestamp or balance is normalized/edited to get PASS.
Native-reported terminal NAV is19,565.40392921USDT, but **independent monetary
accounting is NOT_CERTIFIED** at this checkpoint. A completed native result is
not itself an independent oracle proof or a positive-economics conclusion.

## Required Next Decision

The [narrow cold-recovery proposal](STAGE3_SHARED_CLOCK_ORACLE_PROPOSAL.md)
requests owner approval: prove pending-cancel provenance strictly, add negative
tests, audit this **saved** packet without native replay or Rust/request changes;
preserve the original failed receipt. Only after the current-source cold gates
PASS would the one generic pilot remain, cumulative maximum10and within the
already approved aggregate budget. No new finance has been launched under that
proposal or under an assumed recovery. No16.5/CI/push/release activation.

## Evidence And Resources

Lane: `.maturin/q121-16-4/attempt-001/stage3-shared-clock/`.
Source-bound command receipts, full request seals, packet/blobs and every
failed/passing log/JUnit are retained. `scope-stop.json` and
`commands/stopped-readback-01/cold.json` record only raw saved facts/source
diagnosis plus independent base re-audit, **not** adverse accounting PASS.

Through stopped cold readback, charged aggregate is **140.704799535/600s**,
including30s conservative external read/docs/metadata
charge, all preparation failures and the financial attempt. Prior grants stay
separate/additive, never reset. Observed peak owned RSS252,039,168B and
scratch48,078,848B remain below2GiB/64MiB; these are operational readings, not
speedup benchmarks.

[Host cleanup](../../maintenance/Q121_16_4_SHARED_CLOCK_CLEANUP.md) PASS checks
159PIDs/8,411protectedfiles,0busy/mismatch;onlythetwo registered inactive roots
are removed. Scratch0,retained117,362,688Bbelow128MiB;observedfreebytes
+68,689,920(notallattributedsolelytodirectorysize). All old/new source/data/
artifacts/envs/receipts/logs/JUnit remain. Cleanup8.959439895s brings charged
aggregate to**149.664239430/600s**, with final small metadata within the prepaid
external30s. Staging is absent and any later consumer needs verified restoration.
