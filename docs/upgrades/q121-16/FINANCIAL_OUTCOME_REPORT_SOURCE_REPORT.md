# Financial Native-Count Outcomes And Shared Report

22 November 2026 UTC, baseline `10fbb4d`, Q121-16.7 EXM-04/05.
[Admission](FINANCIAL_OUTCOME_REPORT_SOURCE_ADMISSION.md),
[result index](financial_outcome_report_source_result.json),
[execution binding](FINANCIAL_EXECUTION_BINDING_SOURCE_REPORT.md),
[Reporting V1](../../metrics/REPORTING_CONTRACT_V1.md).

## Implemented Scope

The financial result now has a lazy path to the existing closed-outcome report.
Only audited V2 results with explicit execution-binding metadata request it.
Legacy V1/score keys, request-hash/getter-free paths and three result fields stay
unchanged. No optimizer objective, sampler, Ridge, accounting or default changes.

The first supported producer normalizes complete committed native facts for a
flat-opening, single-physical-account, single-native-currency static linear
profile. Multiple instruments can interleave. It checks the full operation,
position, fee, cash and terminal population. Gross comes from native realized
counts; fees/rebates are allocated exactly once. Reversal fee fractions remain
rational until final conversion. It does not infer PnL from price, bars or NAV.

The immutable source binds the before/after execution witness, current header,
units, scope and complete row identity. Two bounded full reads detect changed
facts even when owner/generation/header are unchanged. Copy/pickle transport
compares validated typed values, not Python addresses. The shared consumer uses
the existing `RecordedOutcome`, ledger contracts and reducer; no new statistics
implementation or account replay is introduced.

## Current Evidence

| Source Root | Current PASS | Meaning |
|---|---:|---|
| Native fact projection | 192 | Exact joins, cash/position continuity, partials, reversals, signs, unsupported authorities and immutable transport |
| Financial report integration | 125 | Literal counts, lazy/shared dispatch, statuses, two-pass identity, units, budgets, copy/pickle, JSON and error custody |
| Existing shared completed report | 39 | Compatibility and common reducer behavior |
| Execution binding | 320 | Before/after witness and mocked adapter propagation |
| Audit feature roots | 507 | Strict feature/transport/getter compatibility |
| **Total** | **1,183** | Source namespace and synthetic/mocked delegates, not accounts |

All current nodes, architecture and cold gates PASS. An independent read-only
review found that typed-source serialization was outside the common expected-
error handler. The source successor moves it into that handler and adds direct
`invalid`/`unavailable` tests; unknown errors still propagate. The original1,181
PASS, source preimages and complete cost remain retained, not added to the
current count. There is no failed source command in this increment; prior-lane
FAILs remain protected. The review did not identify another concrete accounting,
reversal, cash, two-pass identity or lazy-path defect.

## Literal Retained Native Facts

Cold normalization reads the original12 public-control packets without adding a
new execution witness or calling an account. Three fit this first profile:

| Original Control | Gross | Signed Fees | Realized Net | Closed / Open Episodes |
|---|---:|---:|---:|---:|
| A02 full close | 20.00 | 0.08 | 19.92 | 1 / 0 |
| A03 partial reduction | 12.00 | 0.05 | 11.95 | 0 / 1 |
| A04 reversal and close | 25.00 | 0.06 | 24.94 | 2 / 0 |

Amounts use the original currency quantum0.01. A03 retains two open lots and is
not a winning closed trade. A04 has three fills but two closed episodes, with
net19.96 and4.98; fills and actions are not trade counts. The other nine controls
remain explicitly unavailable for profile/capture reasons, not zero outcomes.
These are **archived native-count checks, not current public report/runtime
qualification**. No new before-execution claim is attached to old accounts.

Source controls additionally retain losses, breakevens, negative fees/rebates,
no-trade populations and negative terminal cash/discrepancies. Unsupported or
missing authority never becomes an empty complete ledger or win rate0. A valid
population with no closed observations has an undefined win rate. Unrecorded
unrealized PnL, holding bars, risk/return denominators, independent slippage and
action membership remain unavailable. Slippage already in actual fill prices is
not charged again.

## Interpretation And Limits

Reconciliation is exact **native Available cash**, not FX NAV or an account
return panel. The positive baseline is observed opening Available cash, not a
requested notional. This does not manufacture Sharpe, TWR, CAGR or annual data.

General corrections expose aggregate adjustments without sufficient per-episode
restatement. Funding needs entitlement-time episode ownership, carry-in needs
complete lifetime authority, and asynchronous actions need actual obligation /
completion membership. Mixed-currency costs require conversion authority. These
remain mandatory wider work where applicable, not accepted technical closure.

Default source budgets are4,096 total page reads across two passes,200,000
population rows and32MiB per raw snapshot; caller limits are explicit. A budget
failure returns unavailable without truncation or replay. The second read is
transient, not a second account. This is not unlimited long-audit certification.

## Custody And Next Gate

Six genuine existing-file preimages and the two-file review successor preimages
are retained. The unrelated owner plan hunk is preserved. Source command costs,
including both valid generations and formatting, are recorded; publisher tests,
two complete inherited hash passes, host PID/FD/maps checks and exact ignored
scratch cleanup are required by `required_exit_custody` in the index. Final
observed bytes/inodes/RSS and failure-inclusive costs live in that immutable
receipt. Source600seconds/RSS512MiB, scratch64MiB, retained32+16MiB,5GiB reserve
plus forecast and12:00UTC stop remain unchanged. No broad cache/data/environment
deletion or evidence loss.

Zero native imports/accounts/sessions/JIT/builds/optimizer proposals/network
calls. Actual current public/native and installed report qualification remains
**OPEN**, as do broader cost/action authorities and remaining16.7/16.8. Next use
short, explicitly admitted current controls; do not rerun completed optimizers
or studies for a receipt. No CI/push/release/publication is authorized.
