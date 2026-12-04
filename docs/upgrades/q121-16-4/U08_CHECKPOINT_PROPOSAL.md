# U08 Checkpoint Convention - Proposal For Separate Approval

Current status: **OWNER_APPROVED_BOUNDED_COLD_PROOF_COMPLETE**, 10 November 2026 UTC.
The owner approved the convention below; execution is governed separately by
[U08 checkpoint admission](U08_CHECKPOINT_ADMISSION.md). The
[successor report](U08_CHECKPOINT_REPORT.md) records the actual passing bounded
proof; approval alone is not a test receipt. Historical proposal/C1 state was
**PROPOSED_NOT_APPROVED_NOT_EXECUTED**: the unchanged C1 consumer still returns
null canonical returns and its original convention blocker. A versioned
successor, not a rewrite of that receipt, supplies the newly approved proof.
No new account is authorized or required.

## Why A Convention Is Necessary

The selected native histories intentionally capture opening, economic events,
flow boundaries, requested grid and closing snapshots. Multiple events can
share sampled_at without violating causality. APF economic_path instead
requires strictly increasing mark timestamps. It would be wrong to invent
nanoseconds, average NAV, keep only profitable/valid rows or replace event time
with client receipt. Nor should this narrow adapter weaken the APF contract.

## Recommended Bounded Projection

1. Preserve the complete original packet and event/mask tape by hash, including
   the calendar invalid snapshot, all liabilities and all four clocks. Export
   the discarded-event index and validity/issue coverage beside the projection.
2. Derive checkpoints only from the **original explicitly requested observation
   plan**, opening kind0, requested-grid kind4 and closing kind5. No selection
   by NAV, activity, validity, profit or an outcomes-fitted interval. Original
   event snapshots remain audit evidence, not purported regular samples.
3. Opening and closing must match the declared horizon and grid. If grid and
   closing/opening coincide, collapse only when their full account/position/
   wallet/price state, validity and issues are identical. Retain every source
   row reference. Otherwise block for an explicit boundary rule; do not choose
   an arbitrary last row. Other repeated checkpoint times also block.
4. Invalid selected checkpoints stay null with their issue/revision/clock;
   no zero return or forward fill. Intermediate invalid events remain visible
   in the audit sidecar even if surrounding selected checkpoints are valid.
   Checkpoint-level return validity must not be described as an eventwise
   all-price-valid certificate.
5. Limit this first projection to the two source-reconciled **no external
   capital flow** packets. Unknown/contradictory flows block it. A future
   external-flow profile requires its own pre/post-flow valuation contract;
   it is not supplied by merely dropping flow rows.
6. Preserve original irregular first/last intervals and explicit calendar
   support; do not relabel intraday or partial-day samples as daily Sharpe
   evidence. Use existing exact-only return normalization where eligible, with
   explicit archive roles, source revision dependencies, units and FX. Native
   terminal NAV is not a replacement for a history.
7. Artifact/run availability is the actual archive publication/knowledge clock,
   not copied historical market time. Use research/retrospective scope. The
   two periods are nonoverlapping: no paired contribution/dependence or genuine
   corrected-vintage claim follows.

## Approval And Next Proof

Recommendation: approve the bounded projection above, then implement its pure
goldens and cold proof, retaining all original facts and reporting the narrower
sampling. Positive normalization must still pass the existing canonical APF
contract; consumers and visual/economic acceptance retain their 16.6 ownership.
No new estimator, automatic fallback, source correction, finance, native run,
16.5 activation or acceptance waiver is included.

Alternative: keep U08 positive-chain BLOCKED until a producer supplies an
already checkpoint-shaped archive. Neither choice closes D01/D02 or full16.4.
