# U04 Risk Price Local Qualification: Candidate Held

11 November 2026, UTC. **RUST_TESTS_PASS / PUBLIC_BOUNDARY_PASS /
FAMILY_REGRESSION_FAIL_RETAINED / BUILD_OUTPUT_SEAL_NOT_CERTIFIED /
CANDIDATE_HELD / FOUR_PILOTS_HELD**. Still Q121-16.4, not16.5.
[Admission](U04_RISK_PRICE_NATIVE_ADMISSION.md),
[preserved source receipt](U04_RISK_PRICE_SOURCE_REPORT.md) and
[corrections/failures](U04_RISK_PRICE_NATIVE_CORRECTIONS.md).

## Decision

**Do not promote or use this candidate for pilots.** The U04 adverse-price
boundary works on literal source/public fixtures, but the guard also removes
an existing fee-bearing carry hedge. Full native qualification therefore FAILS.
The later harness repair additionally requires an end-of-build wheel seal that
this first build did not record. Neither limitation is hidden behind successful
Rust tests, staging hashes, cold custody or cleanup.

## Actual Gates

Evidence root: `.maturin/q121-16-4/attempt-001/risk-price-native/commands/`.

| Gate | Outcome | Named Receipt |
|---|---|---|
| Initial engine attempt |431PASS/9FAIL; integration not reached; preserved|`rust-engine-01`|
| Corrected engine, library/integration |555PASS, including19new source functions|`rust-engine-02`|
| Six dependent Rust crates |82PASS|`rust-dependents-01`|
| Current pure owner/custody/cleanup controls |28PASS; earlier20/26runs retained, not extra coverage|`owner-contracts-03`|
| Offline locked non-profiling native build |Exit0,260.914614seconds; output seal absent|`native-build-01`|
| Wheel RECORD/hash and staged members |6members verified, no site-packages replacement|`stage-candidate-01`|
| Loaded source core/native origin/API/ABI |PASS for the actual staged bytes|`native-identity-01`|
| New public risk-price witnesses |10PASS/12synthetic account invocations|`native-risk-price-01`|
| Broad account/carry/product/risk/order/liquidity/algorithm/package/family/funding regression |**2,352PASS/1FAIL**, stopped at first failure; remainder NOT_RUN|`native-domain-regression-01`|
| Existing architecture boundary |PASS|`architecture-01`|
| Cold reconciliation |PASS_CUSTODY_OF_FAILED_QUALIFICATION, not native PASS|`cold-qualification-02`|

No failed/ignored/skipped cases in the successful Rust/current pure/public
suites. The failed broad run has one failure, no errors/skips. Initial failures
are not converted to PASS or omitted from costs. Test counts are not independent
economic experiments; repeated executions are not summed as new coverage.
Four existing Rust dead-code warnings in shared integration helpers remain
visible, not suppressed or called warning-free.

The first Rust failures were diagnosed narrowly: five direct previews lacked a
registered external cause; four atomic tests hit a guard that wrongly treated
all binding-inheriting fee tiers as dynamic overrides. Source/test corrections
preserve dependency authority, exact atomic cash/fee/fault/checkpoint oracles
and the margin predicate. Every original failure receipt is retained.

## U04 And Fee Controls That Actually Passed

- SELL1premium, limit10/band1..1000: cash19rejects at1before commitment;
  cash20admits at1. Zero fills/fees/reserves/account postings in both controls.
- Joint pending SELLs: cash39rejects the second commitment, cash40admits it;
  no optimistic upper1000proceeds and no account mutation.
- Rejected TOTAL1to2amend leaves revision1/working1and the same5native-count
  third-currency fee reserve; the accepted financial state is unchanged.
- Premium1%quote fee: completion10uses0.10, actual fill12posts0.12once.
  Cash31.98/short1at12/NAV21.98/IM20/MM10 reconcile; no synthetic double fee.
- Four unsupported profiles reject explicitly with no financial posting:
  price-dependent third-currency fees, positive linear notional fees, market
  SELL without lower bound and variable quote-budget SELL.

Fixtures are synthetic, cent quanta/unit FX/collateral, mark10/shock30 and
zero latencies. They are not the saved34pilot requests, observed venue data,
through-expiry or a restoration of the spent old cash19slot.

## Real Compatibility Blocker

