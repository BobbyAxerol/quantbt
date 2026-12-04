# Native Intrabar Executed Outcomes Admission

19 November 2026 UTC; baseline `7b45d1e`. Continue approved P0--P3 / EXM-04/05
inside Q121-16.7, before final16.8. Prior goal turn made actual progress:
137 source tests,12 native FillReplay controls and one display account qualified
automatic closed-net reporting; that first producer does not certify intrabar.
Follow the [plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[Q121-15 and its guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[Reporting V1](../../metrics/REPORTING_CONTRACT_V1.md),
[completion authority](COMPLETION_EXECUTION_CONTRACT.md) and cleanup runbook.

## Financial And Observation Contract

The existing intrabar Rust owner remains the only account and fill authority.
Extend its audit observation, not its execution, pricing, risk, margin, fee,
funding, target, session or liquidation policy. At actual mutations record:

- accepted fill index, signed position before/after, realized gross from that
  owner's actual average entry and closed quantity, and the actual single fee;
- actual funding quantity and signed cost at its existing opening/closing point;
- an explicit zero-equity adjustment whenever the existing liquidation
  convention overwrites post-fill equity with zero. This is an account
  adjustment, **not a trade win, funding credit or fabricated exit**.

Versioned journal schema `quantbt.intrabar.executed_outcomes.v1`: int64 matrix
columns `[sequence, bar, kind, fill_index]`; float64 matrix columns
`[position_before, position_after, realized_delta, fee, funding_cost, account_adjustment]`.
Kinds fill0/funding1/adjustment2. The sequence is actual mutation order; bar clocks
remain modeled bar labels, not observed tick timestamps. Rows are bounded by
the request audit detail limit **independently** of the existing fill/ambiguity
retention budget, so old retained rows/counts are not displaced. Keep native
event/retained/dropped counts and explicit invalid/complete disposition. A
truncated journal is unavailable, not an empty complete outcome population.

Only audit allocates this journal. Score/compact do not materialize outcomes or
replay an account. Existing request/terminal financial fingerprints and legacy
output fields remain unchanged. Export a versioned capability and actual native
summary: terminal position/equity/unrealized, total realized, fees, funding and
account adjustments. Nonfinite observation arithmetic is not allowed to change
financial decisions; preserve its invalid status and block the outcome claim.

The cold Python producer must use the native facts, not match fills to bars or
recompute a cost basis. Share the admitted position-episode accumulator with
FillReplay V2. Partial TP reductions stay in the same episode; reversals create
separate actual episodes. Keep open realized and unrealized separate. Prove:
`initial + all_episode_net + terminal_unrealized + account_adjustments = terminal_equity`.
Closed trade net excludes the explicit non-trading account adjustment; expose
that reconciliation separately. No strategy/action roster is inferred.

Before finance, default text also displays the recorded account decomposition
as a separate section, so liquidation writeoffs cannot look like trading wins.
The first623 source tests and execution compile remain retained; requalification
after this additive display integration is source-only, not an account rerun.
Before clinical execution, opening instants remain unavailable for these
bar-labeled facts: preserve recorded holding bars, but do not manufacture exact
elapsed holding days from OHLC labels. Closing labels and native event sequence
order the full-scope population, not an observed intrabar timestamp claim.
This Python-only correction preserves the exact built native wheel and142/203
current Rust witnesses; source/display gates are requalified, no account rerun.

Bind immutable fact bytes, schema, complete horizon, symbol/currency, native
request/terminal identity and completed account paths. Missing/old native
authority is N/A; changed/truncated/scoped/corrupt facts fail closed. Reuse
existing Reporting V1/default official net-outcome group. CountOnly and other
event/WFO routes stay mandatory, not waived by this producer.

## Gates And Prospective Work

Disjoint source delegation is allowed; finish all writers before sealing.
Pure expected-value/negative/source tests and architecture precede offline
execution-library tests plus FFI tests, one exact default native wheel and
RECORD/origin/capability qualification. Reuse only unchanged domain/engine
witnesses by exact dependency identity; do not count them as newly executed.
Exercise long/short, partial multi-TP/runner, fees, funding before/after exits,
funding credit, open residuals, reversal, terminal/session close, real
liquidation adjustment, empty/truncated/compact/audit and64targets. Compare
still-valid saved pre-change financial packets without replaying them.

At most32 new tiny clinical public invocations, one worker/numeric thread;
retain complete native/public/report before assertions, no financial retries.
New errors keep receipts; documented narrow cold/source successors may reuse
saved outputs and execute only the genuinely remaining roster. No optimizer,
old study rerun, private alpha/data, network, CI/push/release or new phase.

## Resource And Cleanup Plan

Opening read12:35:42UTC; hard stop15:35:42UTC. Whole2,400 guarded commandseconds;
source/clinical commands<=180s,compile/build<=900s and<=1,800s per producer.
One worker/thread; sourceRSS512MiB/native2GiB; RAMavailable>=512MiB. Retained
96MiB plus8MiB publication, scratch3GiB, diskreserve5GiB plus whole3,176MiB
forecast and10,000inodes. Retain large test binaries losslessly from compiler
scratch rather than making an oversized raw retained copy. Preserve all source
preimages, outputs, FAILs, artifacts and costs. Host PID/FD/maps, two complete
protected hash passes and exact inactive scratch cleanup before exit/commit.
Full P0--P3, native-event/CountOnly/WFO/performance and16.8 remain OPEN.

## Cold Regression Reuse

After29 current native controls and whole-packet readback, consume the12 saved
FillReplay V2 packets from the previous lane through the current shared
accumulator/report. Compare the complete closed-outcome group exactly; block
native loaders/execute during this readback. Zero new financial invocations,
no old account/study rerun or rebuilt artifact. Keep earlier623/625source
runs and both harness FAILs; current source627/142execution/203FFI proofs
remain within their dependency scopes. Existing caps/deadline are not reset.
