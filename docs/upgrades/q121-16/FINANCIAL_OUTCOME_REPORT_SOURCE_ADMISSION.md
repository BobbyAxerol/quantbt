# Executed Financial Outcomes And Shared Reporting: Source Admission

22 November 2026 UTC, baseline `10fbb4d`, Q121-16.7 EXM-04/05 within the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md). Follow
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan),
[Reporting V1](../../metrics/REPORTING_CONTRACT_V1.md),
[public reporting](../../metrics/PUBLIC_REPORTING.md),
[binding](FINANCIAL_EXECUTION_BINDING_SOURCE_REPORT.md) and
[cleanup](../../BUILD_TEST_CLEANUP.md).

## Registered Increment

1. Normalize the actual audited native operation/fee/position/cash population,
   using the existing lossless page consumer and exact-count episode projector.
   First supported profile: one physical account, one declared native settlement
   and reporting currency, flat opening linear positions, recorded static fills,
   no external flows or other cost-bearing products/carry/orders. Multiple
   instruments in that currency may interleave. No PnL from price calculations,
   signals, bars, targets or a new account engine. Native position-before/after
   and realized-count continuity, fee joins, terminal state and cash reconcile.
2. Bind an immutable financial outcome source to the existing before/after
   execution witness, complete raw facts, native units, horizon and exact
   projection. Convert integer/rational counts to report amounts only after exact
   conservation; reject nonfinite or nonzero-to-zero conversion. Use actual
   opening available cash for the closed-ledger contract; do not call that an FX
   NAV or certify an account return panel. Native-currency cash reconciliation
   is distinct from FX/NAV reconciliation.
3. Use existing `RecordedOutcome`, `LedgerObservations`, Reporting V1 and shared
   `completed_outcome_metrics`; no second statistics or matching implementation.
   Preserve legacy unknown-source single-lookup/no-producer behavior. Add a cold
   financial bridge that builds a typed source on report request and presents it
   to that same consumer without mutating the original result or replaying it.
   Preserve closed-position episodes versus fills versus completed actions.

This is not acceptance of remaining broader profiles as complete. Correction
currently exposes aggregate adjustment, not sufficient general per-episode
restatement. Funding needs entitlement-time ownership, not whichever episode is
open at payment. Carry-in needs full lifetime authority, asynchronous actions
need obligation/completion membership, and cross-currency costs need conversion
authority. Preserve explicit unavailable reasons for these profiles and continue
their mandatory wider work separately; do not delete or score them as zero.

## Prospective Report And Cost Contract

Only audited V2 financial results, identified by their explicit binding-status
metadata, gain the additive existing `closed_outcomes_v1` group in `summary()` /
endpoint `full_report()` / JSON `show_metrics()`. Legacy V1/score report keys and
getter/hash-free paths remain unchanged. Free adaptation without the actual
before witness remains unavailable. Typed contradictory facts are invalid;
unknown errors propagate with raw result custody, not a successful empty ledger.

The actual account remains the sole authority. Gross is native realized PnL at
actual fill prices; signed fees/rebates are allocated once. Slippage is included
in fill prices under the existing Reporting V1 convention, never charged again.
Independent slippage attribution, unrealized PnL, holding bars, return/risk
denominators and action IDs are unavailable unless actually recorded. Partial
reductions remain open; reversal fees use the already registered rational split.
No automatic action roster from flat inventory or correlation IDs. No legacy
bar win-rate rename, objective/selector/Ridge/sampler change or default promotion.

Audit reading is lazy, not on the V1/score path. Default explicit source budgets:
4096 page reads across two complete passes,200000 population rows,32MiB per
retained snapshot; the core source factory accepts caller-supplied positive
exact limits. Owner/generation/header alone does not prove row content across
reused/deserialized results, so the producer re-reads the bounded facts and
compares the complete canonical identity before reduction. No second account is
run. Each pass reserves half the page-read budget; the second snapshot is
transient and both byte footprints must fit runtime RSS. A report exceeding its budget returns an
unavailable closed group with reason, never truncates, drops audit or replays an
account; the original native audit remains accessible by pages. These bounded
report defaults do not narrow the financial execution horizon or account caps.
No universal long-audit performance or unlimited-output claim is made.

## Gates, Custody And Resources

Source/pure/negative tests, shared reporting regressions, literal actual-count
controls, immutable transport, supported/unsupported profiles, current unit /
horizon/owner mismatches, lazy report behavior and JSON-safe statuses. Cold-read
old packets only as structural facts; never attach a new before-execution claim
to them. Actual current public/installed controls require separate admission
after the source integration is complete; zero financial runs in this lane.
Validated immutable binding values survive copy/pickle; ownership is checked
against the actual native header and complete facts, not Python object addresses.

Lane `.maturin/q121-16-7/attempt-001/financial-outcome-report-source-01`, parent
the binding final protected delta/terminal plus its post-custody validation.
Six genuine preimages saved before edits. Close disjoint writers before seal.
Source600command seconds, <=180 per command, one worker/numeric thread,
RSS512MiB, scratch64MiB, retained32+16MiB, RAMavailable512MiB, disk5GiB plus
whole remaining forecast, inodes10000; hard stop22November12:00UTC. Zero native
import/account/session/JIT/build/optimizer/network/CI/release. Host two-pass
inherited hashes/PID/FD/maps and exact ignored inactive scratch cleanup before
local commit. Preserve all old FAILs/data/alphas/artifacts/env/offline inputs and
the owner's unrelated plan hunk. Whole16.7/16.8and release remain OPEN.