Failing test:
`tests/families_q12112/test_funding_calendar.py::test_w01_actual_spot_perp_cash_fees_funding_and_repayment[cash_positive-score]`.
Actual quote cash **100,590counts**; unchanged oracle **99,200counts**.
This is a13.90currency-unit difference, not a tolerance issue.

The source fixture requests spot2/short linear2, limit100/band1..200,1%quote
fees and later exits at105. The new single-price linear-fee guard rejects the
hedge. Static configuration is not price-independent charging: a higher price
can improve UPL while reducing native cash available for fees. The original
fixture does not declare a singleton execution domain.

Independent spot-only arithmetic is
`100000 -20000 -200 +21000 -210 =100590`. This matches the observed cash and
supports the guard/hedge explanation; it is not evidence of ledger drift.
The failed invocation exports only its assertion/log/JUnit here, not a full
packet, so no unmeasured fill count or report sequence is claimed for it.

Changing the fee, band, strategy, expected cash or ignoring this test would
hide lost existing capability. None was done. A bounded price/fee-completion
extension with its own proof and unchanged canonical accounting/predicate is
needed before requalification. Universal two-endpoint/nonlinear claims are
not justified. This remains an open integration gap, not full-guide PASS.

## Artifact And Lineage Limits

Local CPython3.12/Linux native0.4.4, API0.4/core ABI0.5; source core1.2.1.
301Rust input pins match the successful corrected engine/dependent/build runs.

```text
wheel: native-wheel-risk-price/quantbt_native-0.4.4-cp312-cp312-manylinux_2_34_x86_64.whl
wheel SHA256: 74a8643bb806cb0405e0da034ed361ea50048f74247b9f55c4682ce174883022
extension SHA256: 31839d6ae420a00808bef0d79267a297aa1aa8627be5544607ef3f68e599a3e0
Rust pins SHA256: d9069589112b1da8a2d1786c1940a7b3ac5a0ee985ce999806f7b70ae3c969f6
```

Paths are under the attempt root. The wheel was hashed at staging, not sealed
inside the build-completion receipt. That provenance gap is **NOT_CERTIFIED**.
The harness now seals and requires output bytes, records launch/custody/exit-
resource failures, and preflights/finalizes cleanup.28pure controls pass.
No old receipt is backfilled, no extra build is spent to mask this gap, and
strict new consumption refuses this unsealed held candidate. Cold preservation
uses an explicit non-promoting historical path. A source fix will require a
fresh properly sealed build anyway. No installed-core, manylinux matrix,
public consumer, PyPI or release qualification is claimed.

## Resources And Cleanup

Before operational cleanup,14immutable command receipts charge537.236526seconds,
including both failed attempts; observed owned peak RSS1,263,554,560bytes and
scratch1,951,039,488bytes stay within2GiB/4GiB. These are qualification costs,
not matched performance benchmarks or total conversational elapsed time.
Cleanup and the separate final metadata charge are additive. Earlier grants
remain visible; old pilot/session counters are not reset.

Operational cleanup PASS checks158host PIDs/8,958protected files,0busy owners
and0hash mismatches. Only the three registered inactive roots were removed;
observed free-byte increase1,949,536,256(~1.82GiB), with13,170,892,800bytes free
afterward. Retained130,506,752bytes remains under128MiB. Artifacts/logs/JUnit/
failures/data/envs/services are preserved; staging is now absent and cannot be
implicitly reused. The [cleanup report](../../maintenance/Q121_16_4_U04_RISK_PRICE_NATIVE_CLEANUP.md)
has exact custody/removal details. Commands+cleanup charge543.328684seconds;
separate final metadata charge30seconds gives573.328684/1800. No speedup claim.
[Machine disposition](u04_risk_price_native_result.json) remains FAIL_RETAINED;
operational PASS does not repair family compatibility or output-seal lineage.

## Next Decision, Still Q121-16.4

Request approval for a focused source-only design/implementation to support the
existing fee-bearing carry completion contract with justified price/fee
witnesses. Preserve99,200oracle, fees, clocks, sizing, canonical preview and
margin predicate; do not claim arbitrary two-endpoint support. Rust execution,
fresh sealed artifact qualification and original financial pilots follow their
separate admissions. Four unspent/29unadmitted cases remain held; old58intents
and all failed evidence stay. No16.5/CI/push/release.
