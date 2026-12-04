# Q121-16.4 Finite Financial Pilot

Status: BOUNDED_PILOT_ACCOUNTING_PASS; parent16.4 remains OPEN.
Date:9 November2026 (Asia/Saigon); financial clocks below are UTC.
Authority:[owner admission](PILOT_ADMISSION.md),[machine budget](pilot_admission.json),
[plan](../../../upgrade/implement.md#q121-16-4).

## What Actually Ran

Sixteen fresh native sessions, within the18-session ceiling; no failed native
session, retry, optimizer, new download, build, installation, CI or publication.
Use the exact native0.4.4 v5 wheel SHA-256
`762c4078471c8280981f5918d3706057199bb5710108b8e48b8576f2d2b4a8f1`.
No production accounting or public endpoint implementation changed in this
pilot; new modules are bounded research policies, packet readers and oracles.

ETHUSDT original spot/perpetual/funding facts cover the fixed3..10January2022
week. Decision is3January00:00UTC+1ns, entry01:00UTC, exit10January01:00UTC;
close after explicit repayment at exit+1ns. Capital20,000USDT, entry budget2,000,
fee0.0004, lot0.0001ETH, price tick0.01USDT, generic gross IM100%/MM5%.
Liquidity, risk/credit/rules and funding availability/payment are explicitly
modeled. These are real historical prices/rates, not observed matching truth.

## Financial Results

Each base row has a separate family/generic run with exactly equal financial
buffers and received-policy decisions. Distinct runs are controls, not extra
independent market weeks or extra economic campaigns.

| Fixed case | Fills | Closing NAV (USDT) | Explanation |
|---|---:|---:|---|
| Funding, base |2|20,352.90740737|Short0.5256ETH at3,804.58, exit3,135.25; cash attribution below.|
| Basis, base |0|20,000.00000000|Known basis3,826.21 - 3,828.27 is negative; no entry.|
| Financed carry, base |0|19,999.04109590|Same inactive basis rule; literal1,000loan incurs0.95890410interest.|
| Funding, fee0.0008 |2|20,351.44837751|Same fills/funding/P&L; fees exactly double.|
| Basis, fee0.0008 |0|20,000.00000000|Still inactive, not a traded fee-stress witness.|
| Financed carry, fee0.0008 |0|19,999.04109590|No order fees; same explicit interest.|
| Funding, half capacity |2|20,176.45370371|Actual entry/exit0.2628ETH, not requested full budget.|
| Loan capacity500 vs draw1,000 |0|20,000.00000000|Borrow rejected, dependent repay WAITING; no principal or interest booked.|
| Funding, score / compact |2 each|20,352.90740737|All requested observations and terminal finance match audit.|
| Funding, exit-price+10 mutation |2|20,347.64930497|Only future suffix changes; all earlier authorized facts/commands/NAV match.|

Funding base reconciliation, in USDT:
`20,000 + 351.79984800 realized P&L + 2.56658923 funding - 1.45902986 fees
= 20,352.90740737`. Thus most profit is the directional price decline, not
funding income or demonstrated funding-strategy edge. Terminal spot/perp and
financial obligations are zero. The22 funding boundaries include the boundary
before entry with zero held lots; do not count it as a nonzero funding exposure.

The financed control is deliberately an unused-credit cost test, not evidence
that leverage adds value. Cash temporarily21,000 while principal1,000 offsets
it in NAV. Daily UTC accrual rounds each actual event separately:95,890,410
currency counts total (0.95890410USDT). Rounding only once at the terminal
seven-day interval would differ by one count; that is not this declared law.

## Accounting, Causality And Retention Proof

Current cold receipt:
`.maturin/q121-16-4/attempt-001/pilot-readback-03/receipt.json`.
It reconstructs the exact typed requests, source identities and family digests
from retained inputs and reuses all16 NPZ packets, with **zero new executions**.

- Fourteen audit packets:9,203 retained snapshots independently reconcile.
  The no-debt oracle uses rational original-fill/fee/funding/price arithmetic;
  the separate flat-loan oracle uses literal principal, event-rounded Actual/365
  accrual and repayment. The latter is not a general traded-financing oracle.
- Two score/compact packets:942 snapshots match the independently audited
  baseline. No unavailable report is invented to call this a separate fill oracle.
- Maximum no-debt NAV float-view error3.638e-12USDT; flat-loan error0.
  Currency counts and debt amounts agree exactly; tolerances were not widened.
- Five family/generic comparisons cover three bases, partial funding and credit
  rejection. Nine total metamorphic comparisons also include two retention
  levels, a fixed-fill double-fee identity and strict-prefix future mutation.
- Original funding at midnight+10ms cannot enter the midnight+1ns decision.
  Exit-price mutation really changes terminal finance, while every observation,
  command and feedback strictly before exit stays unchanged. This is bounded
  suffix-price isolation, not arbitrary future-label/fixing immunity.
- Complete opening/grid/closing coverage and all intermediate loan states are
  checked, not merely a trusted `history.complete` flag or final NAV equality.

Current source-bound pure regression:
`pilot-final-guards-02/receipt.json`:74PASS,0failure/error/skip. This is11 request/
policy guards,3 packet cases,35 no-debt oracle cases,19 literal-finance cases and
6 cold-comparison cases. Repeat executions of the same tests are not new cases.
Two earlier packet fixture runs failed on keyword-only snapshot construction;
their logs/receipts remain FAIL_RETAINED. Fixing the fixture/reader did not rerun
any completed finance or change account mathematics. Architecture/docs/privacy
checks and terminal cleanup are recorded separately in the
[cleanup handoff](../../maintenance/Q121_16_4_FINITE_PILOT_CLEANUP.md).

## Cost And Resource Interpretation

Aggregate timed session/policy/packet-persistence work is0.815029seconds across
16 sessions; individual observations are0.0397..0.0953seconds. This excludes
interpreter startup, imports and immutable source preparation, and is **not an
isolated Rust kernel benchmark or speedup claim**. The source preflight separately
measured1.924seconds. Final cold readback takes1.6287seconds, no financial work.

Maximum financial-process peak RSS217,698,304bytes (207.61MiB); final cold
readback210,984,960bytes. All below2GiB. Base compressed financial packets are
44,712/37,407/49,050bytes for funding/basis/financing; their complete folders are
207,508/198,370/230,638bytes, including full canonical input and receipts.
The16.4 retained lane is around13MiB before terminal custody manifests, not64MiB
of newly generated finance or an invitation to retain unbounded arrays.
Post-cleanup custody inventory is16.039MiB including protected-hash manifests;
actual free-space recovery is5.586MiB,with all evidence/artifacts unchanged.

No two-year runtime is certified by linear extrapolation from one week. Long
campaigns require increased explicit event/order/snapshot capacities and a
compact nonduplicated output plan before launch. Separate scenario accounts
must never share mutable account, credit, liquidity or RNG state.

## What This Does Not Close

This fixed week has one funding round trip and no basis trade. It cannot meet
the long-campaign30-fill/20-closed-campaign requirement, certify traded spot-first
hedging/financed hedge branches, or establish profitability across regimes.
Do not choose another week or change entry logic after this inactive outcome.

Remaining16.4 work includes admitted long funding/basis/financing campaigns,
their debt-aware independent checkpoint oracle and adverse/nonflat witnesses;
then pair/basket/triangle/prefunded-cross-venue and admitted dated-calendar
recipes. Actual option lifecycle/third pre-change cycle and real receipt history
remain OWNER_REVIEWED_BLOCKED, not product PASS. Continuous Deribit funding
also needs its own reconstruction; Binance modeled payment is not a substitute.

Next is a **separate prospective long-campaign admission within16.4**, not16.5.
The pilot's unused two slots are not a new campaign, time or output allowance.
See [next admission proposal](LONG_CAMPAIGN_PROPOSAL.md).16.5/16.6 remain
sequentially waiting;16.7/16.8 and CI/release are still unauthorized.
