# Q121-16.5 - Expected-Unpriceable Cold And Source Pilot Report

## 1. Status And Scope

12 November 2026 UTC. **APPROVED_SCOPE_PASS; Q121-16.5 OPEN.**
[Registration](EXPECTED_UNPRICEABLE_COLD_REGISTRATION.md),
[machine facts](expected_unpriceable_cold_result.json),
[phase](../../../upgrade/implement.md#q121-16-5) and
[host cleanup](../../maintenance/Q121_16_5_EXPECTED_UNPRICEABLE_COLD_CLEANUP.md).
This closes the approved cold-status correction and five unused pilot slots,
not all observed-liquidity/parent/package/calibration acceptance.

## 2. Baseline And Candidate

Baseline `6eb61d6`; implementation `f99748c`, core1.2.1/native0.4.4,
API0.4/ABI0.5/FXschema1. Exact unchanged wheel SHA256
`e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa`.
Fresh staging, RECORD/source/origin/handshake PASS; no rebuild or site-packages
mutation. The unrelated owner edit in the plan remains unstaged.

## 3. Planned Versus Actual

| Work | Actual disposition |
|---|---|
| Narrow oracle | Explicit research opt-in; COMPLETE-only default retained |
| Independent valuation | Actual balances plus declared FX matched to committed trace; NAV/mask/status checked |
| Pure and architecture | 39 valuation +27 harness =66 PASS,0fail/skip; architecture0violations |
| Saved W0-BASE | Full accounting/source/depletion/NAV-status audit PASS,0new accounts |
| Remaining source slots | Five new single calls, complete output before assertions, all PASS |
| Original K01/K02 | Exact PASS witnesses reused; no rerun |
| Custody/resources | All guards PASS; original FAILs retained; host cleanup PASS |

## 4. Source And Authority

Public route is unchanged: `event_driven(input_mode="orders", profile="audit",
backend="rust", accounting_backend="native_currency_v1")` and its existing
financial envelope. Rust alone executes fills, fees, reservations and postings.
Changes are research harness/cold oracles and tests, not production accounting.
`limited165/valuation.py` owns the opt-in completion witness;
`cold.py` and `source_audit.py` still own independent money and source equations;
`native_case.audit_saved_case` runs the same checks for old/new packets.

## 5. Measurement And Clock Contract

UNPRICEABLE is a successful native execution with unavailable valuation,
not the failed-replay INCOMPLETE path. Before accepting it, the oracle checks
complete custody, no exception/capture error, no pending/outstanding work,
two-currency spot balances and numeraire FX. Each declared FX observation must
match a committed event ID/currency/economic/available trace; future clocks,
wrong currency, uncommitted observations or rejected carry work fail closed.

With held base and missing/stale FX: aggregate NAV must be null, account mask
false, native invalid buffer slot zero and issue/status consistent. The zero
slot is not a valuation of the holding. Zero base does not require base FX.
Valid FX uses independent terminal cash plus base times FX, unchanged tolerance.
That balance witness must also match report/posting-derived monetary totals.

## 6. Tests And First Divergence

66 primary tests/198 setup-call-teardown events PASS, no failure/skip. Tests
reject numeric NAV or valid masks when FX is missing, false UNPRICEABLE when
FX is valid or inventory zero, stale/future/mismatched FX, true INCOMPLETE,
exceptions/capture errors, pending obligations and money/fee/source corruption.
Harness tests cover recursive custody references, no reprepare/decode/rerun,
mandatory predecessor PASS, exact three old/five unused call slots and budgets.
Full JUnit remains retained; repeated report node IDs use a lossless index.

Saved W0-BASE retains manifest
`2b791061e6dcf9ade742a8fddaf54626cd5528a345d59ed0c12735b065adc9f6`.
Its original COMPLETE-only cold-guard FAIL remains FAIL_RETAINED. A new cold
receipt certifies the same financial output; no account was replayed and no
old receipt was promoted. No new first divergence occurred in this successor.

## 7. Financial And Source Results

Source cases use quote counts1e-12 USDT and base/lot1e-6 ETH. Amounts below
come from exact integer accounting, not inferred target sizes.

| Case | Fills | ETH acquired | Principal USDT | Fee USDT | Terminal valuation |
|---|---:|---:|---:|---:|---|
| W0-BASE, reused |3|0.351592|799.654863260000|0.319861945304|UNPRICEABLE; NAV null, missing ETH FX |
| W0-COMPETE |4|3.513518|7996.795426380000|3.198718170552|UNPRICEABLE; NAV null, missing ETH FX |
| W0-GAP |0|0|0|0|COMPLETE; NAV20000 |
| W1-BASE |2|0.128779|299.878187500000|0.119951275000|COMPLETE; NAV19999.19604361 |
| W1-COMPETE |2|1.225490|2850.465230200000|1.140186092080|COMPLETE; NAV19995.59388305792 |
| W1-GAP |0|0|0|0|COMPLETE; NAV20000 |

All six source scenarios PASS accounting/source joins:11actual fills, not24
fills from24registered probe slots. GAP has no manufactured orders or fills.
W0 competition independently sees capacity24808118 ->23930541 before its two
877577-lot fills at the same source/price; later capacity18738761 ->17859579
before two879182-lot fills. Shared depletion is checked, not replenished per order.

K01/K02 keep their synthetic unit goldens:5/4lots, principal500/400,
cash500/600, fees0, NAV1000. These four synthetic fill reports are not ETH-source
activity. Total8financial calls =3prior +5new,6COMPLETE +2UNPRICEABLE;
old FX qualification45/64attempts unchanged. Open inventory is retained, not
flattened. This is execution/accounting qualification, not alpha edge or PnL proof.

## 8. Performance And Resources

New measured commands219.719427s, including pure/cold29.426734s; native case
commands9.56-57.37s each including identity, reconstruction, capture and audit.
No matched baseline or speedup claim. Peak owned RSS475303936B (453.285MiB).
Source upper515.100676/600s and execution upper577.677243/2400s carry all old
costs, measured seal/cleanup and a30s final-custody allowance. No reset.
Source retained6262784/6291456B; final three execution lanes10432512/41943040B;
phase nonraw62406656/100663296B. This includes the4096B cleanup receipt written
after the cleanup-time resource snapshot. All output/header/array/emergency limits stayed.
No new checkpoint/source read, HTTP, optimizer or native build; retained input
blobs were restored and authenticated, not claimed to be free computation.

## 9. Compatibility And Usability

Only this admitted research lane opts into `expected_unpriceable_spot_v1`.
No public endpoint/signature/default, core accounting, risk predicate, fee,
margin, native schema or tolerance changed. Monetary and source component
receipts state their own scope; the composite report joins both with valuation.

## 10. Open Limits

Two180-second windows on one date do not meet six disjoint windows/three dates,
100tasks/30fills per claimed algorithm, or remaining direct parent/package
tuples. Archive row-order and modeled clocks are not venue sequence or received
message history. Fidelity stays synthetic with real public book provenance;
no queue/impact/latency calibration or universal full-output bound follows.
The six exact admitted domains fit; default unqualified requests remain HELD.

## 11. Next Evidence

Reconcile current source witnesses with parent/package coverage and calibration
identifiability before proposing only the missing evidence. That review needs
no new account. More financial execution/data acquisition or phase16.6 requires
its own approval; this report does not activate it or waive remaining guide gates.

## 12. Rollback And Cleanup

Remove research opt-in to restore the old COMPLETE-only rejection; never edit
raw packets or history. Host160PIDs/0busy,1251source pins/79current files pass
custody; only registered ignored inactive staging/pytest scratch was removed:
5931008allocatedB, observed free-space increase6189056B. Difference includes
concurrent filesystem activity, not a second saving. Scratch0;12,115,275,776B
free at exit. All FAILs/data/input blobs/wheel/environment preserved.

## 13. Artifact Index And Reproduction

Strict facts contain hashes, exact monetary counts, commands, per-case packet
manifest/result references, loaded identity, budgets and cleanup. Evidence root:
`.maturin/q121-16-5/attempt-001/actual-valuation-cold-01`.
Read existing receipts/packets for reproduction. Runner actions are create-only:
do not rerun this sealed lane or reconstruct recovery by seed. No CI/push/merge/
tag/publication occurred. Whole Q121-16.5 remains OPEN.
