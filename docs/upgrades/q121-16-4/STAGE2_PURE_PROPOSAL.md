# Stage 2 Pair And Cross-Venue: Code/Pure Approval Proposal

Status: **OWNER_APPROVED_CONTRACT_AND_CODE_PURE_GATES / FINANCE_NOT_AUTHORIZED**.
The owner approved both contracts and the 600-second code/pure budget on
9 November 2026 (Asia/Saigon). This remains Q121-16.4, not entry into Q121-16.5.
Execution results, when available, are recorded separately in the
[Stage 2 pure report](STAGE2_PURE_REPORT.md); this proposal is not a PASS receipt.

## Current Authority And Historical Documents

[Stage 1 successor](STAGE1_BAND_REPORT.md) is complete in its bounded scope:
407 pure tests, eight native accounts, four exact family/generic pairs and
8,598 independent snapshot checks. Commit `6cb5138` preserves the original two
inactive controls. Neither receipt is whole-family long-run acceptance.

The source-pinned [original remaining-family draft](REMAINING_FAMILY_PILOT_PROPOSAL.md)
and [machine proposal](remaining_family_proposal.json) retain their historical
bytes. Their Stage 1 NOT_ADMITTED and successor-not-approved wording is historical,
not the current grant. Do not edit a source-pinned proposal to make its old gate
appear current. This document is a prospective Stage 2 amendment, not a receipt
claiming that its requests, oracles, tests or finance have run.

