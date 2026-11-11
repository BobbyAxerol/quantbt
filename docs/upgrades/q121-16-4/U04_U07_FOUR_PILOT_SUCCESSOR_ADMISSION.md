# U04-U07 Four-Pilot Successor Admission Preparation

11 November 2026, UTC. **PREPARED_METADATA_ONLY / EXECUTION_NOT_AUTHORIZED**.
The owner approved preparing admission for the four unexecuted first-tranche
pilots on the exact newly qualified wheel. This is not approval to restore,
import, probe or run that wheel, nor to start Q121-16.5. No production code,
request, expected outcome, accounting convention or tolerance is changed.

[Current metadata receipt](u04_u07_four_pilot_admission_metadata.json),
[new native qualification](U04_CARRY_PRICE_FEE_NATIVE_REPORT.md),
[original request preparation](U04_U07_PREPARATION_REPORT.md),
[original failed pilot](U04_U07_NATIVE_REPORT.md),
[supplement contracts](SUPPLEMENT_CONTRACTS.md),
[cleanup inventory](../../maintenance/Q121_16_4_U04_U07_FOUR_PILOT_ADMISSION_CLEANUP.md).
Authoritative guide: [Q121-04 account](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-04),
[Q121-05 carry](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-05),
[Q121-06 products](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-06),
[Q121-07 risk](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-07),
section20.8 T58/T64 and section20.9 output/ownership requirements.

## Fixed Roster And Independent Expected Outcomes

Reuse manifest cases **2,5,10,28**, in that order, one fresh account call each.
These are bounded modeled-law controls, not observed-market alpha campaigns.
All values below are expectations, **not newly executed results**. Money
quantum is0.01; counts and currency amounts are deliberately distinguished.

| Case | Public Route | Required Outcome And Boundary |
|---|---|---|
|2 `U04-cash-20`|`event_driven(input_mode="orders")`|Premium SELL1 at1, actual opportunity at2, as_of3: admit/fill once, cash3000counts, short1, option liability10, NAV20, IM20/MM10, no paid fee/remainder reserve.|
|5 `U05-partial-one-lot`|`event_driven(input_mode="orders")`|Shock available5/received8; recovery BUY2 gets only1lot at10. At as_of10: short1, available650/reserved25/principal200counts, actual fee25counts, NAV4.75, IM5/MM4, deficits0.25/0.|
|10 `U06-quota-grace-daily`|`fill_replay`|Principal10000/free quota2000counts, absolute grace2days, rate0.01/day. Accruals0/0/80counts through day3, available15000/principal10000/interest80counts; debt remains outstanding.|
|28 `U07-main-cancel-remainder`|`event_driven(input_mode="orders")`|Reject real X package and TOTAL3 amend while W works; actual W partial1, fee100counts. Fee/risk activation leads to remainder cancellation before second fill. At as_of8: long1, available2400/reserved0counts, NAV24, actual IM12/MM5.|

For U05, the two mark/risk events at20 remain in the unchanged request as
future sidecars; the NAV-0.25/deficits7.75/6.25 later-mark fork is not this
case's terminal expectation. Do not erase the residual order, reserve or debt.
For U06, carry accounting uses its admitted economic/available clocks; client
receipt is separately +7ns on the three accruals. This is not permission for a
client decision before receipt. No observation plan was requested: retain full
carry/financial outputs, but do not invent NAV history or daily observations.
For U07, prospective rejected-completion NAV22/IM24/deficit2 is not actual
terminal NAV24/IM12/deficit0. The fee-only fork that fills2lots is excluded.

Case1 `U04-cash-19` remains **FAIL_RETAINED / SPENT**, with its original
Accepted@1/Canceled@2 trace preserved. Neither the new public boundary test
nor these four pilots reruns/promotes that original receipt. Other29manifest
cases are outside this proposal. Currently33of34 original cases are NOT_RUN.

## Immutable Inputs And New Artifact Binding

Attempt root: `.maturin/q121-16-4/attempt-001/`.
Original manifest: `u04-u07-preparation-01/commands/seal-01/case-manifest.json`.

