# Calendar And Shared-Account Contract Qualification

Status: **PASS_STAGE3_PURE_LOCAL_NOT_FINANCIAL**, 9 November 2026 UTC.
This closes the approved code/pure work package, **not Q121-16.4 as a whole**.
No financial session, native import/restoration/build, HTTP, optimizer, CI,
push or publication was performed.

## Contract And Source

[Approved recipe/budget](STAGE3_PURE_PROPOSAL.md),
[machine admission](stage3_pure_admission.json),
[plan](../../../upgrade/implement.md#q121-16-4).

| Item | Calendar | Shared composition |
|---|---|---|
| Public family | `calendar_spread` / arbitrage | `portfolio` |
| Inputs | Actual ETH-USDC September/December 2026 dated contracts | Retained ETH/BTC/USDT hourly week, 3-10 January 2022 |
| Account | One account, 20,000 USDC, initially flat | One account, net 20,000 USDT including 0.5 ETH and 500 principal debt |
| Orders | Native-locus primary package, received-actual-fill hedge and release-bounded unwind | Fresh fixed-priority ETH/BTC policies, fee-inclusive 2,000 budget each |
| Model | Fee 0.0004, gross IM100%/MM5%, finite capacity/availability | Same fees/risk; simple 5% Actual/365 debt; shared cash/reservations/capacity |
| Adverse | Partial hedge/near exit, absent far exit | Locked 15,000 cash, partial depth, late fill before cancel, missing BTC exit |
| Horizon | Pre-expiry only; 66 eligible common source hours | Sparse event/grid NAV; debt and opening inventory preserved |

Source bodies/manifests/checksums are rechecked before constructing full typed
requests. Calendar quantity is lots x0.001ETH with multiplier1, not a second
0.001 multiplier. USDC is its own numeraire; no assumed stablecoin conversion.
Only completed bar close and volume may create the explicitly modeled later
quote. Missing exact rows, stale/future marks and prefix-band violations fail.

Calendar requires actual product definitions. The ordinary committed-price V1
guard rejects product-managed marks, so this request uses existing meaningful
primary package plus explicit package risk updates. No core guard was removed.
Future mandatory profile schedule fields are unexercised modeled metadata;
there are no historical fixing/expiry/payment events in these requests.

## Tests And Sealed Outputs

**185 distinct tests PASS, zero skips/errors** on final source, including the
affected shared Stage2 guard regression. This is not a rerun of all prior
496 native-lane tests or a replacement for their original source receipts.

- Identity/units/actual expiry binding; complete request/spec/policy equality;
  gross cash versus net NAV; finite initial debt and credit; prefix-frozen bands.
- Future-row mutations leave the earlier view/decision/policy unchanged;
  consumed prefix row hashes affect identity. Read-only nested source/view data
  and fresh per-run mutable policy state are checked.
- Received actual quantities control hedge/unwind. Unknown/noninteger balances,
  wrong-side positions, missed action clocks and unintended overrides fail.
- Pending cancellation cannot release funds early; acquired inventory exits are
  lot-floored after preserving opening holdings. Dust, debt and residuals stay.
- Independent exact-rational linear PnL/basis/reversal/multiplier/rounding,
  signed claim/partial payment, far survival and shared net-capital goldens.
- Two hand packet round-trips preserve signed position lots/basis, counts above
  2^53, seven wallet columns, invalid masks, request bytes and immutable history.
  These literal sentinels **are not** actual financial or native packets.
- Fail-sticky pure boundary, grant/roster/one-thread/resource/source/custody
  checks and unchanged cleanup-writer behavior.

Full current receipt directory:
`.maturin/q121-16-4/attempt-001/stage3-pure/commands/`.
`tests-02` and `preflight-02` are the current same-source authorities.
Their source-pins digest is
`799a93b8ca82447bd84bd10d0e28c6656c4285c99ce6a8e68a224e4cf4da0f38`.

| Full intent | Request bytes | Conditional snapshots | Conditional history cells |
|---|---:|---:|---:|
| Calendar/base | 9,304 | 4,101 | 20,505 |
| Calendar/adverse | 9,017 | 4,101 | 20,505 |
| Shared/base | 110,560 | 10,005 | 70,035 |
| Shared/adverse | 110,565 | 10,005 | 70,035 |

All four request/spec/policy blobs and two hand packets pass terminal cold
readback. Capacity bounds are conditional on the registered event caps, not
proof that native clocks/capture complete. Actual-output qualification remains.

The independent review caught `PackagePlan`'s default client locus in the first
draft. It was made explicitly native and asserted, with new same-source tests
and preflight. Original `tests-01/preflight-01` receipts are retained, not edited
or used as current qualification. This correction used **zero** native sessions.

The 781 previously qualified core/Rust files remain unchanged; five generated
egg-info files are pinned separately, not runtime qualification. Exact wheel
SHA256 remains `0554d6dedfcd4238155fb5ffe5103e792b3b9c816947b08561bf95ed4bbc244c`.
Previous complete, stopped and reconciled financial receipts remain untouched.

## Resources And Cleanup

All four guarded test/preflight invocations plus cleanup/readback cost
**24.944617 seconds /600** through readback, including the superseded first
pair. Final docs/metadata time is charged separately in its create-only receipt.
Peak sampled tree RSS151,293,952bytes (144.29MiB), peak scratch425,984bytes.
No speedup/financial runtime claim is made from pure test timings.

[Host cleanup receipt](../../maintenance/Q121_16_4_STAGE3_PURE_CLEANUP.md):
174PIDs/4,357protected files, zero busy/mismatch, only registered inactive test
scratch removed; observed available-space increase815,104bytes.
Readback checked171PIDs/4,359pins; retained90,456,064bytes (86.27MiB) below128MiB,
scratch0, free13,836,513,280bytes before final documentation receipt writes.
No environment, market data, source, artifact or historical evidence removed.

## Limits And Next Approval

Calendar is not hold-through-expiry settlement qualification: historical
publication/payment clocks and three quarterly cycles are still missing.
Synthetic lifecycle arithmetic cannot fill that evidence gap. Sparse calendar
observations may have intermediate stale-mark invalid masks; no fabricated
continuous NAV or continuous maintenance-coverage claim is made.
Shared composition is gross-cross/net inventory, not isolated accounts or
independent hedge sleeves. No edge, long activity or venue-calibration claim.

The next recommended step remains **inside Q121-16.4**: separately approve
actual-output oracle/writer/cold-consumer preparation and exact-wheel restore,
then at most8financial pilots (2families xbase/adverse xfamily/generic) only
after all preparation/source/resource gates pass. Suggested ceiling: 1worker/
thread, RSS2GiB, scratch64MiB, entire-phase retained128MiB, incremental forecast
32MiB, disk5GiB+512MiB, RAM512MiB,120seconds/run and1200seconds aggregate
including failures/preparation/cleanup. Forecast must be checked against actual
output schemas before launch. No retry, build, network, optimizer, CI or release.
This is a **proposal, not a financial grant**. Q121-16.5/16.6 still wait.
