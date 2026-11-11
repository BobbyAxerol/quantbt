# U04 Risk Price Qualification Corrections

10 November 2026, UTC. Same-contract corrections under
[the qualification admission](U04_RISK_PRICE_NATIVE_ADMISSION.md).
No failed receipt is rewritten, no automatic retry or financial pilot occurs.

## Rust Engine Attempt 01

`risk-price-native/commands/rust-engine-01` compiles successfully, then records
431library tests PASS/9FAIL. Cargo stops before integration suites. Its
exit101/log/source/101.046425423seconds/RSS1,261,539,328bytes receipt remains
FAIL_RETAINED. No wheel was built from this outcome.

- Five direct-preview fixtures supplied cause77 without declaring it completed;
  canonical dependency checking correctly returned `unknown cause`. Fixtures
  now register the completed external decision before baseline capture. Real
  command-path tests retain scheduler dispatch; core dependency rules and
  accounting/IM expectations are unchanged.
- Four existing atomic-package oracles expose an overbroad guard: a configured
  fee-volume profile with every tier inheriting the binding was treated as
  dynamic override pricing. A focused fee-rule predicate now proves that all
  schedules/tiers have no overrides before allowing the existing constant-fee
  case. Actual override profiles remain explicitly unsupported for repricing.
  Original atomic cash/fee/volume/fault/checkpoint assertions are unchanged.

After source inspection, the named successor `rust-engine-02` is authorized
within the same budget and must run the complete engine suite, not just the
previously failed cases. This document does not presume its result.

## Native Domain Regression Attempt 01

The corrected engine/dependent Rust suites pass555+82cases. The exact new wheel
build, RECORD/source/origin/handshake and10new public cases pass, then broad
native regression stops at2,352PASS/1FAIL, without errors/skips. The failing
case is `test_w01_actual_spot_perp_cash_fees_funding_and_repayment[cash_positive-score]`:
actual quote cash100,590counts versus unchanged expected99,200counts. Raw
log/JUnit remain in `native-domain-regression-01`; no successor run is admitted.

Static source inspection identifies a real integration limitation, not a bad
expected cash value: the existing carry fixture submits SELL2linear contracts
with limit100/band1..200 and1%quote-notional fee. The new single-price guard
explicitly rejects positive price-dependent linear fees before hedge admission.
The new public unsupported-fixture confirms that reason on its own literal
control; the broad regression does not retain a complete account packet, so no
unexported fill count/report sequence is claimed for that failed invocation.

The fixture still has the same fee/risk/sizing/product/clocks. Changing its
band to a point, removing its fee/hedge or accepting100,590would hide a genuine
loss of the existing family capability. No such change is made. This requires
a separately reviewed completion-price/fee witness extension before another
Rust/native qualification round; do not relax the margin predicate or silently
replace this family oracle. Artifact identity PASS is not native qualification
PASS. Original pilot slots remain untouched and not re-admitted.

## Qualification Infrastructure Review

Read-only review found four harness weaknesses, not changes to financial math:
the build receipt did not seal output-wheel bytes at build completion; launch/
final-verifier exceptions could omit a terminal receipt; cleanup could delete
before all preflight checks and omit a partial-failure receipt; polling lacked
a final resource check. Source now seals new output bytes, requires that seal
for successor staging/consumption, finalizes launch/custody/resource failures,
and preflights cleanup with recorded attempted/removed paths on interruption.
Current28pure guard cases PASS, including output substitution, launch failure,
verifier exception, resource burst and cleanup preflight/partial-failure controls.
Earlier20/26case runs are retained and not counted as new independent coverage.

The wheel already built in this round has only its later staging hash, not an
end-of-build output seal. Its original receipt is **not backfilled**. Strict
successor verification therefore refuses it; cold custody may read it only via
an explicit non-promoting historical path. No extra build is run to obscure
that gap while family qualification is already FAIL. A future source repair
needs a fresh properly sealed build and full required qualification. Neither
artifact identity nor operational cleanup rehabilitates this candidate.