```text
manifest SHA256 b5a7afc5acdb24d6726795cc2876542589b78cb97a0a4f49a55dd711ac8af6cd
wheel native-wheel-carry-price-fee/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl
wheel SHA256 b9615a853a8345dc1ce0794e1a940658942fb6af46303a00e01782198b19ae0b
extension SHA256 196a2ebe2f9a4919bc8f2dbf5c6797c71435971c4142dca8efbc211e95d62626
candidate native-candidate-carry-price-fee.json
candidate SHA256 d900900bb7635bb5ae916e0ca5ee94206a098cc2e323131058f019c90cd005b1
build receipt carry-price-fee-native/commands/native-build-01/receipt.json
build receipt SHA256 5fa16fe36071b49dcabd714aa3275ba361433d8dcfc93849421fb77239fa85b4
Rust pins SHA256 0491f258e38afee2647ee4d7ddb20ba37547f9edc2e712fc4d6ec711847cfd9b
```

Local pair: source core1.2.1/native0.4.4, CPython3.12/Linux, API0.4/ABI0.5.
The original manifest's artifact member still describes the historical wheel;
**do not edit it**. A future successor entry must explicitly bind the same
request/expectation blobs to the new candidate, build output seal and current
source pins. The filename/version alone is not an artifact identity. Neither
wheel's local qualification is a clean installed-core, manylinux fleet or
release certificate.

| Case | Request Raw SHA256 | Expected Raw SHA256 |
|---|---|---|
|2|`a2535d88b206c311d2c33f6cd0cf83d56244c1ed1657e09ecd8c4f33b26082bf`|`b56504de06d1654fb172bd73a83f74c84a20698294a3ffd11fa9a892ced01d6f`|
|5|`d14bb906f244f45e294961443486684da43d4afc40064589252dc0dc4766dd91`|`9defd6858d5741d3abd2937e9a53edd36192dbf34797428d87d84b28a21d3318`|
|10|`59e42de7d052fcdb6bc1a0dacbb2223e78af18d766e4d8ef038f1799d310009e`|`7348e4ab93a6f05591a1aadc814bb8123fbb8156c2b3e53d3a3f9927e20ec8af`|
|28|`d97f80134439c4a456c67726a17ca532680fedcb0deac2be8371f87369540a9f`|`580bbe10d80cf3adf69ef8708b0e2b8bf17bae7275054d6cdbf6551106c38b9c`|

## Read-Only Preparation Checks Performed

Stdlib metadata verification, without QuantBT/native import or extraction:

- All34request and34expectation references match encoded/raw hashes and byte
  lengths;64unique gzip blobs and42current builder/contract pins reconcile.
- New wheel SHA matches its successful end-of-build output seal. RECORD
  covers6members:5hashed payloads plus the standard unhashed RECORD self-entry;
  both candidate-selected member hashes match, including the extension.
- All303Rust inputs match; all1247affected/307Rust-scope/288owner source pins
  from the new qualification remain current. These overlapping sets are not
  summed as distinct source files or tests.
- All2959historical files and8original financial packet pins match;58original
  financial intent files remain. The prospective successor lane is absent.

An initial read-only verifier incorrectly required6hashed RECORD entries; it
stopped before completion. The verifier was corrected to the actual standard
5payloads+1self-entry. No wheel/source/request was repaired or reexecuted;
the metadata receipt retains this distinction. These checks are custody, not
new accounting tests or a runtime handshake.

## Required Successor Preparation Before Any Pilot

The historical `tools/q121_runtime/pilot164` owner/worker/artifact/forecast
modules bind the old wheel, five-case roster and spent/cold-only entry. They
must **not** be launched unchanged. No successor code has been implemented or
qualified by this admission-preparation grant. The following work is proposed
for the separately approved, gated successor package:

1. Create an explicit isolated context for prospective lane
   `u04-u07-native-02`, with exactly four keys/order/call caps, the new artifact
   identity and current source pins. Preserve all old code contracts/receipts;
   no broad exception to source drift and no rewriting the original entry.
2. Reuse the existing public adapters, complete packet writer and independent
   cold oracle. Pure tests must reject old/wrong wheel, changed request or
   expectation, wrong core origin, unexpected source drift, case1/reordering/
   duplicate case or call5, malformed clocks, truncated output and schema loss.
   Test capability union, source invalidation, fail-sticky boundary and intent
   accounting without invoking a financial session.
