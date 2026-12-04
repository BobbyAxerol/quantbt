# WFO Net Outcomes: Official Report Scope Qualification

19 November 2026 UTC, baseline `2e22149`.
[Admission](WFO_OUTCOME_SCOPE_ADMISSION.md),
[machine index](wfo_outcome_scope_result.json),
[original multi-TP WFO qualification](INTRABAR_WFO_POLICY_REPORT.md).

## What Was Checked

Three saved final deployed accounts were read cold: Mode4, Mode5 and the Mode4
future-price mutation. No optimizer, native import, financial execution,
account replay, artifact build or installation occurred. The earlier producer
reconciliation was not rerun as a new financial study. No runtime source or
accounting code needed a patch.

Twelve new public regression nodes PASS for endpoint/result parity, full and
proper-subset scopes, changed-path rejection and source/account immutability.
The three saved artifacts additionally PASS official `full_report` and
`show_metrics` at `full`, `auto` and `oos`; endpoint/result closed groups agree.
Source identities, raw packet hashes, native links and accounting stay intact.

The Mode4 artifact is explicitly **cold-derived**, not a recovered original
public return. Mode5 and mutation keep their original recorded dispositions.
Passive endpoint association with each saved config does not become a new
endpoint execution or current installed-pair certificate.

## Descriptive Saved Results

These are the original tiny software panels, not adequate alpha research.
Both studies had the previously registered two-candidate pool, meta off and
different deployment/calibration horizons. Do not rank Mode4 versus Mode5 by
this table or infer sampler/ML superiority.

| Saved Control | Fills | Closed Episodes | Net Wins | Net Win Rate | Closed Net PnL | Final Equity |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Mode4 | 20 | 8 | 3 | 37.50% | -77.360 | 917.260187 |
| Mode5 | 37 | 16 | 5 | 31.25% | -169.257 | 825.363187 |
| Mode4 future mutation | 21 | 8 | 3 | 37.50% | -98.375 | 894.631242 |

Win rate uses net closed position episodes, not fills, profitable bars or
positive folds. The original account starts at 1,000. Each case still has one
open episode. Mode4/Mode5 each retain open realized net -0.800 and unrealized
-4.5798134934; mutation retains -1.040 and -5.9537575414. Thus closed net alone
is not whole-account profit. For example:

`1000 - 77.360 - 0.800 - 4.5798134934 = 917.2601865066`.

All three native non-trading adjustments are zero; residual reconciliation
error is at floating-point scale, below 1e-8. No position was silently forced
flat and no open loss was excluded from the account result.

## Scope Is Not A Label Change

| Saved Control | `full` | `auto` | `oos` |
| --- | --- | --- | --- |
| Mode4 | Available | Unavailable | Unavailable |
| Mode5 | Available | Available | Available |
| Mode4 future mutation | Available | Unavailable | Unavailable |

Mode4's OOS view is a proper subset of the executed timeline. Its full native
source cannot certify an automatically transplanted OOS trade population;
the report returns an explicit reason and empty metrics. This is intentional
fail-closed behavior, not evidence of zero trades. Mode5's registered window
covers the complete executed calendar, so availability is legitimate there;
it still does not become independent OOS evidence.

Use `result.full_report(scope="full")["closed_outcomes_v1"]` for these admitted
complete-account net episode statistics. A selected subperiod needs its own
complete, qualified population/contract. The current automatic reducer does
not manufacture that from an equity slice or silently reuse full-trade wins.
Fold-level IS/OOS R/Q and decay retain their own measurement populations.

## Resources And Remaining Work

The index binds original packets, all nine saved report/display outputs, source
tests, architecture, no-native/no-finance observations, protected-file checks
and exact inactive scratch cleanup. No old optimizer or account is repeated.
The living plan dashboard now reflects scoped16.6 completion and open16.7/16.8;
its old 14 November checkpoint remains explicitly historical.

This closes the named official report-scope proof, not original-public recovery,
automatic partial-scope episode attribution, arbitrary strategy causality,
whole WFO/mature-meta/work/performance/soak, full P0--P3, final installed pair or
Q121-16.7/16.8 acceptance. No defaults, CI, push or release are changed.
