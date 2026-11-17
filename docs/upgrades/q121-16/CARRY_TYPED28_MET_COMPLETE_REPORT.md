# Carry - Complete Fold Metrics And Decision Value

17 November 2026 UTC. **Exact retained MET/reporting PASS in this scope;
Q121-16.7 and 16.8 remain OPEN.** This adds missing metrics to the
[previous typed28 snapshot](CARRY_TYPED28_REPORT.md), not a new optimizer,
financial replay or original public WFO return.
[Machine index](carry_typed28_met_complete_result.json).

## Evidence And What Changed

All 28 independent monthly forward folds now have exact native/applied
net return, daily-grid maximum drawdown and executed fill count, including
folds with undefined Sharpe. For the first 27 folds, 54 observation occurrences
join to 29 original accounts, complete prior native/history/score certificates
and their retained canonical MET declarations. This uses 415,952 compressed
and 3,504,811 raw supplement bytes plus 73,740 certificate bytes. Physical
native arrays were not read again; no financial metric was recalculated.

The final fold retains its previous qualified supplements. The canonical
typed reducer rebuilt and round-tripped the complete report. All decisions,
params, observations, R/Q operands, reviewed revision rights and separate
continuous-account reports are unchanged. Duplicate output references require
the same whole-observation digest; they are not treated as new financial runs.

Full [JSON](../../../upgrade/local/q121-16-7-owner-followup/upgrade/local/source-owner-proof/carry-typed28-met-report-01/report.json)
and [readable canonical report](../../../upgrade/local/q121-16-7-owner-followup/upgrade/local/source-owner-proof/carry-typed28-met-report-01/report.md)
are retained. The [paired descriptive supplement](../../../upgrade/local/q121-16-7-owner-followup/upgrade/local/source-owner-proof/carry-met-descriptive-01/result.json)
uses the existing equal-origin descriptive reducer, not a new estimator or gate.

## All 28 Independent Forward Folds

Returns and drawdowns below are in basis points of each diagnostic account,
not annualized and not a stitched or compounded deployment account.

| Coordinate | Same-Pool Native | Applied Meta |
|---|---:|---:|
| Positive / negative / flat net-return folds | 20 / 6 / 2 | 20 / 7 / 1 |
| Mean net return per fold, bps | 5.29354379 | 5.29444286 |
| Median net return per fold, bps | 3.32196988 | 3.32196988 |
| Mean worst 20% fold net returns, bps | -1.58539104 | -1.64477041 |
| Mean daily-grid max DD per fold, bps | 1.12478377 | 1.18854486 |
| Largest fold daily-grid max DD, bps | 4.53336391 | 4.53336391 |
| Mean executed fills per independent fold | 2.85714286 | 3.00000000 |
| Positive / defined forward Sharpe folds | 20 / 26 | 20 / 27 |

On the same 28-fold return mask, meta improves one fold, worsens one and ties
26. Mean paired return difference is only **+0.00089907 bps per fold**;
median difference is zero. The return gain is almost entirely offset by the
negative changed fold. Average fold DD and the lower-tail return summary do
not improve. These descriptive tail summaries are not confidence intervals.

## The Two Economic Differences

| Independent Forward Fold | Native Return, bps | Meta Return, bps | Delta, bps | Native / Meta Fills |
|---|---:|---:|---:|---:|
| August 2023 | 1.86601620 | 2.64369949 | +0.77768329 | 4 / 2 |
| September 2023 | 0 | -0.75250935 | -0.75250935 | 0 / 6 |

August's DD improves from 1.22107240 to 0.69894219 bps. September adds a
2.30744054-bps DD where native remains flat. Its native Sharpe is undefined,
so Sharpe-based Q/R remain null; the now-qualified return/DD metrics expose
the economic harm without inventing a zero Sharpe.

Among 14 model-ready/changed decisions, return improves once, worsens once
and ties 12. Native has 13 positive/one flat return; meta has 13 positive/one
negative. Maximum fold DD is 1.22107240 versus 2.30744054 bps. New parameter
IDs frequently produce identical financial outcomes here; ID changes alone
are not evidence of additional edge or activity.

## Decay, Accounts And Uncertainty

The previous matched-mask decomposition is unchanged: 26 valid Sharpe pairs
overall, 13 among changed decisions. Changed R is positive in 12 and negative
in one; changed Q is positive once and zero 12 times. Matched mean R/Q/IS
contribution is +0.59700208/+0.17888086/+0.41812122 on those 13 pairs. Much of
the apparent decay reduction is lower IS Sharpe, not regular forward gains.

The separately executed 851-day continuous accounts remain 20,484.98134579
versus 20,472.36239806 NAV, 42 fills each. Their +12.61894773 difference is a
different estimand: carried inventory, clocks and funding do not equal reset
monthly accounts. Do not sum or compound this table to reproduce those NAVs.
See [account qualification](CARRY_FOUR_CONTINUOUS_ACCOUNT_REPORT.md).

The original Carry receipt explicitly registered no CI protocol. Uncertainty
therefore remains **NOT_SUPPLIED**, not an inferred significance PASS. The
earlier RSI bootstrap protocol cannot be transferred to Carry after outcomes.
Calendar-year views remain descriptive; learned regime labels, per-fold
exposure, separate fee/funding attribution and closed campaigns are unavailable.
Fills are not closed campaigns. No broad no-harm, live-fidelity or arbitrary-alpha
robustness claim follows from these sparse, dependent outcomes.

## Qualification And Remaining Work

New source qualification: eight retained-MET tests and 21 unprofiled-call
custody tests PASS; both architecture gates PASS. The latter is a source
primitive, not an executed matched benchmark or actual-work certificate.
Research worktree commit `6eaa30a`; production accounting, Ridge, sampler and
defaults were not changed. Two fixture failures and one custody import failure
remain intact. The delegated uncertainty audit exceeded its 20-MiB read cap;
this operational exception is retained, not called resource PASS.

Host custody checked 146 PIDs, 30,520 protected files and all 7,977 original
pins. No files, links or directories were deleted; scratch is zero, new retained
evidence is 2,441,216 bytes under 32 MiB, free disk 8,568,209,408 bytes.
Old global Python-work uncertainty is not repaired by this report. Mode 1
matched performance/source integration, other owners/reset/cancel/soak,
affected-route qualification and final 16.8 artifacts/handoff remain mandatory.
No CI, release, activation or scope reduction.
