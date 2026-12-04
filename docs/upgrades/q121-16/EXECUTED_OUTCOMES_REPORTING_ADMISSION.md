# Executed Outcomes And Official Net-Outcome Reporting

19 November 2026 UTC; baseline `793f2da`. Continue EXM-04/05 under the approved
[P0--P3 amendment](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[Reporting V1](../../metrics/REPORTING_CONTRACT_V1.md),
[Q121-15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [completion authority](COMPLETION_EXECUTION_CONTRACT.md).
Previous goal turn is progress: `793f2da` qualified actual multi-TP public calls.
This is not a waiver of native-event/intrabar/other-route outcome production,
CountOnly, partial/cancel, WFO or final artifact requirements.

## Authority And Financial Contract

Build a reusable immutable executed-outcome witness/producer and connect the
first admitted native source: existing FillReplay V2 audit records. Its native
linear gross-cross account already records per-event position before/after,
realized-PnL before/after, cash before/after and actual fee. No new execution,
fill matching, account replay or independent gross-PnL reconstruction from
price bars. Verification traces without an admitted native source witness are
not authority. Source identity binds exact trace data, requested horizon,
initial cash/currency, symbols, native terminal accounting and accepted counts.

Freeze matching as flat-to-flat position episodes per symbol. Scale-in and
partial exits remain one episode; recorded realized deltas accumulate. A
reversal closes the old episode and opens another at that same recorded event.
Allocate its actual single fee pro rata to actual closed/opened quantities;
calculate the second allocation as fee minus the first so total fee is kept.
This is a versioned producer cost policy, not a reporting choice. Funding cost
is signed native cash-before minus cash-after at the actual settlement event;
credits remain negative. Do not use its absolute display fee as signed funding.
Event sequence owns same-timestamp priority. Embedded slippage is not deducted
again. Net outcome = recorded gross realized minus allocated fees/funding.

Reject incomplete/divergent positions, realized/cash continuity, duplicate or
missing event sequence, unsupported cash/settlement mutation, terminal totals,
count/horizon/currency/source mismatch. Liquidation fills may participate only
when recorded changes and terminal reconciliation prove the same rule; missing
non-trade adjustments block outcomes, never create an exit fill. Preserve open
episodes and realized costs; do not call them closed or synthesize open MTM.
No strategy action/campaign grouping is inferred from symbol or timestamp.
Closed-action statistics stay unavailable without an authoritative action roster.

The producer consumes actual owner facts in a cold pass and returns existing
`LedgerObservations`/`RecordedOutcome`; existing Reporting V1 computes all
statistics. Report scope must match the admitted completed result; no automatic
full-ledger use on OOS/scoped clones. Explicit Reporting V1 remains available for
properly declared scoped lifetime selection. Omitted/compact traces and other
not-yet-admitted producers return unavailable, not empty complete populations.

## Official Report Migration

Register additive `closed_outcomes_v1` in completed `full_report()` and default
`show_metrics()` formatting. Promote clearly named closed-position-episode net
win rate/count/PF/expected payoff, support and unavailable reason. Zero closed
episodes has count0 and undefined win rate, not0% wins. Existing legacy numeric
keys, account/period estimators, objectives, samplers and Ridge stay unchanged;
state/bar hit rates remain labeled compatibility fields, never closed wins.
An explicit `legacy_v1` formatting option retains historical text. Reporting V1
request API remains unchanged. No optional ledger materialization or account
replay on score hot paths; absent-source checking must be constant work.

## Gates And Runtime

Pure expected-value/source/negative/ownership/copy/pickle tests and architecture
precede native controls. Cover partial exits, scale-in/out, reversals, zero and
fee-flipped outcomes, funding credits/before-after ties, two symbols, open
residuals, no fills, liquidation accounting, truncation/currency/horizon/source
guards, legacy key equality and text/JSON/default/explicit reporting behavior.

Fresh-stage only the existing exact0.4.4 wheel from the prior lane, verify
RECORD/origin/unchanged Rust source, then at most16 tiny public account calls;
record full input/native/public output before assertions. No Rust build or
optimizer/study rerun. Clinical finance error stops; cold/harness recovery may
reuse saved facts only after a documented successor. No blind financial retry.

## Resources And Cleanup

Opening read11:55:24UTC, hard stop13:55:24UTC. At most1,200 guarded commandseconds,
600 per source command/180 per clinical command, one worker/numeric thread.
Source RSS512MiB/runtime2GiB, RAMavailable512MiB, retained48MiB+8publication,
scratch128MiB, diskreserve5GiB plus whole184MiB forecast and10,000inodes.
Source writers finish before seal; do not edit pinned code during commands.
Preserve exact source preimages, all outputs/FAILs and the unchanged native
artifact. Host PID/FD/maps, exact inactive scratch inventory and two complete
protected hash passes precede cleanup/commit. No data/private alpha/network,
CI/push/release, default financial-policy change or whole16.7/16.8 closure.
