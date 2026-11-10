# U04-U07 Native Pilot: Admission Failure And Cold Diagnosis

11 November 2026, Asia/Saigon. **STOPPED / FINANCIAL_ADMISSION_GATE_FAIL**.
Q121-16.4 remains OPEN; this is not whole-tuple/full-guide or release PASS.
[Machine result](u04_u07_native_result.json),
[approved scope](U04_U07_NATIVE_ADMISSION.md),
[probe successor approval](U04_U07_NATIVE_PROBE_SUCCESSOR.md),
[diagnosis and proposed contract](U04_RISK_PRICE_DIAGNOSIS_AND_DESIGN.md).

## What Actually Executed

| Item | Actual Result |
|---|---|
| Prepared immutable inventory |34 original requests/expectations unchanged. |
| Final current-source pure gate |177PASS,0failure/error/skip; five hand controls, cold transport and negative mutations. Not177 economic experiments. |
| Retained native wheel |0.4.4, SHA256 `7b0fc622079364bc9523fb3801eb3fa1d1352c1343afa817bc4c363ac7c1f19c`. Six RECORD members/298build Rust pins verified, two import members restored once. |
| Probe |First harness probe FAIL before handshake due installed-core import; one owner-approved replacement PASS with explicit candidate source path, loaded extension hash and all five request handshakes. |
| Native financial calls |**1/5**: U04-cash-19, once. No financial retry. Four other first-tranche cases held; other29not admitted. Total33/34NOT_RUN. |
| Native/account result |COMPLETE; NAV19, cash1900counts, no positions/fills/fees/reservations. Twelve history snapshots. |
| Actual order behavior |Accepted at1, Canceled at2 for initial deficit; **required Rejected at1**. Admission FAIL. |
| Cold readback |Independent12snapshot wallet/position/NAV/vintage arithmetic and terminal scenario risk reconcile; strict behavior gate still FAIL. |
| Production changes |No src/Rust/request/risk formula/tolerance/default/API changes. Research harness, tests, diagnosis/docs only. |

Actual route: `QuantBTEndpoint.event_driven(input_mode="orders", backend="rust",
profile="audit", accounting_backend="native_currency_v1").simulate(...)` with
the sealed typed envelope. No supplied fake fills or alternate simulator.
The four unrun routes/cases do not receive execution/accounting certification
from hand fixtures or the artifact capability descriptor.

## Financial Meaning And Failure

For a short premium option at mark10 and shocked mark30, loss20 implies
IM20/MM10 in the declared scenario approximation. Cash19 is insufficient for
the limit10 completion even though receiving premium10 increases wallet to29:
the short liability10 leaves NAV19, initial deficit1. Cash20 is the still-unrun
positive boundary. The observed cash19 account stays safe because the fill
check prevents execution; this does **not** fix wrong initial admission.

The source reuses SELL upper reservation price1000 as risk completion price.
That hypothetical premium gives NAV1009 and hides the limit-price deficit.
This is a source-directed explanation plus exact Fraction reproducer, not a
new measured internal native preview. Limit/bands/request/economic gate stay
unchanged. Wider SELL/fee/budget implications need targeted tests; this single
option case does not certify bugs or fixes for every endpoint.

One cold bug is separately fixed: a flat premium product's opening snapshot,
before product-definition commit, has FX but no managed mark. Later mark
witnesses retain exact source clocks/revision. Negative tests still reject a
missing post-definition mark, wrong money/masks/continuity, bad fill fees/time,
lost reserve, and Accepted-then-Canceled substituted for required rejection.
Parent causation edges are not exposed by these getters; no full causal DAG
certificate is inferred from same-time joins or guessed generated IDs.

## Evidence, Errors And Source Identity

Evidence root `.maturin/q121-16-4/attempt-001/u04-u07-native-01/`:

- `entry.json` and four additive source revisions; originals never overwritten.
- `commands/pure-01..05/{receipt.json,junit.xml}` retain all preliminary failures.
- `restore.json`, `identity.json`, `commands/{restore-01,probe-01,probe-02}`.
- `native-session-intents/01.json` precedes the only financial call.
- `commands/case-01/{binding.json,full-output.json,finance-committed.json,receipt.json}`.
- `blobs/` contains complete typed numeric arrays, masks, all public scalar/getter
  data, reasons, order/package/product/risk output, raw and adapted history and
  public metadata. No pickle/object-array transport or terminal-only substitute.
- `commands/cold-01/{cold-audits.json,receipt.json}` records diagnosis success
  **with financial gate failure**, not a recovered native PASS.

Initial pure harness failure: pytest parent scratch absent (131PASS/37errors).
Second: oracle confused U07 prospective deficit2 with actual terminal deficit0
(167PASS/1FAIL); correction preserves both comparisons. Then168PASS,172PASS
after core-origin guard, final177PASS. All853pytest executions are retained,
including repeats;177is the final suite, not an aggregate pass inflation.
First native case FAIL remains after cold schema repair because behavior truly
differs. No gate/tolerance/reason/time change turns it into PASS.

Candidate scope is **source-core plus exact staged native** on CPython3.12/Linux;
not an installed-core pair, remote matrix, new manylinux build or PyPI proof.
Prepared manifest SHA256 remains
`b5a7afc5acdb24d6726795cc2876542589b78cb97a0a4f49a55dd711ac8af6cd`.
Final cold-only entry SHA256:
`7bbcb79ac6c1b66d7b87760a321ccba5db9dc2f2cd661ee225c681f20d459f59`.
Its pinned original financial packet blocks accidental account reruns under
the cold successor. One implementation delegate was closed before
qualification; it ran no native call/test/build.

## Cost And Cleanup

Only native simulate call:0.016279076s on this tiny synthetic graph. Complete
case command including startup/persistence and failed oracle:2.057005082s.
Peak commandRSS212,428KiB (207.45MiB). Full financial blobs10,057encoded bytes.
These are observed costs, **not a representative benchmark or speedup claim**.

Measured worker commands total29.070696603s, entry1.303070699s,
cleanup2.209692770s plus30s conservative external read-only charge:
62.583460072s before final metadata/link verification, below1,200s. No build,
HTTP, optimizer, environment/service stop or private alpha is used.

[Host cleanup](../../maintenance/Q121_16_4_U04_U07_NATIVE_CLEANUP.md) checks156
hostPIDs,2,959historicalfiles,1,146current source pins and42current evidence
files, with zero busy owners/hash mismatches. Sole registered scratch root is
removed, including staged import/test fixtures; observed free delta9,052,160B.
All original FAILs, request/financial blobs, wheel, sources, private data and
environments remain. Scratch0; retained about0.9MiB incremental/123.5MiB whole
phase, below3/128MiB. Final resource readback remains in the machine receipt.

## Remaining Work And Next Approval

**U04-RISK-PRICE-01 stays OPEN:** approve the proposed internal separation of
fee reservation and adverse risk completion prices, then implement narrowly
scoped Rust/source tests. New test execution, native build/qualification and
fresh financial admission are subsequent separate approvals. No core fix is
silently included in this cold round. Original failed account stays a regression
witness and does not gain an extra financial slot.

Four first-tranche cases remain held. The other29native cases, U01-U03/U09/full
U10/U11, D01/D02 data/activity/lifecycle decisions and phase16.5 remain separate.
No old support shortfall or observed-profile blocker is cleared by this pilot.
No CI/push/merge/tag/release/publication or full-phase acceptance occurred.
