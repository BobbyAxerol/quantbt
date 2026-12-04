# U07 Successor: One-Pilot Admission Preparation

11 November 2026, UTC. **PREPARED_METADATA_ONLY / EXECUTION_NOT_AUTHORIZED**.
The owner approves preparation for one U07 successor pilot on the exact retained
wheel. This document does not authorize implementation, tests, wheel extraction,
staging, import/handshake or a financial account. Still Q121-16.4, not16.5.

[Input qualification](U07_FEE_BASELINE_SUCCESSOR_REPORT.md),
[metadata readback](u07_successor_pilot_admission_metadata.json),
[native qualification](U04_CARRY_PRICE_FEE_NATIVE_REPORT.md),
[U07 equations](SUPPLEMENT_CONTRACTS.md#u07---independent-admission-reservations-and-profile-changes),
[cleanup inventory](../../maintenance/Q121_16_4_U07_PILOT_ADMISSION_CLEANUP.md).
Detailed guide: [risk](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-07)
and [order lifecycle](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-08).
The guide requires actual admission, reservation and committed-event traces;
terminal NAV alone is not sufficient.

## Fixed Input And Authority

Exactly one proposed new account: `U07-main-cancel-remainder`, the successor of
original manifest number28. Public route remains
`QuantBTEndpoint.event_driven(input_mode="orders", backend="rust",
profile="audit", accounting_backend="native_currency_v1")`, followed by one
`simulate(financial_request=envelope)` call. No alternate endpoint or fallback.
This is a tiny synthetic modeled-law control, not a real-market alpha study.

| Binding | SHA256 |
|---|---|
| Successor manifest |`bea380c999654c808638e668cd3da0f85a9f33029f4900858e92bbbcb3b3ec39`|
| Successor request |`7bc2983007d200d7677c4b4904fc4ece830cff879fb9cbb3023aa68104158db3`|
| Unchanged expected JSON |`580bbe10d80cf3adf69ef8708b0e2b8bf17bae7275054d6cdbf6551106c38b9c`|
| Pure source entry |`11ca75226e3764c9cae6cddb0feae0c26efd5e631680fd2fd0d9d5dfb25190fc`|

Successor manifest lives under
`.maturin/q121-16-4/attempt-001/u07-fee-baseline-successor-02/commands/seal/sealed/`.
Expected data stays in the original preparation blob store; no copied/recomputed
expectations. Rebuild the typed successor through `tools.q121_runtime.u07164`,
validate, then compare canonical bytes to the seal. Serialized custody is not a
new public JSON decoder. Key alone cannot identify an account: bind manifest,
request, expectation, source entry, wheel and execution intent together.

Only the approved input delta exists: explicit fee1/lot revision1 effective0 /
available0, followed by unchanged fee2/lot revision2 effective/available6.
Money quantum0.01, lot/multiplier1, opening cash2500counts, mark/fill100,
initial IM/MM0.1/0.05, revised IM0.12. Risk/price/source clocks and comparisons
remain unchanged. The delayed-availability fork and other twelve U07 successors
are not in the financial roster.

Original U07 failure is spent and stays INCOMPLETE/NAVnull. Do not retry its old
request, relabel its receipt, or restore its spent slot. Do not rerun U04/U05/U06.
Current original pilot-intent count is62; one successor session can raise it to
at most63 only after separate execution approval. The other29original cases,
D01/D02, phase closure and16.5remain separate decisions.

## Independent Expected Traces, Not New Observations

All times below are existing integer fixture clocks. Event time does not by
itself imply commitment: preserve opportunity, generated match and actual
posting order, including pre-commit snapshots at the same timestamp.

| Frontier | Required decision/state |
|---|---|
|0|Flat, cash2500counts, explicit fee revision1 already eligible.|
|1, W BUY2|Projected NAV23/IM20/MM10 admits W; available2300/reserved200counts.|
|2, real X package BUY1|Joint completion NAV22/IM30/MM15, IM deficit8: reject X; W stays working.|
|3, W TOTAL3 amend|Reject amendment; preserve W revision1/total2 and reserve200counts.|
|5, actual one-lot fill|Long1 at100; fee100counts once; available2300/reserved100counts; NAV24/IM10/MM5.|
|6, fee/risk revision|Fee2 and IM0.12 become eligible; no fee paid solely for activation. Actual NAV24/IM12/MM5.|
|7, remaining opportunity|Prospective completion NAV22/IM24/MM10 has deficit2; cancel remainder before fill.|
|8, closing|Long1, available2400/reserved0/paidfee100counts, NAV24, actual IM12/MM5, actual IM/MM deficit0; no second fill.|

The historical expected JSON's `im_deficit="2"` is the **prospective rejected
completion deficit**, not an actual terminal deficit. Actual equity remains24,
not prospective22. Neither value has been newly observed in this preparation.
Check pending-order completion subsets, rejects/amend rollback, fee-reservation
release, actual versus projected risk, source revisions and full history.
Counts/lots/IDs/clocks compare exactly; retain absolute1e-8/relative1e-12 floating
risk tolerance. No oracle fitting, new expected values or tolerance widening.

## Exact Existing Artifact

Attempt root: `.maturin/q121-16-4/attempt-001/`.

```text
wheel: native-wheel-carry-price-fee/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl
wheel SHA256: b9615a853a8345dc1ce0794e1a940658942fb6af46303a00e01782198b19ae0b
extension SHA256: 196a2ebe2f9a4919bc8f2dbf5c6797c71435971c4142dca8efbc211e95d62626
candidate SHA256: d900900bb7635bb5ae916e0ca5ee94206a098cc2e323131058f019c90cd005b1
build receipt SHA256: 5fa16fe36071b49dcabd714aa3275ba361433d8dcfc93849421fb77239fa85b4
Rust pins SHA256: 0491f258e38afee2647ee4d7ddb20ba37547f9edc2e712fc4d6ec711847cfd9b
```

Metadata verifies build-completion output seal,303Rust inputs, archive CRC and
all six RECORD members: five hashed payloads plus the unhashed RECORD self-entry.
Wheel bytes2400429; uncompressed payload5849173bytes. No member was extracted.
Local source-core1.2.1/native0.4.4, CPython3.12/Linux, API0.4/core ABI0.5 is the
proposed pair. This is not a new loaded handshake, clean installed-core proof,
CPython/manylinux matrix, public-PyPI proof or release certificate.

## Proposed Gated Execution Package

**Requires separate owner approval. No successor execution harness is qualified
or launched by this preparation.** Historical `pilot164/successor.py` still binds
the old manifest, four-key identity roster, spent three-call context and old
expectations. The pure `u07164_qualify.py` exposes no financial execution role.
Neither may be invoked unchanged as a U07 successor runner.

1. Implement a focused explicit one-case context, reusing the shared public
   worker, complete packet writer, cold oracle, owner lock and monitored guards.
   Prospective lane `u07-fee-baseline-native-01`; no legacy roster default.
   Use a historical pin base plus additive overlay, not cloned account tapes.
   Pin exactly reviewed harness/test deltas; financial/Rust source drift blocks.
2. Run contract-only pure gates. Reject original/wrong request, changed expected
   blob, stale source/entry, wrong wheel/output seal, unsupported capabilities,
   old-context/case substitution, second/duplicate/uncertain intent and truncated
   packets. Fake test intents inside registered scratch must not count as real
   financial work. Validate the full graph forecast, scheduler/commit clocks and
   fail-stop behavior before any native staging. Read old306PASS as historical
   input proof; it does not certify the not-yet-written one-case harness.
3. Only after current child and monitoring-parent pure gates PASS, restore exact
   RECORD-verified members into fresh registered scratch. Do not install into
   site-packages or reuse cleaned staging. Run at most one zero-account probe:
   actual source-core and extension paths/hashes, versions/API/ABI, then all seven
   capabilities from the selected envelope. No installed-wheel fallback.
4. Only after all gates PASS, write one create-only intent before the single
   public simulate call. Persist the complete success or partial result before
   any oracle/rendering; preserve masks, clocks, source IDs, raw statuses, errors,
   risk projections, fills/reports and postings. A failed/uncertain call stays
   spent. Any new failure stops the package; no automatic retry or oracle edit.
5. Cold-audit the saved result independently. If it passes, join it with the
   already saved qualified U04/U05/U06 packets, keeping each original request,
   source entry and store binding. This is four saved accounts, not four new
   calls. Keep the old failed U07 packet separate. Final synthesis cannot turn
   unrelated targets or the whole phase into PASS. Always complete cleanup.

## Proposed Limits, Forecast And Cleanup

These are proposed limits, not authority granted by this document.

| Resource/work | Proposed ceiling |
|---|---|
|Financial sessions|One new selected U07 successor only; no retry; total pilot intents<=63.|
|Native probe|At most one, zero account calls.|
|Concurrency|One worker, one numeric thread.|
|Time|120seconds/command; at most600additional seconds including preparation, failures and cleanup, and still<=1200cumulative.|
|RSS / available RAM|Owned process-tree RSS<=2GiB; available RAM>=512MiB.|
|Scratch|<=64MiB, only `scratch/u07-fee-baseline-native-01` under the attempt root.|
|New retained / whole phase|<=2MiB /<=128MiB unique-inode allocated regular files, excluding registered scratch.|
|Disk / inodes|>=5GiB reserve plus64MiB forecast;>=10000free inodes before and during execution.|

Carry forward214.025973472charged seconds from the previous continuation,
plus this admission's measured metadata work and any later work. Earlier Rust
build/qualification costs remain in their separate ledgers; nothing is reset.
The safety cap is not an ETA or speedup claim.

Old fixed-graph padded estimate is137snapshots, three commands including the
nonempty X package, two opportunities, no callback/retry/depth branch. Recompute
and qualify it for this exact successor before launch; it is not an observed
snapshot count or a universal bound. Forecast256KiB full packet plus512KiB
failure/closing metadata plus512KiB harness/test/source metadata =1.25MiB,
under the2MiB cap. Unexpected growth stops/re-admits, never truncates outputs.

Readback at2026-11-11T11:35:14UTC: free disk13028335616bytes,7736373248bytes
RAM available,6207045free inodes, phase retained120328192bytes. OneMiB current
admission metadata plus twoMiB future retained forecast fit within128MiB. Actual
future resources must be rechecked; neither snapshot nor forecast grants launch.

Current preparation creates only compact metadata and deletes nothing. Future
sole removable root is
`.maturin/q121-16-4/attempt-001/scratch/u07-fee-baseline-native-01`.
After execution, check real host PID/cwd/fd/maps ownership, inactive ignored
paths and protected source/artifact/packet hashes before removing scratch.
Retain emergency financial packets outside disposable cleanup until reconciled;
preserve all successes/FAILs/logs/JUnit/artifacts/data/envs. Report actual free
bytes; sandbox-only PID visibility cannot certify host cleanup.

## Preparation Exit And Remaining Gate

Current metadata readback verifies1262source pins,3283prior and3309current
historical files,13successor request/expectation refs,62intent hashes,303Rust
pins and exact wheel/build/RECORD. It reads the existing306-test receipt/JUnit
without rerun. Proposed execution/staging paths are absent. No financial or
source changes, native imports, tests, restores, builds, HTTP or optimizers.

Admission preparation is complete when this binding, numerical expectations,
gates, budgets, cleanup inventory and metadata receipt are recorded. The native
positive path remains NOT_RUN. Next approval can cover one gated package:
**one-case harness/pure qualification, then fresh staging/zero-account handshake,
then only if all PASS, one successor pilot and saved-packet synthesis/cleanup**.
No Rust/core/fee/risk-law change, U04-U06 rerun,16.5, CI/push/release is included.
