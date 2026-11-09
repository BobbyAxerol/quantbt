# Stage 2 Pair And Cross-Venue Pure Qualification

Status: **PASS_STAGE2_PURE_LOCAL_NOT_FINANCIAL**.
Date: 9 November 2026, Asia/Saigon. Q121-16.4 remains open.

Current-source continuation: [decision-provenance followup](STAGE2_PROVENANCE_FOLLOWUP.md)
adds the missing first-endpoint witness and closes with **220 tests**, four
unchanged financial payloads and a fresh cleanup/readback. The 215-test tables
and resource totals below describe the initial round, preserved as history.

## Scope And Authority

This implements the owner's approved [Stage 2 contract](STAGE2_PURE_PROPOSAL.md)
and [machine limits](stage2_pure_admission.json), following the
[unified plan](../../../upgrade/implement.md#q121-16-4) and its linked detailed
guide. Only focused research tooling, tests and documentation change. Public
endpoints, Python/Rust financial authority, accounting and the qualified native
wheel are unchanged. This is not a native pilot, market-calibration receipt,
long-horizon economics result, or completion of Q121-16.4.

The initial affected roster is nine Stage 2 test modules, **215 tests**. The previously
qualified 407 Stage 1 cases are not rerun or added to this count. Component
custody checks all **781** qualified core/Rust source files against their build/
regression receipts. Five existing generated `egg-info` files are separately
hashed, not represented as runtime code certified by those historical receipts.
New tooling has its own current-source qualification.

## Registered Requests

Four complete canonical requests, family specs, callback configurations, source
views and fingerprints are retained before any future financial execution.
Market clocks below are UTC; availability/rules/credit/liquidity are modeled.

| Component | Borrowed Spot Pair | Prefunded Cross-Venue |
|---|---|---|
| Decision | 3 January 2022 00:00 +1 ms, completed 24-hour returns | Same cutoff, completed 2 January closes |
| Direction in retained prefix | Long BTC, short ETH | Buy Binance ETH; sell OKX ETH |
| Entry | 3 January 01:00; borrow available before short sale | 4 January daily open; modeled receipt +2 ms |
| Exit | 10 January 01:00; actual debt/inventory callback +1 ms | 10 January daily open; actual inventory callback +1 ms, quote receipt +2 ms |
| Opening | One account, 20,000 USDT | Each physical wallet: 6,171.73 USDT +1 ETH; common ETH mark 3,828.27; total NAV 20,000 |
| Financing | Draw 0.2612 ETH; finite capacity 0.52242919 ETH; simple 5% Actual/365 | None; no transfer, borrowing or cross-wallet cash offset |
| Sizing | 1,000-USDT prefix budget per leg; actual notional is not asserted equal | 0.01 ETH per entry; exits bounded by actual local inventory delta |
| Fees/bands | Quote-paid 0.0004; frozen 125%-prefix price bands | Same fee/band convention, separate venue instrument identities |
| Base/adverse | Four/three modeled opportunities; adverse limits sale and omits buyback quote | Four/three opportunities; adverse omits one entry and limits exit capacity |
| Carry events | 346 | 168 |
| Request bytes, base/adverse | 120,395 /120,107 | 61,415 /61,125 |

The pair callback reads received available base, principal and interest, then
ceil-to-lot buyback within a frozen fee-inclusive 2,000-USDT bound. Native owns
the loan, sale, accrual and partial repayment; unsold inventory/debt is not erased.
The cross-venue callback reverses received local ETH changes, uses only that
wallet's cash, and preserves lot dust/residuals. No policy keeps a shadow ledger.
Both reject unknown balances, pending reservations and missed decision clocks.
Each run receives a fresh mutable strategy instance.

A tied prefix abstains **before financial-request creation**, with an explicit
reason. Existing native package schema rejects empty plans; no dormant fake
trade or core extension was introduced to disguise that limit. The four retained
real-prefix cases are active and structurally valid; they do not certify the
runtime execution of a no-trade family request.

## Tests And Independent Witnesses

| Test Group | Passed | What Is Checked |
|---|---:|---|
| Pair structural/resource admission | 5 | Exact request identity, fixed bands, budget and full capture bounds |
| Retained daily sources | 9 | Exact nine-day roster, confirmation, decimal/timestamp validity, suffix isolation |
| Pure execution guard | 11 | Zero-native roles, scope/budget, sticky import/network/process denial |
| Base-loan arithmetic | 23 | Actual sale, unsold base, explicit accrual, rate changes, partial repayment, rounding, stale/future rejection |
| Cold packet fidelity | 79 | Seven buckets, two unpooled accounts, masks, offsets, exact bits/header/metadata, corruption and missing columns |
| Pair policy | 14 | Finite base credit, actual debt buyback, immutable prefix, adverse case, fresh state |
| Source qualification | 2 | Current roster and exact source-versus-historical-receipt reconciliation |
| Venue policy | 54 | Daily clocks, common FX, local cash/fees, actual partial exits, account identity and future mutation |
| Two-wallet arithmetic | 18 | No cross-wallet funding, common-mark NAV, opening inventory attribution and residuals |
| **Distinct Current Cases** | **215** | **0 failures, errors or skips on final source** |

Two examples demonstrate the meaning of the cold oracles, not market outcomes:

- Literal loan: draw 100 base, sell 60, accrue 5 base over a year, buy back 20
  at 80, repay available 60 interest-first. Remaining principal is 45, not zero;
  NAV is 20,800. Principal is not income and repayment does not charge interest
  twice. The tests also show per-event half-even rounding can differ from one
  terminal recomputation; the oracle does not aggregate those intervals.
- Literal two-wallet case: total opening NAV 20,000; common ETH mark rises from
  3,000 to 3,100 while supplied 0.01-ETH buy/sell fills occur at 3,000/3,010.
  Terminal NAV is **20,200.07596**, of which **200** is opening-inventory MTM
  and only **0.07596** is incremental trading PnL after fees. The whole NAV
  increase must not be labeled arbitrage profit.

The wallet arithmetic oracle is explicitly available-only. Nonzero debt,
reservations, locked assets or claims are refused rather than ignored; the loan
oracle and seven-bucket packet witness have distinct scopes. Binding these
witnesses to actual native output is still required before financial acceptance.

## Writer And Output Admission

Two hand packets retain all 24 history buffers, empty derivatives, all seven
wallet columns, exact integer/dtype/order/NaN-mask sentinels, headers and lexical
request/policy bytes. Ten content-addressed blobs total **7,828 bytes**;
packet/manifests total **24,494 bytes**. Cold readback verifies original request,
spec, policy, hand-packet manifests/blobs and retained source hashes.

Conditional on the cumulative 10,000-event clock ceiling, each request has a
10,010-snapshot bound, fitting its explicit 12,000-snapshot V1 capacity:

| Family | Cells | Numeric History Bytes Per Run |
|---|---:|---:|
| Pair | 70,070 | 4,554,582 |
| Cross-venue | 80,080 | 4,844,872 |

The proposed eight future runs therefore have a **37,597,816-byte numeric-history
bound**. This excludes orders, packages, strings, manifests and source pins;
it is neither an actual output size nor a complete financial writer admission.
Compression has not been used to assume that arbitrary native output will fit.

## Execution Journal And Custody

All receipts are create-only under
`.maturin/q121-16-4/attempt-001/stage2-pure/`.

| Receipt | Outcome | Charged Seconds |
|---|---|---:|
| `commands/tests-01` | FAIL retained: negative custody test expected a later refusal; 214 passed | 8.243352 |
| `commands/tests-02` | 215 passed before source-scope clarification | 7.400669 |
| `commands/preflight-01` | FAIL retained: generated metadata absent from older runtime receipt | 4.051056 |
| `commands/tests-03` | Final 215 passed | 7.531528 |
| `commands/preflight-02` | Four full requests and cold witness gate PASS | 3.585892 |
| `cleanup-01` | Host-verified exact scratch cleanup PASS | 3.281032 |
| `readback-01` | Current-source cold reconciliation PASS | 2.299596 |
| **Aggregate Through Readback** | Includes failed rounds; no budget reset | **36.393126 /600** |

The two failures are not renamed PASS. The first correction changes only the
negative test's expected early exception. The second distinguishes generated
packaging metadata from unchanged runtime sources; newly changed/added runtime
files still fail qualification. Final source, custody and roster remain sealed.

Sampled qualification peak process-tree RSS is **154,234,880 bytes**, including
failed rounds; scratch peak is **6,021,120 bytes**. One guarded child runs at a
time with numeric pools configured to one thread. This is a resource observation,
not a financial performance or speedup benchmark.

All 115 original Stage 1 files, all eight successor intents, old intent ledgers,
87 predecessor cold pins and the exact native wheel remain unchanged. The wheel
SHA-256 is `0554d6dedfcd4238155fb5ffe5103e792b3b9c816947b08561bf95ed4bbc244c`.
No previous financial run is repeated and no session allowance is reset.

Cleanup checks **169 host PIDs/3,889 protected files**, with zero busy owners or
hash mismatches. Only the [registered scratch](STAGE2_PURE_INVENTORY.md) is
removed; observed free-space change is **+8,925,184 bytes**, not an asserted
directory-size recovery. Readback subsequently checks 178 PIDs/3,891 files.
At that snapshot retained evidence is **73,543,680 bytes**, scratch zero, free
disk **13,921,316,864 bytes**, free inodes **6,210,919**. No environment, service,
source, data, artifact or failed receipt is removed. See the
[cleanup receipt summary](../../maintenance/Q121_16_4_STAGE2_PURE_CLEANUP.md).

## Exit And Remaining Work

**This approved code/pure round is complete in its stated scope.** Financial
execution, public-route parity, actual native output/accounting and runtime
capture completeness remain **NOT_RUN**, not PASS. New native sessions/imports/
restorations, HTTP, builds, optimizers, CI, push and release all remain **zero**.

Next proposed owner decision, still within Q121-16.4: prepare actual-output
oracle/writer/cold-consumer integration and verify restoration of the same wheel;
only after preparation gates pass, run at most **eight** new short pilots
`pair/cross-venue × base/adverse × family/generic`. Prospective limits are one
worker/thread, RSS 2 GiB, scratch 64 MiB, whole-phase retained 128 MiB, disk
5 GiB +512 MiB reserve/forecast, RAM available 512 MiB, 120 seconds/run and
1,200 seconds aggregate including preparation/failures. No automatic financial
retry, build, HTTP, optimizer, CI/release or Q121-16.5. These are proposed limits,
**not an approved launch grant**; full output forecasting must pass first.

Shared-account composition, calendar source/clock admission and parent 16.4
closure remain later work. Owner-accepted basis/carry activity stays INSUFFICIENT;
options/receipt source/lifecycle targets remain BLOCKED. Q121-16.5/16.6 are still
sequentially waiting, not activated by this receipt.
