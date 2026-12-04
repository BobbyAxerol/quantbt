# U04 Carry Price/Fee Local Native Qualification

11 November 2026, Asia/Saigon. **PASS_LOCAL_SCOPE / OUTPUT_SEAL_VERIFIED /
HOST_CLEANUP_PASS / FOUR_ORIGINAL_PILOTS_HELD**. Still Q121-16.4, not16.5.
[Admission](U04_CARRY_PRICE_FEE_NATIVE_ADMISSION.md),
[source contract](U04_CARRY_PRICE_FEE_WITNESS_DESIGN.md),
[historical source-only receipt](U04_CARRY_PRICE_FEE_SOURCE_REPORT.md),
[current machine disposition](u04_carry_price_fee_native_result.json).

## Decision And Scope

The existing fixed-lot/static quote-fee/Gross/unit-collateral carry regression
is restored on a freshly built, source-bound local candidate. The unchanged
cash99,200oracle and the adverse premium SELL boundaries both pass. The new
wheel is sealed at build completion, then verified through RECORD and actual
loaded extension identity. This closes the two specific blockers of
[the previous failed qualification](U04_RISK_PRICE_NATIVE_REPORT.md), not all
economic/data/lifecycle acceptance work in Q121-16.4.

No production Rust, account ledger, margin predicate/tolerance, fees, sizing,
funding, clocks, public endpoints or financial test oracle changed during this
qualification. All seven source and eight unchanged-authority pins match
`4402965`'s source receipt. Only qualification context/storage/audit tooling and
pure tool tests were added. Old failed/unsealed wheel/receipts remain historical;
they are neither backfilled nor promoted by the new result.

## Executed Gates

Evidence root: `.maturin/q121-16-4/attempt-001/carry-price-fee-native/`.

| Gate | Actual Result | Immutable Command |
|---|---|---|
| Pure owner/output-seal/context/storage |38PASS|`owner-contracts-01`|
| Historical pin storage reconciliation |117paths protected,90relinks; no byte/mode change|`storage-01`|
| Offline locked engine Rust |564PASS including9new functions/505tick-inventory combinations|`rust-engine-01`|
| Six dependent Rust crates |82PASS|`rust-dependents-01`|
| Offline locked non-profiling native release |PASS,221.217327seconds; output wheel sealed|`native-build-01`|
| RECORD/source/staging |6members verified; no site-packages mutation|`stage-candidate-01`|
| Actual loaded extension/core/version/API/ABI |PASS|`native-identity-01`|
| Public price/fee boundary controls |12PASS/14synthetic account invocations|`native-risk-price-01`|
| Focused carry/funding/financing/calendar |42PASS|`native-carry-regression-01`|
| Broad financial domain suite |2586PASS|`native-domain-regression-01`|
| Module architecture/import ownership |PASS|`architecture-01`|
| Cold source/artifact/test/counter readback |PASS_LOCAL_SCOPE|`cold-qualification-01`|

All12guarded commands PASS without retry. Successful Rust suites have0failed/
ignored; pytest suites have0failed/error/skipped. Existing test-helper dead-code
warnings remain visible. Counts are not independent economic experiments:
42focused carry cases also occur in the2586broad suite and are not summed as
extra coverage. The12public cases are deliberately excluded from that broad
invocation. New tooling has10pure tests within the38, not38+10.

The broad suite covers account/carry/product/risk/order/liquidity/algorithm/
package/family/funding-clock tests, not every test in the repository or a new
long-horizon/observed-market campaign. No speed, profitability or venue-fidelity
claim follows from these qualification timings/counts.

## Exact Monetary Outcomes

- Existing cash-positive spot2/short-perp2 round trip: cash99,200counts and
  NAV992.0, four actual fills and flat terminal inventory in `score/compact/audit`.
  Audit additionally checks fees `[200,200,210,210]` and actual short2 funding
  receipt+20counts. The old100,590spot-only regression is not the new outcome.
- Financed positive/negative funding retain cash98,800/98,760counts; zero-
  funding basis retains99,180. Debt survives flat inventory until actual
  repayment; paid/accrued/intermediate controls retain their literal balances.
- Premium SELL1limit10/band1..1000: cash19rejects before commitment, cash20
  admits. Joint pending premium39/40 and rejected TOTAL amend/reserve continuity
  pass without optimistic upper-price proceeds.
- Linear fee projection: public cash19.99rejects the combined risk/fee boundary;
  cash20allows actual fill12. Actual quote cash19.88/entry basis12/NAV21.88 and
  fee0.12once match. The conservative fee10bound is never a posted fee.
- Unsupported Scenario/variable-lot/third-currency fee cases remain explicit;
  actual-fill rechecks and the fixed-sequence/partition limits in the design
  are not replaced by a universal endpoint or eventual-completion promise.

These are executed synthetic assertions. The saved original U04 pilot remains
FAIL_RETAINED and was not rerun; passing a different public control does not
restore its spent slot or certify the33unexecuted original cases.

## Artifact And Source Identity

Local CPython3.12/Linux core1.2.1/native0.4.4, API0.4/core ABI0.5;303Rustpins.

```text
wheel: native-wheel-carry-price-fee/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl
wheel SHA256: b9615a853a8345dc1ce0794e1a940658942fb6af46303a00e01782198b19ae0b
extension SHA256: 196a2ebe2f9a4919bc8f2dbf5c6797c71435971c4142dca8efbc211e95d62626
Rust pins SHA256: 0491f258e38afee2647ee4d7ddb20ba37547f9edc2e712fc4d6ec711847cfd9b
```

Paths are under the attempt root. Cold readback requires the new output seal;
it cannot exempt it using the historical failed-qualification path. Independent
final comparison matches every command's current source set:1247affected,
307Rust-scope (303Rust plus runner/context/admission),288owner pins. Original
eight financial packet pins,2,959historical files and original pilot counter
remain unchanged. This is not a clean installed-core, manylinux fleet/CPython
matrix, public-PyPI consumer, release or full-guide certificate.

## Work, Storage And Cleanup

Commands cost402.866123seconds; cleanup6.735287seconds plus30seconds explicit
metadata charge gives439.601410/1800seconds. Earlier573.328684seconds/failures
stay in their original grant; none is erased or called new coverage. These are
guarded qualification costs, not total conversation wall time or a benchmark.
Owned peak RSS1,234,001,920bytes and scratch1,951,571,968bytes remain under
2GiB/4GiB. No dependency download, environment/service change or optimizer.

Lossless historical source-pin hardlinks reclaim17,997,824allocated bytes,
with117paths/hashes/modes preserved. Separately, host cleanup checks148PIDs/
9,044protected files,0busy/mismatch and removes onlythree registered inactive
scratch roots; observed free-byte increase1,950,552,064. Retained117,161,984bytes
at cleanup remains under128MiB. Wheels/logs/JUnit/failures/data/envs stay.
[Cleanup receipt](../../maintenance/Q121_16_4_U04_CARRY_PRICE_FEE_NATIVE_CLEANUP.md)
separates resource PASS from native/domain acceptance.

## Next Decision

Request preparation/admission for the four original U04-U07 cases still held,
using the exact new wheel in fresh staging with handshake. No build is needed
unless approved Rust changes; cleaned staging cannot be silently reused.
Other29cases/D01-D02/whole-phase disposition remain separate gates. No original
pilot, market optimizer, HTTP, CI/push/release,16.5or full-phase acceptance was
launched or inferred by this grant.
