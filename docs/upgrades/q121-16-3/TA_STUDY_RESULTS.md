# Q121-16.3 Completed Public TA Studies

Status: COMPLETED_TA_SCOPE_REUSED / LOCAL_PHASE_SCOPE_COMPLETE.
This report reads sealed study outputs; it does not run another optimizer,
financial account, model fit or uncertainty estimator. The accompanying
[readback summary](ta_study_readback.json) records the exact retained bindings.
See the [approved protocol](public_study_protocol.md),
[public recipe](P_TA_RECIPE.md) and
[current admission report](FINAL_STUDY_ADMISSION_REPORT.md).

## What Was Executed

P-TA is the public lagged-channel/ATR bracket strategy, not a private alpha.
ETHUSDT 1h uses the admitted 2020--April 2024 tape. Mode 4 has 28 monthly
OOS folds, rolling 730D IS, 128 attempts/fold and legacy TPE seed 731.
Native means the existing robust anchor selection, not a different execution
backend: both native and active Ridge V1 use the same pools and original Rust
intrabar account. Lambda 10, minimum 12 matured origins and predicted-Q floor
-0.10 are unchanged. No early stopping, retuning or duplicate optimizer pass.

Capital is 20,000 USD, fixed entry allocation 2,000, leverage 1, one-way fee
0.0004, slippage zero and funding off. Existing conservative OHLC bracket
semantics apply. There is no final forced flatten. These are modeled execution
assumptions, not exchange-calibrated fills or an assertion of live alpha edge.

| Study | Attempt dispositions | Extra post-search rows | Wrapper / study body | Receipt |
|---|---|---:|---|---|
| TA Mode 4 | 3,584 = 1,959 COMPLETE + 1,625 PRUNED; exactly 128 in each of 28 folds | 0 | 494.47 / 490.28 s | PASS |
| TA Mode 5 | 256 = 77 COMPLETE + 179 PRUNED | 9, retained separately | 39.38 / 35.24 s | PASS |

PRUNED attempts remain part of the budget; neither attempt count nor archived
row count is a unique-candidate count. The earlier failed queue's one attempted
price prune and 6.56 seconds remain separate, not hidden in these receipts.
TA Mode 5 is the registered legacy/global representative with meta off, not a
new diagnostics-first financial Mode 5 certificate.

## Mode 4: Fold Decisions Before Aggregate Equity

For the same four observed operands:

```text
R = (IS_anchor - OOS_anchor) - (IS_selected - OOS_selected)
Q = OOS_selected - OOS_anchor
R = (IS_anchor - IS_selected) + Q
```

Positive R denotes less measured decay; positive Q denotes a better forward
Sharpe on the declared diagnostic account. Neither requires OOS to exceed IS.
These are Sharpe differences, not cash returns or continuous-account returns.

| Matched cohort | All 28 origins | 15 model-ready origins, folds 13--27 |
|---|---:|---:|
| Changed effective candidate | 15 | 15 |
| Q helps / harms / ties | 7 / 8 / 13 | 7 / 8 / 0 |
| R positive / negative / zero | 8 / 7 / 13 | 8 / 7 / 0 |
| Mean R | -0.227175 | -0.424060 |
| Mean IS contribution | +0.485476 | +0.906222 |
| Mean Q | -0.712651 | -1.330282 |
| Median R | 0 | +0.038442 |
| Median Q | 0 | -0.786719 |
| Native positive forward Sharpe | 10/28 | 6/15 |
| Active positive forward Sharpe | 10/28 | 6/15 |

The 15 learned paired valid/active origins span 425 days; every actual fit has
at least 12 matured origins. Folds 0--12 retain native fallback, including
fold 12 with only 11 available matured origins. Thus the declared support
gate is met descriptively; calendar folds alone were not counted as fits.

In this fixture, active meta does not improve mean fold Q or mean fold decay.
The positive IS contribution does not offset the negative mean Q. A positive
median R with a negative mean R also exposes harmful tail decisions. Eight of
15 accepted changed decisions have realized Q below -0.10: the predicted-Q
guard is a prediction filter, not a realized-outcome guarantee. These outcomes
do not establish that meta lacks value for other strategies or regimes.

The existing report retains per-fold operands, parameter IDs, model/snapshot
IDs, prediction errors, activity and witnessed candidate headroom. That
headroom only covers the acquired fixed panel; it is not a full-pool oracle.
The unchanged shared report has no supplied per-fold net cash-return or closed
action ledger, so those entries remain unavailable, not zero or inferred wins.