Read the [current phase](../../../upgrade/implement.md#q121-16-4),
[native contract review](REMAINING_NATIVE_CONTRACT_REVIEW.md),
[spot source review](REMAINING_SPOT_SOURCE_REVIEW.md), and the detailed guide:
[Q121-04](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-04),
[Q121-05](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-05),
[Q121-12](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-12),
[hedge units](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-hedge),
[leg dependencies](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-legs-atomic),
[information rights](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-causality),
and [test scope](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan).
If a link or current runtime contradicts this proposal, record the divergence
before expected traces or any financial execution; do not adapt accounting silently.

## Approval A: Prospective Economic Contracts

### Borrowed Spot Pair

- Retain the fixed January 3-10, 2022 week and original source decimals. At
  January 3 00:00 UTC +1 ms, compare the two completed 24-hour returns; long the
  laggard and short the leader, with an explicit deterministic tie-abstain rule.
  No fitted beta, mean-reversion estimator, full-sample ratio or optimizer.
- One native account starts with 20,000 USDT. The lagged-prefix budget is
  1,000 USDT per leg; report actual execution notional rather than claiming
  equal notionals after price movement. One-way quote-paid fee remains 0.0004.
- Freeze base draw from the 1,000-USDT prefix quantity, floor to the base lot;
  finite base credit capacity is 2,000 USDT divided by that same eligible prefix
  price, floored to its currency quantum. Base credit is not quote cash or income.
- Entry at January 3 01:00, exit at January 10 01:00. Borrow must be committed
  and available before its sale; only actual available base may be sold.
  Unsold borrowed base stays in the account and offsets its own principal,
  not erased from the ledger. Failed/partial legs remain real obligations.
- Interest is modeled simple 5% Actual/365, owed in borrowed base. Preserve
  native accrual clocks and per-event currency rounding, not a terminal-only
  recomputation that can differ by rounding. Do not capitalize implicitly.
- Exit sells actual long inventory and buys back against actual principal/
  accrued interest within a finite 2,000-USDT fee-inclusive buyback budget.
  Repay only from actual available base; insufficient buyback retains debt.
  Use the existing native package/session contract; a bounded strategy callback
  is allowed only if actual debt feedback is required. Never prefill future debt
  or replace the borrowed spot short by a perpetual target.
- Reuse the approved prefix-125%-ceil convention explicitly for these new
  spot bindings. Source quotes outside a frozen band block admission, not widen
  it. All borrow/fee/collateral/rules/capacity and delivery clocks remain modeled.

Base and fixed adverse requests must differ only in predeclared feasibility
faults: limited short-sale/buyback capacity or missing exit quote. The oracle
must show cash, principal, interest, long inventory, unsold borrowed inventory,
actual repayments and native NAV separately, including intermediate states.

### Prefunded Cross-Venue

- Keep the same January 3-10 observation week, but do not invent an hourly OKX
  quote. Use confirmed UTC daily bars, with decisions strictly after completion.
  Recommended finite pilot: one decision on January 3 00:00 +1 ms from January 2
  closes, entry January 4 00:00 at each venue's actual daily open, and an explicit
  reverse of actual filled inventory on January 10 00:00. This is a six-day
  holding interval within the registered week, not seven daily round trips.
- Compare lagged closes to choose the cheaper buy/dearer sell venues, target
  0.01 ETH per leg; tie means abstain. Do not use the next action's price to
  choose direction. Current real opens serve modeled execution, not observed BBO.
- Two physical accounts each open with 1 ETH and quote cash equal to
  `10,000 - common opening ETH value`. Use one explicitly supplied Binance
  ETH/USDT valuation for both accounts. Opening is at the January 3 permitted
  prefix, after the valuation is available, giving aggregate NAV exactly 20,000.
  This is not a USD peg, account-local execution quote, or cross-account cash pool.
- Distinct venue instrument identities, orders, local fees, capacity and risk
  bindings. Separate single-account plans; no native cross-venue atomicity,
  automatic transfers, borrowing, replenishment or cross-account margin offsets.
- Fill-time risk/valuation sources must already be available and fresh. The
  common valuation and each execution quote have separate provenance; do not
  refresh an old timestamp or value each account at incompatible local marks.
- Base exits reverse only actual entry inventory changes. The adverse fixture
  removes one entry opportunity and restricts an exit; preserve the successful
  leg and residual instead of pretending joint rollback or completion.
- The two opening ETH holdings create market exposure. Report total NAV and
  opening-inventory MTM separately from incremental trading/fees; a same-facts
  no-trade inventory reference is arithmetic attribution, not another simulated
  account or evidence of alpha edge. Never label the whole NAV move arbitrage PnL.

Both families require full request, stable identity, clock, band, source-row,
fee/loan and risk manifests before future pilot approval. No production contract
extension is authorized by this proposal; a genuine core limitation stops for review.

## Approval B: Implementation And Pure Gates Only

Recommended scope after Approval A/B, with **zero native calls/restorations**:

| Work | Required evidence before any later pilot |
|---|---|
| Focused typed policy/builders | Four full base/adverse requests, correct family spec, immutable sources, only the declared native authority owns finance. |
| Independent loan oracle | Literal draw/sale/accrual/buyback/repay cases; rates and currencies exact; no income from principal, future credit or double-counted interest. |
| Two-account cold oracle | Per-account integer wallets, source FX, fees and common-mark NAV sum; no cross-wallet funding or merged net inventory. |
| Prefix and source gates | Decision suffix mutations, completion/availability rules, stale/missing records, exact price/lot grids and frozen band checks. |
| Feasibility | Minimum lots, fee headroom, shared/local cash, finite credit/capacity and preserved partial/debt states. Include the Stage 1 excessive-band negative regression without repeating its native accounts. |
| Full capture/writer admission | All required semantic groups and valid masks, clocks, principal/interest, empty arrays, requested history and lossless packet roundtrip; literal fixtures are not native-output certificates. |
| Source/resource custody | Qualified core/native artifacts unchanged; explicit request/output/event bounds and actual source readback. Future native oracle must not reuse the no-debt one-account oracle outside its scope. |

Use the existing Python tooling, contracts and exact retained data. Do not rerun
the 407 already-qualified Stage 1 cases unless a changed dependency requires
them; explain the affected roster. No eager endpoint/native import in pure tests.

Proposed code/pure execution cap: 600 seconds aggregate including failed commands,
one worker and one numeric thread, RSS at most 2 GiB, scratch at most 64 MiB,
whole Q121-16.4 retained at most 128 MiB, incremental retained forecast at most
16 MiB, disk reserve 5 GiB plus 512 MiB, available RAM at least 512 MiB. These are
the owner-approved pure limits, not financial permission. Stop on cap/failure, preserve evidence and reconcile;
never reduce assertions, horizons or accounting scope to make a test pass.

Only proposed scratch root:
`.maturin/q121-16-4/attempt-001/scratch/stage2-pure-pytest`.
It is currently absent; no native import staging will be restored for this scope.
Before execution seal a machine admission, source/test roster and protected
original/successor evidence inventory. After terminal workers, use host PID/FD/
maps/cwd checks and exact ignored inactive scratch cleanup, preserving all prior
data/artifacts/receipts/environments. No bulk caches or services are touched.

## Exit And Next Decision

This proposed round can close only code/pure/source/packet gates, not financial
acceptance. After measured output/runtime readiness, separately request at most
eight native pilots (two families x base/adverse x family/generic), with a new
explicit grant. Old Stage 1 ten-session counts and costs are not reusable slots.

Still remaining afterward: admitted shared-account composition, calendar support/
clock disposition, parent Q121-16.4 requirement-by-requirement closure, then
Q121-16.5 and Q121-16.6. Basis/carry activity remains owner-accepted INSUFFICIENT;
options/receipt profiles remain owner-reviewed BLOCKED, not PASS. No optimizer,
HTTP, build, automatic financial retry, CI, push, release or phase transition.

## Actual Preparation Readback

`remaining-admission/stage2-readiness-01/receipt.json` under the retained
Q121-16.4 attempt records `PASS_RETAINED_SOURCE_READINESS_ONLY_NOT_REQUEST_OR_TEST_ADMISSION`.
It rechecks the current qualified code pins, exact candidate/wheel, all 115
original Stage 1 files, the unchanged ten-session tranche, and the selected
source-page receipt/catalog/body hash. Nine distinct confirmed OKX UTC daily
rows for January 2-10 are present and their open/close prices are exactly
representable on the proposed 0.01 grid. The two completed 24-hour pair prefixes
are preserved with row witnesses and exact return fractions, not future outcomes.

This bounded read took 0.990362026 seconds with 28,790,784 bytes process peak RSS.
No endpoint, native import/restoration, test, financial account, network, build,
scratch directory or environment was created. Both former native staging and
the proposed pure-test root are absent, so no deletion or reclaimed-space claim
is made. Retained evidence at this check is 70,500,352 bytes; free disk is
13,957,574,656 bytes with 6,211,115 inodes. These are observations, not an admission
guarantee for a future builder/test/native workload. Delivery clocks, capacity,
credit and rules remain modeled; source rows do not supply executable books.

The separate `custody-supplement.json` verifies all eight current successor
intent hashes and passing account receipts, the original two intents, and all
87 cold-output pins against the final readback digest. It records
`PASS_CURRENT_TEN_INTENTS_AND_COLD_OUTPUT_CUSTODY` in 0.094867637 seconds,
with no native import, test, new account, build or network action. This direct
current-state witness, not an assumed counter, supports the ten-session total.
