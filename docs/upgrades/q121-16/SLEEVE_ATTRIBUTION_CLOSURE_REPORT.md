# Shared-Account Attribution Closure

23 November 2026 UTC. Existing Q121-16.8/A121-21; additive, unreleased candidate.
This is bounded attribution/report qualification, not whole-guide acceptance.
[Contract](SLEEVE_ATTRIBUTION_CONTRACT.md),
[admission](SLEEVE_ATTRIBUTION_ARTIFACT_ADMISSION.md),
[structured reconciliation](sleeve_attribution_reconciliation.json),
[proof index](sleeve_attribution_result.json),
[public API documentation](../../diagnostics/APF_ACCOUNT_ATTRIBUTION.md).

## What Changed

`APFAccountAttribution` and optional `attributions=()` on the existing
`QuantBTDiagnostics.compare_joint_replays` bind same-account/window/currency
component PnL, capital provenance, original fees and optional resource facts.
The reducer checks canonical boundaries and exposes signed unallocated residual.
It does not execute finance, allocate capital or infer contributions from weights.
Private JSON/Markdown retain provenance; public output uses ordinals/numbers.

132 new attribution cases,39 existing joint-replay cases and70 adjacent
return/service/cache/registration/public-risk regressions PASS. Genuine
pre-edit service/view comparison preserves exact default JSON, public/readable
output and cache/work counters. Tests include wrong identities/windows/FX,
bounded decimals/counts, tiny residuals, fee signs/duplicates/over-allocation,
missing resource support, copy/pickle, mutable-input isolation and privacy.
Independent source and actual-output reviews are indexed separately; no claim
that a source-only review executed the SDK or authenticated venue data.
The completed actual-output follow-up passes9,784 independent assertions,
including all1,362 fee rows; these are cold checks, not9,784 account runs/tests.

## Five Saved Accounts, Not Five New Runs

Account window: 1 January2022 to1 January2024,730 days. Source-bound exclusive
recipe components are `CARRY` and `TA_RESERVE`, including its paid USD reserve.
This retrospective explanation is available only at the current analysis clock.
Original2023 inferential results remain unchanged. The whole-window reducer uses
two draws solely to exercise report integration, not to issue statistical claims.

| Account | Account PnL USDT | Carry PnL USDT | TA/reserve PnL USDT | Signed arithmetic residual USDT |
|---|---:|---:|---:|---:|
| P0 | 214.62106792 | 214.62106792 | 0 | 0 |
| Pcash5 | 204.364330931105 | 203.90421130 | 0.460119631104116120 | +8.8388e-13 |
| Pnew5 | 183.107355337448 | 203.90421130 | -20.796855962550234628421668 | -1.765371578332e-12 |
| Pcash10 | 194.033538702206 | 193.11329944 | 0.920239262208232240 | -2.23224e-12 |
| Pnew10 | 149.940028539564 | 193.11329944 | -43.173270900434056035270510 | -1.943964729490e-12 |

All five reconcile within1e-8USDT; small nonzero differences remain visible.
Opening capital components come from actual finite conversion debits:20000/0,
19000/1000 or18000/2000USDT. This is not prorating PnL by those amounts.
TA/reserve includes currency valuation; the cash controls identify that effect.
Matched insertion is negative here: Pnew5 minus Pcash5 is-21.256975593657USDT;
Pnew10 minus Pcash10 is-44.093510162642USDT. These are descriptive outcomes on
this fixed sample, not evidence of a generally harmful TA strategy or new policy.

## Fees, Funding And Source Rights

| Account | Original fill fees USDT | Original fill fees USD | Funding net USDT | Original fills |
|---|---:|---:|---:|---:|
| P0 | 32.31743682 | 0 | 247.45782474 | 42 |
| Pcash5 | 30.71207871 | 0 | 235.10792001 | 42 |
| Pnew5 | 30.71207871 | 22.83485878 | 235.10792001 | 618 |
| Pcash10 | 29.08441490 | 0 | 222.66287434 | 42 |
| Pnew10 | 29.08441490 | 45.87746585 | 222.66287434 | 618 |

1,362 original fills join exactly once by report/order/task/command/operation;
TA also joins controller events. Native fee counts remain in their own currency,
already included in net PnL. No fee is deducted again or valued at terminal FX
and called historical cost. Funding payment/correction IDs join posted operations;
the historical funding-helper pin was recovered from both exact original seals.
The earlier sidecar's narrower missing-pin caveat remains unmodified.

Terminal contributions are explicitly terminal-mark-valued monetary components,
not a reconstructed intraperiod sleeve NAV series. Recipe-exclusive identities
are supported; a generic strategy-intent/virtual-book taxonomy was not present
in these old accounts and is not fabricated.

## Artifacts And Limits

One current639-member core wheel8aba0c9c and sdist e65287ab, with identical
sdist-built wheel and verified RECORD/source/metadata/privacy. Exact native
d8f8c07a/463Rust pins reused. A fresh installed target reproduces complete
source results, defaults, public privacy, Markdown and immutable record identity.
New source+installed saved-account reductions: four APF calls, zero accounts,
optimizer proposals, new research fits or native builds. Existing unit-regression
helper calls are separate test work, not a new economic study.

Original harness failures remain: absent pytest scratch parent; option treated
as file pin; aggregate-container gate; installed helper path after origin lock.
The first independent actual-output review is also retained INCOMPLETE after
its own dictionary/list diagnostic error; only an explicitly completed
[bounded follow-up](SLEEVE_ATTRIBUTION_REVIEW_FOLLOWUP.md) can satisfy that gate.
The container contains both8.13MiB/8.60MiB private results; each fits the unchanged
16MiB API cap. Its17.49MiB aggregate was retained and cold-recovered without
SDK/account replay. Public output177,242bytes fits2MiB. See
[explicit container recovery](SLEEVE_ATTRIBUTION_OUTPUT_RECOVERY.md).

**Unavailable, not zero:** counterfactual netting/fee savings, intraperiod
collateral benefit and undeclared generic strategy attribution. Supplied numeric
reconciliation is not execution authentication, causal alpha contribution,
venue calibration, independent OOS or deployment approval. Existing R04UNKNOWN,
R05INCONCLUSIVE and approved fidelity limits stay. Broader310records/96work
packages still require final applicability/route/preset/privacy/handoff audit;
16.8 and release remain open. No16.6 reopening or new ML/sampler research.

Host custody, full protected reads, observed space changes and cleanup are
required by the proof index before this local closeout can be called complete.