## Original Continuous Accounts

The following are original engine account summaries, read alongside the fold
report rather than stitched from independently capitalized diagnostic paths.
All three retain 37,968 hourly observations from 2020-01-01 01:00 UTC through
2024-05-01 00:00 UTC. Mode 4 starts deployment in 2022; preceding account
observations are flat preload. Consequently these full-result Sharpe values
include that retained calendar and must not be confused with mean fold Sharpe
or a newly recomputed OOS-only annualized statistic.

| Original account | Native Mode 4 | Active Mode 4 | Legacy Mode 5 |
|---|---:|---:|---:|
| Final equity, USD | 18,986.234578 | 19,202.496122 | 24,359.035734 |
| Total return | -5.068827% | -3.987519% | +21.795179% |
| Full-result period Sharpe | -0.371659 | -0.289335 | +0.796103 |
| Max drawdown | 8.674970% | 7.633573% | 4.569587% |
| Actual fill records | 677 | 631 | 807 |
| One-way fees, USD | 541.531371 | 505.040815 | 645.923286 |
| Funding, USD | 0 | 0 | 0 |
| Terminal contracts | -0.656568641 | -0.656568641 | -0.656568641 |
| Liquidated | No | No | No |

Active ends 216.261544 USD above native and pays 36.490556 USD less in fees.
This is not an attribution claiming fees caused the entire difference. The
account improvement and worse average diagnostic Q are not contradictory:
one measures a carried account path; the other equally weights Sharpe
differences of reset monthly counterfactual accounts. Neither substitutes for
the other. No endpoint exposes these fill records as closed-action wins; empty
retained order/trade collections are not proof of zero closed campaigns.

Legacy Mode 5 selects trial 108, candidate
`fab08b1dd7177878beb7d214a19f2f7c51ac96cbb48e77bee0f7551693ee465f`:
`channel_bars=156`, `stop_atr_mult=2.25`. Its retained selection metadata says
`full_robust`, medoid, DBSCAN cluster size 6, top trials 8. The reported selected
objective is 0.7961030733. This is full-sample calibration, not an annual-floor
selector, independent OOS or evidence that Mode 5 beats causal Mode 4.

## Accounting, Clock And Custody Checks

- The study receipts pass original final-result versus replay parity and
  minimal/score versus audit equality on equity, returns, accepted positions,
  fees, funding, margin, initial capital and liquidation fields. The native
  anchor has its own score/audit replay. This is original-engine replay, not
  a newly invented independent TA accounting simulator.
- Readback checks all 28 recorded cutoff/seal/first-action clocks, current
  outcome availability, IS input frontiers, previous-origin maturity counts
  and fitted-model readiness. No violation is found. Maximum retained
  `R - IS_contribution - Q` residual is 8.881784197001252e-16. This readback is
  not a new future-mutation run or complete training-input audit; the named
  bounded native mutation witnesses retain that separate scope.
- All 82 Mode 4 and 17 Mode 5 final archive chunks match compressed SHA-256,
  original canonical byte count/SHA-256 and exact member inventory. Final
  manifests, not pre-report embedded manifests, give 9,902 and 654 rows. These
  rows include evidence and analysis, not extra optimizer attempts.
- At the original TA readback, all 1,648 source-pin members matched that
  qualification snapshot. The later approved undefined-OOS correction is
  separately qualified in the [current phase report](phase_report.md); old TA
  receipts are not reissued as new-source studies. This report changes no
  original receipt or artifact. Exact native005 remains bound to the study.

Study tree peak RSS is 1,551,716,352 bytes for Mode 4 and 490,143,744 for Mode 5;
child high-water RSS is respectively 1,570,344,960 and 493,117,440. These are
resource observations, not matched-backend speedups. Readback creates no
financial account, staging environment or disposable build/cache tree.

## Disposition And Limits

Carry Mode4andMode5, their independent wallet/fill/funding/NAV audit, combined
phase synthesis and terminal host cleanup now pass the declared local gates;
see [Carry results](CARRY_STUDY_RESULTS.md) and [phase disposition](phase_report.md).
This does not expand the original TA study or its historical source claim. The
unregistered uncertainty estimator remains
`NOT_ESTIMATED_NO_REGISTERED_CI_PROTOCOL`; no significance/superiority claim
is made. The approved gate does not require positive economics. Later phases,
CI, push and publication remain unstarted/unauthorized.
