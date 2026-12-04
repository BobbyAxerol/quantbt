# U04 Carry Price/Fee Offline Rust And Native Admission

11 November 2026, Asia/Saigon. **OWNER_APPROVED_EXECUTE_AFTER_GATES**.
Production source starts at local commit `4402965` and must match the seven
[source receipt](u04_carry_price_fee_source_result.json) pins, with all eight
authority/fixture pins unchanged. See [source report](U04_CARRY_PRICE_FEE_SOURCE_REPORT.md),
[design](U04_CARRY_PRICE_FEE_WITNESS_DESIGN.md),
[retained prior failure](U04_RISK_PRICE_NATIVE_REPORT.md) and
[phase guide](../../../upgrade/implement.md#q121-16-4).

## Ordered Gate

1. Pure owner/context/output-seal/storage tests, then offline locked engine
   tests (including nine new witness functions) and six dependent crates.
2. Fresh non-profiling offline locked release native0.4.4 build; seal the exact
   output wheel inside the build-completion receipt. Require unchanged Rust
   pins, wheel RECORD, version/API0.4/ABI0.5 and loaded staged extension hash.
3. Exact public synthetic risk-price/fee controls, then the unchanged existing
   carry funding/financing/retention controls, then broad account/carry/product/
   risk/order/liquidity/algorithm/package/family/funding-clock regression.
   Original carry oracle99,200 and all fees/bands/accounting/margin predicates
   stay. No original U04-U07 pilot, market study or optimizer is authorized.
4. Cold source/artifact/receipt reconciliation, static/privacy gates and
   host-verified cleanup. Preserve every failure. An explicit successor command
   after a diagnosed same-contract fixture/harness correction is not an
   automatic retry; no silent production/oracle/tolerance relaxation.

## Budget And Inventory

Reuse prior local limits: one worker/build/numeric thread, owned RSS<=2GiB,
scratch<=4GiB, command<=900seconds, this grant aggregate<=1800seconds including
failed attempts, preparation, metadata and cleanup; whole-phase retained<=128MiB.
Disk reserve>=5GiB; pre-build admission>=9GiB; available RAM>=512MiB and free
inodes>=10,000. Prior573.328684seconds and prior economic intents remain in
their historical ledger, not erased/reset by this new approval. No speed claim.

Initial free disk13,143,040,000bytes and RAM available7,884,648,448bytes suffice
for temporary build peak. Retained130,510,848bytes leaves only3,706,880bytes;
therefore preparation must first losslessly hardlink identical historical
source/rust-pin mappings, same bytes and file mode, before admitting the new
7MiB retained forecast (wheel<=3.5MiB, logs/JUnit<=1.5MiB, pins/cleanup<=2MiB).
Read-only inventory found at most18,833,408bytes duplicate JSON allocation;
actual source-pin-only reclaim must be measured. Do not delete/compress/alter
evidence to pass a guard. Every original path/hash remains; inode/mtime may
change. Check host owners first; retain exact relink plan/result and failures.
If remaining headroom is insufficient, stop rather than raise the cap.

Explicit context `Q121_RISK_PRICE_QUALIFICATION=carry-price-fee-v1` selects:

- retained lane `.maturin/q121-16-4/attempt-001/carry-price-fee-native/`;
- fresh wheel folder `native-wheel-carry-price-fee/` and candidate receipt
  `native-candidate-carry-price-fee.json` in that same attempt;
- scratch `.maturin/q121-16-4/attempt-001/scratch/carry-price-fee-cargo`,
  `carry-price-fee-import` and `carry-price-fee-pytest`.

All three scratch roots and new wheel/candidate paths must initially be absent.
The default historical context remains separate; unknown contexts reject and
children must explicitly retain the selected context after environment scrub.
No fallback to the old held/unsealed artifact or installed extension. Preserve
old manifests, log/JUnit bytes and artifact hashes; validate canonical source
and old financial packet/intents. Do not amend old receipts to make them green.

## Cleanup And Boundaries

Only the three registered ignored inactive scratch roots may be removed after
host PID/cwd/fd/maps and source/artifact/evidence checks. Keep dependency cache,
existing build trees, envs, all wheels/data/private alphas and old/new receipts.
Final resource/custody checks and a terminal cleanup receipt are mandatory even
on failure. New source makes previous artifact qualification historical.

Still Q121-16.4: no16.5, HTTP/dependency download, CI/push/merge/release/PyPI,
new market pilot or replay under an old spent slot. Four held/29unadmitted
original cases remain separately gated. Passing this local grant does not
close the whole phase or observed/lifecycle/economic support gaps.
