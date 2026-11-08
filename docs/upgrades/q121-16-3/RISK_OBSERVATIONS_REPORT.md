# Committed Order-Risk Observations: Local Proof

Status: **APPROVED_INTEGRATION_LOCAL_PASS / LONG_QUEUE_NOT_ADMITTED**.
Only the bounded Q121-16.3 amendment is closed here, not the parent phase,
long-study empirical support, installed release or public qualification.
Implementation commit: `f41347d`. Follow the
[registration](risk_observation_registration.md),
[public contract](order_risk_observations_contract.md) and
[unchanged study protocol](public_study_protocol.md).

## Implementation And Compatibility

`OrderRiskObservationPlan()` explicitly selects schema 1 source
`committed_carry_prices_v1`. One typed opening event enables the existing native
order owner to project committed source prices at admission/fill preflight.
There is no new account, risk formula, scheduler, Python per-price refresh,
per-bar FFI call or execution replay. `None` keeps fixed-frame legacy behavior.

Source economic/available clocks and revisions remain intact. Per-slot age is
the minimum of the initial risk-price policy and committed source limit. Missing
prices/policies remain missing. Margin/collateral/profile rules and their clocks
are not refreshed from display/NAV configuration. Different numeraires and the
registered advanced combinations fail explicitly; product-managed raw marks
cannot bypass expiry masking. Old native readers reject the new capability.

The sample now has explicit recipe/provider/strategy version
`q121-public-carry-committed-risk-v3`. Old fixed-risk labels/model history are
not silently reused. Nominal WFO identity binds the option and age budgets but
excludes future dated prices; exact request witnesses retain those prices.
No Ridge, sampler, range, fee, sizing or scientific gate changed.

## Verification

All evidence paths below are relative to `.maturin/q121-16-3/attempt-001`.

| Receipt | Result And Scope |
|---|---|
| `risk-observations-rust-01` | 388 engine unit tests PASS; 3.47s tests, 45.25s command including compilation. Includes six new committed-price/rule/rollback/checkpoint controls. |
| `risk-observations-contracts-01` | 20 pure contract/identity/candidate-lineage tests PASS. |
| `risk-observations-native-build-01` | Offline non-profiling candidate 005 build PASS, 243.75s; current Rust source binding. Primary environment unchanged. |
| `risk-observations-candidate-01` | Exact wheel/member/source-bound extraction PASS. |
| `risk-observations-native-python-01` | 44 focused native/public sample tests PASS at that source. |
| `risk-observations-public-regression-01` | 1,299 tests PASS at the earlier test-suite source; not the terminal count. |
| `risk-observations-fx-oracle-02` | 158 FX/independent-oracle/strict transport tests PASS. |
| `risk-observations-calendar-01` | Calendar-only planning regression PASS; no finance/optimizer. |
| `risk-observations-real-fixed-02` | All six registered real controls and the independent original-fill oracle PASS, 58.76s total command. |
| `risk-observations-public-regression-02` | Final 1,389 Python tests PASS / 42.18s pytest; financial WFO, carry, packages, orders, strict transport, observations and source tooling. |
| `risk-observations-architecture-01` | Architecture PASS on the same final source pins, no threshold change. |

These are overlapping test scopes, not additive unique-test totals. Native and
Python counts remain separate. The final source pin is
`cfddfce393d378c365079365177da2f6d3cc176b677e12cb2163d05f1f823857`.

Witnesses explicitly cover:

- Same candidate/fill/margin rule, committed mark 150 versus 50: a feasible
  increase passes versus a zero-equity increase rejects. This is actual price
  sensitivity, not merely suppressing a stale error.
- Economic versus available clock; source age cannot extend initial policy;
  future/stale/missing mark or FX cannot fund new exposure. Missing initial
  price policy is not inferred from a later source fact.
- Stale/future rules do not become fresh when prices update; risk/reporting
  numeraires and unsupported schemas/combinations reject before execution.
- A fresh accepted order cannot fill later against stale risk inputs. A real
  committed refresh permits reassessment; default fixed-frame behavior still
  rejects the same late order even if NAV received the new price.
- Failed observation rollback leaves frame/account/order state unchanged;
  native checkpoints continue identically without cross-run mutable state.
  Existing public financial reset/checkpoint restrictions remain unchanged.
- Future price-suffix mutation preserves earlier actual policy accounting,
  with a sensitive later-outcome control; this is not a new full mature-meta
  economic study or whole-WFO checkpoint certificate.
- Original 8-hour public profile handles actual full/partial exits and missing-
  quote residual retries. Score/compact/audit preserve the same accounting.

## Fixed Real-Data Controls

