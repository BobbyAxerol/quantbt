# Q121-07: Local Risk And Liquidity Qualification

Status: **SOURCE_READY_FIXED_SNAPSHOT_RISK_LOCALLY_QUALIFIED**.
The approved Q121-07 gate is closed within its fixed-snapshot scope. Actual matching,
liquidation and financing execution remain in08/11/12. This is not venue-exact
portfolio margin, installed-package qualification or public promotion.

## Source And Authority

- Baseline: `f636efa`; implementation branch `feat/v1.2.1-economics-apf`.
- Current financial/FFI implementation checkpoint: `bde1a56`.
- Core/native metadata remain 1.2.0/0.4.3; approved future pair 1.2.1/0.4.4 is not
  bumped or published here. `FINANCIAL_RISK_SCHEMA_VERSION=1` is checked explicitly.
- Exact local candidate wheel SHA-256:
  `40bd00866f8f30358fea6692689fba0b0afeb33a2bb242481d14e6625a9c38b0`.
- Extension SHA-256:
  `f111e4757ff762b79fe9e61b5d6005dd35f628915f2ef60039fb3394d162abe0`.
- Final Rust build/test manifest:
  `35b5ae72e5d26c7f2758e8f078bfbaabca23e63523ee710f79815fab1a6c22b4`.
- Final Python/native/tests/tools manifest:
  `2865f409c10bce7ea6c91d91044509d7b6af4c73daeafe717361cb9f1905ed89`.

Risk reads `FinancialAccountV1`; preview forks that authority and applies the
same exact financial operations and fee currencies. It never maintains a second
cash book. Product delta/gamma reuse the Q121-06 whole-value chain rule, scoped to the
physical account. A pending hedge never changes actual holdings or actual delta.

The actual public route is the existing
`QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1")`
with `simulate(financial_request=request)`. One typed request crosses into Rust;
Python adapts results and renders explanations without replaying finance.

## Planned And Actual Scope

| Work Package | Qualified Local Behavior | Boundary |
|---|---|---|
| W01 | Exact actual state, independent completion subsets, projected/adverse views, fee-aware preview and physical resource ownership | Up to8 supplied packets/256 subsets; actual order execution remains downstream |
| W02 | Gross proxy, joint scenario model, native marginal/whole-balance tiers, effective/known/age checks | Unqualified venue-exact profiles explicitly unavailable; no isolated/hedge-inventory claim |
| W03 | Joint mark/FX/collateral loss, per-account IM/MM/floors/addons, scoped factors and full recomputation | Supplied models, not historical wick liquidation or Rust-owned option pricing |
| W04 | Payable/recall timing, no duplicate liability or reserve debit, bounded authoritative credit and local currency shortfall | Conversion/repayment is not executed by the planner |
| W05 | Capacity/retry/priority/fee-aware bounded actions, exact previews, restriction/cancellation intentions, stalled/negative-equity outcomes | No autonomous hedge optimizer, matching, insurance or ADL |
| W06 | Independent Fraction/Decimal public controls, current-source06 derivative witnesses, structural cache/full-recompute equality | No private venue call, historical rule certificate or empirical calibration |

Profiles and policy were frozen before financial test outcomes in
[ADR007](../../adr/ADR-Q121-007-risk-liquidity-and-planning.md).
Known compatibility/data limitations are explicit in the
[scope matrix](certification_scope_matrix.json) and
[coverage matrix](acceptance_coverage_matrix.json); downstream integration rows
are not relabeled full-chain PASS.

## Tests And First Divergences

| Suite | Actual Result |
|---|---:|
| Final financial/risk/carry/product Python suite |565 passed,0 skipped |
| Of that suite, new risk Python cases |202 cases, including public guards/oracles; not202 independent market experiments |
| Affected public/contract/options/WFO regression |1,307 passed;3 known inherited tests explicitly deselected |
| Seven native Rust crates |282 passed,0 ignored |
| Serial-owner supervision controls |15 passed, including nonleader-thread child tracking |
| Architecture ownership/import gate |PASS, no size threshold raised |

The tests include negative, unavailable, infeasible and malformed requests, not
only successful profiles. Numeric analytics retain abs 1e-8 + rel 1e-12; counts,
IDs, masks, timestamps and capacities are exact. Existing06 FD tolerances remain.

Three failed command receipts are retained: the initial cache fixture had a
liquidity horizon behind its advanced clock; the first public suite exposed two
runtime gaps and four inconsistent fixtures; independent review then reproduced
two further runtime boundaries. No receipt was edited into PASS. Final source
and artifact reruns cover all corrections:

1. A commitment cannot charge one physical account while filling another.
2. New borrowing cannot repair cash by creating a new initial-collateral deficit.
3. A fee-only rebate cannot be ranked as a zero-capacity hedge.
4. A zero-cash-PnL fill cannot release another account's auxiliary reservation;
   the shared financial authority rejects the invalid binding atomically.

The fixture corrections use the declared nonnegative premium-price domain,
consistent economic/available timestamps, explicit rejection of unknown future
obligations and aligned horizons. No estimator, risk threshold or tolerance was
relaxed. [Independent review](independent_review.json) and its
[red-to-green reconciliation](independent_review_reconciliation.json) remain separate.

## Numerical Evidence

| Control | Expected And Observed |
|---|---|
| Same-account +1/-1, common100->80 path | Price loss0; not a zero-cost or margin-free certificate |
| Same positions, basis shock80/100 | Loss20; declared profile IM32/MM21 |
| Joint mark/FX/collateral shock | NAV200->135, collateral160->45; NAV loss65, collateral loss115; IM138/MM115 |
| Assets/debt/claims with50% positive-asset factor | NAV75; collateral -35, or -20 with eligible locked assets; liabilities remain weight1 |
| Actual+2 and pending -1 | Actual delta2/gross200; projected delta1/gross100; charges removed only in completed projection |
| Partial-hedge residual timeline | Absolute residual integral27 BASE*seconds;18 seconds above0.1; unknown intervals separate |
| Foreign reservation on zero-cash fill | `InvalidReservation`; other account's reserve retained; no partial financial commit |

These are public synthetic conformance controls, not independent historical
observations or profitability evidence. See
[expected calculations](margin_breakdown_fixtures/expected.json),
[actual snapshots](margin_breakdown_fixtures/public-snapshot.json),
[risk-view tests](actual_vs_projected_risk_tests.json) and
[residual contract](residual_tolerance_profile.json).

## Output And Cost

Read-only actual-unit SoA values have per-cell validity. Strict-JSON explanations
include actual/projected/adverse snapshots, positions, native currency exposure,
factor bands, scenario losses, liquidity horizons, action feasibility, fees and
rejection reasons. Detached `risk_configuration` captures profile/tier/rate
definitions and action priority/capacity, so ranking is inspectable. Root financial
valuation collateral and risk-profile eligible collateral retain distinct labels.

Fresh public snapshots, three warmups and20 measured repeats per cell:

| Input | Retention | p50 ms | p95 ms |
|---|---|---:|---:|
| Stable |score|0.126639|0.163157|
| Stable |compact|0.127343|0.216296|
| Stable |audit|0.120896|0.154479|
| Churned marks/FX |score|0.125721|0.182542|
| Churned marks/FX |compact|0.129796|0.202845|
| Churned marks/FX |audit|0.222641|0.249920|

Runs include request lowering/native execution/result adaptation; imports and
fixture creation are excluded. One-shot cold reports measured 0.095-0.225 ms.
The process high-water RSS was211,611,648bytes, including imported libraries.
This tiny fresh-request benchmark is not a persistent-cache, WFO, old/new speedup
or venue throughput certificate. Cache correctness is tested; copying full
structural snapshots/history still has optimization headroom. All retention
profiles preserve the same financial and risk results.

## Resources And Handoff

Only one OS-locked build/test owner ran at a time. One numeric thread was used;
final build aggregate sampled peak RSS837,300,224bytes and scratch peak
858,357,760bytes remained below2GiB/4GiB. The earlier observer missed compiler
children spawned by nonleader tasks; those old samples are not resource
certificates. The corrected observer and final reruns are documented in
[telemetry reconciliation](resource_telemetry_reconciliation.json).

Cleanup inspected148 host PIDs and893 protected hashes, found no busy owners or
changed protected file, and recovered802,238,464bytes from exact registered
scratch. Free disk after cleanup:16,032,440,320bytes. Retained lane evidence was
6,642,477bytes at reconciliation, including all three exact wheels and failures.
Cleaned candidate imports require fresh extraction before reuse. Source, primary
environment, offline dependencies, private evidence and unrelated services remain.
[Cleanup receipt](../../maintenance/Q121_07_CLEANUP.md).

No new in-scope correctness defect remains known. Not closed here:

- Actual liquidation/borrow/conversion/matching integration in08/11/12 and
  endpoint/WFO integration in15.
- Historical venue PM, isolated/hedge inventory and observed calibration.
- The inherited historical QMS source-certificate test and two legacy optional
  Nautilus surrogate validators. They remain non-PASS, not hidden skips.
- Q121-03 generic/static performance NOT_MET, owner-deferred, remains unchanged.
- Installed/remote/public certification and publication in16.

Q121-08 is already owner-approved in the sequential overnight package and starts
only after this closeout. No push, CI, merge, tag, version bump or publication ran.
Full machine-readable evidence: [phase report](phase-report.json).
