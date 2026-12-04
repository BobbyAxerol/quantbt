# Executed Outcomes And Official Net Reporting

19 November 2026 UTC. Baseline `793f2da`; Q121-16.7 / EXM-04/05 under the
approved P0--P3 amendment. **SCOPED_QUALIFIED; full P0--P3, 16.7 and 16.8 OPEN.**
[Admission](EXECUTED_OUTCOMES_REPORTING_ADMISSION.md) /
[machine index](executed_outcomes_reporting_result.json) /
[current status](CURRENT_ACCEPTANCE_STATUS.md).

## What This Fixes

Bar hit rate cannot certify profitable closed trades. Existing Reporting V1
already reduced authoritative outcomes, but the completed native account was
not connected to its automatic official metrics. This change admits the
existing native FillReplay V2 audit owner, produces immutable position episodes,
and uses the same shared reducers in completed `full_report()`/`show_metrics()`.
It neither creates fills nor runs a second account.

The source binds exact trace and completed account paths, native accepted counts,
terminal cash/realized/fees/funding/inventory, currency and full UTC horizon.
Position episodes are flat-to-flat per symbol, not individual orders, partial
fills or strategy campaigns. Partial exits and scale-ins accumulate; reversal
fees split once by actual closed/opened quantities. Native realized deltas are
authority. Funding uses signed native cash changes, including credits. Open
episodes remain open. Slippage embedded in prices is not charged a second time.

## Actual Native Results

Every case starts with 1,000 account-currency units. Input/native/public/report
packets were saved before assertions. Each row is one actual public native call;
one additional existing legacy display test executed a separate account.

| Control | Recorded Net Realized, All Episodes | Closed / Wins | Interpretation |
|---|---:|---:|---|
| Partial exits: +10 then -10 gross, fees 0.40 | -0.400 | 1 / 0 | One losing episode, not two exit-trade populations |
| Scale-in then close | +1.558 | 1 / 1 | Native cost basis retained; no reporting-side rematching |
| Reversal then close | +29.370 | 2 / 2 | Old episode +19.58; new episode +9.79; total fee 0.63 |
| Funding before close | +3.950 | 1 / 1 | Gross +5 less actual funding 1.05 |
| Funding after flat | +5.000 | 1 / 1 | Actual flat entitlement 0; no invented charge |
| Funding credit before close | +6.050 | 1 / 1 | Credit sign preserved |
| Gross +0.10, fees 0.20 | -0.100 | 1 / 0 | Net classification reverses gross classification |
| No fills | 0.000 | 0 / 0 | Closed count 0; win rate undefined, not 0% |
| Partial exit, residual still open | +9.690 | 0 / 0 | Realized costs retained; unrealized +10, equity 1,019.69 |
| Two independent symbols | +2.590 | 2 / 1 | Separate episodes; not an invented multi-leg action |
| Actual linear-owner liquidation | -1,140.000 | 1 / 0 | Final cash/equity -140; native actual liquidation fill retained |
| Compact output | -0.400 account cash change | N/A | Same financial amount; no admitted complete outcome source |

The liquidation row is the existing **linear FillReplay owner**, not the
specialized intrabar zero-equity convention. This work does not equate those
different contracts or alter liquidation/accounting. Accepted user-fill counts
exclude liquidation fills; both are reconciled explicitly rather than equated.

## Reporting And Compatibility

- `closed_outcomes_v1` exposes net count/wins/rate/PnL/PF/expected payoff plus
  currency, support, validity, source/contract/input identities and provenance.
- Default text names the closed-position population. Legacy period/state
  statistics remain separately labeled; old numeric keys, Sharpe/objectives,
  samplers and Ridge are unchanged in all 12 actual controls.
- `format_metrics_report(report, display_version="legacy_v1")` reproduces old
  text. Explicit Reporting V1 requests retain their existing contracts.
- Missing/compact/other-route authority is unavailable. Changed account paths,
  missing trace/tail, incorrect counters/totals and incompatible source are
  invalid; sliced results cannot silently reuse the full ledger.
- No action roster is inferred. Zero closed samples have undefined ratios.
  A no-loss ratio uses a null JSON value with explicit status, not Infinity.
- Audit currency is checked before native import/mutation. If later adaptation
  fails, the exception retains the completed raw native output and disposition.

## Verification And Resources

137 source/reducer/display tests PASS; architecture PASS. One exact existing
native 0.4.4 wheel reused after unchanged Rust-source/output-seal/RECORD/origin
checks: SHA-256 `01df308447dd53259ecd40115083443acb8f5ea06b832ac1b608a90742c7e1be`.
12 actual native accounts and one legacy display account PASS; all 13 complete
saved packets cold-read successfully, with 11 public-path mutation rejections.
No financial rerun, optimizer/study, Rust build, network, CI or release.
Resource receipts, complete debit/packet roster, protected preimages and exact
host cleanup/custody are in the machine index. Tests reused no failed finance.

## Remaining Work And Meaning

This is usable automatic reporting on the **first admitted source**, not a
claim that all execution routes now supply closed outcomes. Native event and
specialized multi-TP/intrabar producers, CountOnly, campaign/action ownership,
full backend/retention and WFO continuity must still be qualified. It also does
not close P0 clock/risk, P1 partial/cancel lifecycle, P2 venue-profile or final
16.7 performance / 16.8 installed-artifact requirements. No release readiness
or live-exchange matching equivalence is inferred from this reporting result.