Source is the already admitted ETHUSDT spot/perp/funding pack. No data is
downloaded and TA accounts are not rerun. The shared original 28-fold calendar
is checked against its retained work witness. The first IS spans opening
2020-01-02 00:00 UTC to closing 2022-01-01 00:00 UTC, with actions permitted
after the declared hourly boundary. Full development covers 1,582 daily samples
through 2024-05-01 00:00 UTC. These are fixed diagnostic accounts, not optimized
parameter winners, independent OOS or six new optimizer studies.

| Window | Lookback / Threshold Bps | Fills | Daily Samples | Terminal NAV | Raw Sharpe | Seconds |
|---|---|---:|---:|---:|---:|---:|
| First IS | 3 / 0 | 54 | 730 | 24,071.72465237 | 9.1622 | 5.772 |
| First IS | 30 / 1 | 22 | 730 | 23,789.23109536 | 8.8096 | 5.276 |
| First IS | 60 / 2 | 20 | 730 | 23,045.62929296 | 8.1799 | 4.710 |
| Late IS, fold 27 | 3 / 0 | 190 | 730 | 20,295.32603082 | 5.3019 | 5.954 |
| Full development | 3 / 0 | 270 | 1,582 | 24,407.40189526 | 6.3150 | 23.417 |
| First IS, audit | 3 / 0 | 54 | 730 | 24,071.72465237 | 9.1622 | 6.416 |

The previous full-development zero-fill result is retained as an old-profile
limitation, not relabeled as a valid economic baseline. Similarly, compare
neither runtimes nor final equities as if the old stale/reject policy executed
the same strategy. High Sharpe here does not certify a tradable venue edge:
execution/liquidity, zero slippage, fees, availability and risk rules retain the
declared hybrid/model assumptions. No meta efficacy or decay claim is made.

### Independent Actual-Fill Reconciliation

The new cold oracle consumes original native fill reports and original decimal
source prices/rates, not requested orders or terminal NAV as its expected value.
It verifies quote fees, pre-boundary actual-lot funding and realized linear PnL
against native integer counts; independently reconstructed daily wallets,
positions and source-price NAV match all 730 samples. Maximum absolute NAV error
is `1.0913936421275139e-11`, within the preregistered `1e-8` quote bound.
Integer cash/fee/funding/realized counts match exactly; no tolerance was loosened.

| Whole Account Component | Quote Units |
|---|---:|
| Opening NAV | 20,000.00000000 |
| Funding | +4,115.62165094 |
| Quote fees | -53.91306857 |
| Net non-funding price/basis PnL, before fees | +10.01607000 |
| Terminal NAV | 24,071.72465237 |

Perpetual realized PnL alone is -13,434.74737000; that is one leg, not total
strategy PnL, and is offset by spot economics. Terminal inventory is still
0.606 ETH spot and -606 perpetual lots, basis 3,293.72. No implicit terminal
flatten, debt deletion or fabricated balancing cashflow is used. The oracle is
bounded to this ordinary linear-carry recipe, not debt/transfers/corrections or
venue liquidation. The exact first-IS score/audit NAV path hashes match.

## Retained Failures And Limits

`risk-observations-fx-oracle-01` remains FAIL_RETAINED: the missing-spot fixture
incorrectly supplied a complete-source request to the oracle, shifting source
event IDs. Correcting that fixture's source alignment yields successor-02 PASS;
there is no fee/rate/tolerance or native accounting change.

`risk-observations-real-fixed-01` remains FAIL_RETAINED before financial
execution: its calendar-only callback was not a financial undefined-IS scorer.
Successor-02 reuses the already-qualified shared calendar planner and checks its
exact retained work identity. No optimizer was invoked in either attempt.

Peak real-control owned RSS is 593,440,768 bytes (about 566 MiB); the largest
owned RSS in this round is about 1.24 GB during Rust unit compilation, below
2 GiB. One build/test/financial owner and one numeric thread were used. This is
not a full-WFO memory residency certificate or a performance-only speedup claim.

The risk-source integration blocker is closed within its registered boundary.
Long queue admission remains **NOT_ADMITTED**: complete output writer/storage
and command-time budgets are not sealed. The earlier 98.17 MiB planning model
is historical and incomplete, not a newly measured archive or current cap
approval. Corrected IS/full controls cannot substitute for unmeasured corrected
forward/model/export costs. No automatic larger timeout, output dropping or
uncertified full-WFO resume is introduced. Parent mature/real study, later
subphases, remote/public release and economic-superiority gates remain open.

## Cleanup

[Host-verified cleanup](../../maintenance/Q121_16_3_RISK_OBSERVATIONS_CLEANUP.md)
preserves exact old/new artifacts and every failed/passing receipt, removes only
registered inactive build/import/test/JIT scratch, and recovers 227,516,416 bytes
immediately. No environment, notebook or service is removed. Future native runs
must restore candidate 005 from its exact retained wheel before execution.
