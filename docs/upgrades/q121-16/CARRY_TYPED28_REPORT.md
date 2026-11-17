# Carry - Typed 28-Fold Research Report

17 November 2026 UTC. **Typed report and historical revision review PASS;
uncertainty, remaining Q121-16.7 work and Q121-16.8 remain OPEN.**
[Machine index](carry_typed28_report_result.json),
[continuous account qualification](CARRY_FOUR_CONTINUOUS_ACCOUNT_REPORT.md).

## What Is Now Complete

The existing canonical `ResearchDecisionReport.mode4` now reduces all 28 actual
retained fold decisions, not a fabricated original public WFO return. All 28
typed revisions were explicitly reviewed under their original historical,
counterfactual, research-only rights: 2,528 observation occurrences, 2,216
independent output references, 2,403 VALID and 125 NO_VARIANCE/null observations.

The last 101 whole observations were reconstructed from already-qualified
native/history/score certificates and original supplements, with independently
derived market signatures. They have 91 distinct output refs, no conflicts.
Shared refs do not mean missing observations. There was one original input
read and no native-body, account, optimizer or model-fit repetition. The new
May 2024 revision remains excluded at the April 1 decision cutoff.

The full retained [JSON](../../../upgrade/local/q121-16-7-owner-followup/upgrade/local/source-owner-proof/carry-typed28-report-02/report.json)
and [readable report](../../../upgrade/local/q121-16-7-owner-followup/upgrade/local/source-owner-proof/carry-typed28-report-02/report.md)
round-trip through the canonical report reader with the same identity. Two
actual continuous account reports are linked separately; diagnostic fold
returns are not concatenated into an account equity curve.

## Decay And Forward Quality

Let `D = Sharpe_IS - Sharpe_forward`, `R = D_native - D_applied`, and
`Q = Sharpe_forward_applied - Sharpe_forward_native`. On one common valid mask,
`R = (Sharpe_IS_native - Sharpe_IS_applied) + Q`. Positive R is improved decay;
positive Q is improved forward Sharpe. Neither requires forward to exceed IS.

| Coordinate | Entire 28-Fold Policy | 14 Model-Ready/Changed Folds |
|---|---:|---:|
| Valid paired R/Q | 26 | 13 |
| R positive / negative / zero | 12 / 1 / 13 | 12 / 1 / 0 |
| Q positive / negative / zero | 1 / 0 / 25 | 1 / 0 / 12 |
| Mean R, matched mask | +0.29850104 | +0.59700208 |
| Mean Q, same mask | +0.08944043 | +0.17888086 |
| Mean IS contribution, same mask | +0.20906061 | +0.41812122 |

Fourteen initial folds retain native fallback because model support was
insufficient. Fourteen later decisions actually change effective params. The
two undefined pairs remain in the 28-fold calendar; they are not assigned zero
or excluded from the reported support inventory.

**Main insight:** decay improvement is frequent among the defined changed
decisions, but much of it comes from selecting lower IS Sharpe. Only August
2023 supplies positive Q: native/applied forward Sharpe 4.07583531/6.40128644,
Q +2.32545113. Twelve other valid changed pairs have Q exactly zero. In 2024's
four available folds, mean R +0.55264857 is entirely IS contribution; Q is zero.
This supports a scoped decay-target interpretation, not broad forward superiority.

## Important Negative Witness

September 2023 must not disappear behind the paired table. Native has
NO_VARIANCE and activity zero; applied has Sharpe **-1.74351605** with activity
six, despite predicted Q **+0.16413714**. Realized Sharpe-based Q/R are undefined
because the native operand is undefined. Therefore **zero negative paired Q
does not prove the policy never harms economics**. Do not replace native null
Sharpe with zero to make this comparison numeric.

Over the full calendar, applied has positive forward Sharpe in 20/27 defined
folds; native has 20/26. The denominators differ. Both have 20 positive folds on
the common paired mask; the extra defined applied observation is not a gain in
positive-fold consistency. Predicted-Q eligibility is not a realized safety guarantee.

## Account And Support Context

The independently replayed 851-day continuous accounts retain NAV
20,484.98134579 applied versus 20,472.36239806 native, from 20,000. The small
12.61894773 difference, equal daily DD and 42 executed fills per account do not
establish general superiority. The high hedged-carry Sharpe must not be read as
high absolute profit or live/venue-calibrated robustness. Open terminal hedge
and inventory remain marked, not silently flattened.

Calendar-year views are present for 2022, 2023 and partial 2024. They are not
learned market regimes. Regime/state labels are unavailable in this report.
Net-return/DD/fill supplements currently cover only the final independent
forward fold; the first 27 folds retain those fields as unavailable. Positive
Sharpe is not relabeled positive cumulative return. No new bootstrap interval
was estimated: uncertainty remains explicitly NOT_SUPPLIED under the original
protocol, not a PASS inferred from a mean or sign count.

## Custody And Remaining Gates

Current source tests: 51 controller/guard/census, 14 certificate, eight decision
transport and six synthetic typed28 integration tests; actual typed28 reduction
and full round-trip also PASS. The report-only half-open stop is inclusive
closing NAV plus one nanosecond, matching the existing fold-report convention;
no financial clock, price, signal, fill or horizon was extended.

All source/cold failures, refusals and successful predecessors remain. Recoveries
fixed instrumentation, fixture namespaces, distinct-ref counting and report
endpoint coordinates; they did not rerun successful finance or change source
accounting/ML/defaults. The original global Python-work gap remains UNCERTIFIED;
the four new continuous accounts have their own complete work ledger.

Host custody checked 146 PIDs, 30,430 protected files and all 7,977 original pins;
scratch zero, no deletions, retained 4,026,368 bytes. No CI/release. Still required:
uncertainty/support completion and affected-route audit, Mode 1 matched
performance, other owner/reset/cancel/soak checks, and final source/artifact/
installed-consumer/310-record/96-WP/docs/privacy handoff in Q121-16.8.