3. Qualify the fixed-graph output forecast and full financial/carry/product/
   risk/order/history packet retention, including masks, errors, receipts,
   source revisions and future sidecars. Compare counts/lots/IDs/clocks exactly;
   floating risk projections retain absolute1e-8/relative1e-12 tolerances.
   No oracle adjustment based on a future pilot discrepancy.
4. Check fresh resources and custody, then restore only RECORD-verified
   candidate members into registered scratch, not site-packages. Perform at
   most one identity/capability probe with **zero account calls**, checking
   actual extension path/hash, source core origin/version/API/ABI and every
   case's required capability. No installed-wheel fallback.
5. Only after every preparation gate PASS and execution approval is recorded,
   write an intent before each of four public calls. Persist complete success
   or partial output before reduction/cold audit. Use a fresh account per case,
   never retry an uncertain/spent call. New failure stops the remaining queue;
   recover from a saved packet cold where possible, not by rerunning finance.

A runtime or oracle disagreement is a retained failure requiring diagnosis,
not permission to change core, prices, fees, margin gate, clocks, expected
numbers or tolerances. No further Rust build is planned for unchanged source.

## Proposed Budget And Full-Output Forecast

These are **proposed limits for the next grant**, not an execution grant now.

| Item | Proposed Limit |
|---|---|
|Native financial calls|4new maximum, cases2/5/10/28 once each; no automatic retry|
|Identity/capability probe|1maximum, zero account calls|
|Concurrency|1worker,1numeric thread|
|Time|120seconds/native case;1200seconds cumulative successor commands including preparation, failures, probe and cleanup|
|RSS / available RAM|2GiB maximum owned RSS / at least512MiB available|
|Scratch|64MiB maximum, only registered phase-root `scratch/u04-u07-native-02` child|
|Incremental retained / whole phase|3MiB maximum /128MiB unique-inode allocated bytes excluding registered phase-root scratch|
|Disk / inodes|At least5GiB reserve plus64MiB forecast, and10000free inodes before launch and while running|

The frozen graphs have padded snapshot estimates60/75/0/137 respectively;
the zero is U06's absent observation plan, not absent carry events. Commands
are1/1/0/3 and opportunities1/1/0/2. Forecast256KiB complete packet per case
plus512KiB closing/failure metadata =1.5MiB, leaving1.5MiB within the3MiB cap
for successor source pins, pure-test logs and binding metadata. This is a
fixed-graph estimate, not observed output size or a universal worst case.
Preparation must measure its actual footprint and stop/re-admit if that margin
is insufficient. Never truncate output or discard failures to fit.

Current readback: free disk13080047616bytes (~12.18GiB), RAM available7888277504
bytes (~7.35GiB),6207336free inodes; phase retained117166080bytes (~111.74MiB),
with3MiB forecast still below128MiB. This is a timestamped preparation snapshot,
not a guarantee that a future launch passes. Account hardlinked source pins
once by `(device,inode)` using the established shared resource convention;
do not reuse the old harness's path-counted accounting and call it equivalent.

Historical costs, failures and58intents stay in their original ledgers. A
future four-call grant would raise the original pilot-intent total to at most62;
it does not reset case1 or erase build/regression qualification costs. No ETA
or speedup claim follows from the1200second safety cap.

## Cleanup And Exit

This preparation creates no scratch/environment, restores no wheel and deletes
nothing. Preserve all artifacts, original blobs, outputs, logs and failures.
Future disposable inventory is only
`.maturin/q121-16-4/attempt-001/scratch/u04-u07-native-02`.
Its later cleanup requires actual host PID/cwd/fd/maps ownership checks,
inactive-root checks, protected hashes and before/after resource accounting;
do not substitute the sandbox PID view. No cache/data/service deletion scope.

Admission preparation is complete when the roster, exact artifact/input
binding, prospective gates, resource forecast, cleanup and current custody
checks are recorded. It does not mean the harness or four financial outcomes
are qualified. Request separate approval for successor code/pure gates,
exact-wheel staging/probe and **only after those PASS**, up to four pilots.
Q121-16.4 remains OPEN; the other29cases, D01/D02, whole-phase disposition,
Q121-16.5, network/build/optimizer, CI/push/release remain outside this grant.
