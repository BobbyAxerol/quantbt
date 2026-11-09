# Remaining Families: Conditional Pilot Admission Proposal

Status: **PREPARATION_APPROVED / FINANCIAL_EXECUTION_NOT_AUTHORIZED**.
Current continuation: [Stage 1 code/pure gates PASS](STAGE1_PURE_REPORT.md),
then [two inactive native cases reconciled, six NOT_RUN and scope stopped](STAGE1_NATIVE_REPORT.md).
The [price-band successor amendment](STAGE1_BAND_SUCCESSOR_PROPOSAL.md) is not approved.
The original machine proposal/source-week pins retain their historical bytes.
This is within Q121-16.4, not a new phase or release. The owner accepts the
[completed tranche](LONG_CAMPAIGN_REPORT.md)'s basis/carry activity shortfall
without retuning and authorizes preparation only. No optimizer or completed
financial study is repeated. Read the [machine proposal](remaining_family_proposal.json),
[spot source review](REMAINING_SPOT_SOURCE_REVIEW.md),
[native contract review](REMAINING_NATIVE_CONTRACT_REVIEW.md) and
[calendar review](REMAINING_CALENDAR_SOURCE_REVIEW.md).

## Actual Work Remaining

| Family | Source/engine position | Proposed next gate |
|---|---|---|
| Stat pair | BTC/ETH spot prices retained; core has explicit base borrowing. Old derivative-pair fixture is a different recipe. | Base-loan/interest/sale/buyback oracle plus exact lot/fee/risk/clock bindings. |
| Shared basket | ETH/BTC/SOL spot prices retained; one shared native wallet and three real instruments. | Fixed40/30/30notional weights, native reserves/priority, missing-leg/residual oracle. |
| Triangle | Genuine BTCUSDT/ETHBTC/ETHUSDT prices retained; sequential resource packages exist. | Actual output-currency/fee-inclusive resource sizing, lot dust and no artificial atomicity. |
| Prefunded cross-venue | Binance hourly/OKX daily ETH quotes retained; two physical accounts supported. | Common valuation clock and daily cadence, separate local cash, single-account plans. |
| Dated calendar | Actual September/December overlap exists; two other near months are monthly, not quarterly. | Lot/multiplier/USDC bindings; through-expiry availability/payment convention remains unresolved. |
| Shared composition | Existing one-account/multi-plan runtime, not aggregation of standalone accounts. | Global resource/hedge priorities, attribution/ownership and shared-reservation conflicts. |

These are source/contract readiness statements, not newly qualified requests or
pilot results. Per-family request/output counts remain unknown until builders
and pure expected traces are complete. Do not use the old two-currency/one-perp
oracle to certify other products, base debt, three-currency cycles or accounts.

## Shared Proposed Contract

Use the existing native-currency request and family facade, comparing generic
`event_driven` with the same exact request/policy/retention. Rust owns account,
orders, fees, reservations, funding, debt and claims. Python may read committed
facts and stage policy intents; independent cold arithmetic is not a second
live account engine. No public endpoint/default changes are proposed.

For non-calendar pilots, net opening capital20,000USDT, maximum order notional
2,000USDT before fees, base fee0.0004, modeled slippage0. Fees are additional
cash obligations and must be reserved; budgets are not silently fee-inclusive.
Loan caps, local wallets and projected hedge commitments never become income
or spendable cash. USDT reporting uses its own unit, not an assumed USDpeg.

Proposed modeled currency quanta are1e-8USDT/BTC/ETH/SOL, half-even money rounding.
Quantity grids and price grids must be frozen **per binding** after exact source
representability checks; no universal grid or nearest rounding. Calendar uses
its distinct USDCnumeraire and actual0.001ETHlot/0.25USDCprice step, multiplier1.
Historical fee/rule/credit availability is modeled, not inferred from bars.

| Proposed modeled spot binding | Quantity per lot | Price per tick | Quote currency |
|---|---:|---:|---|
| BTCUSDT |0.000001BTC |0.01USDT/BTC |USDT |
| ETHUSDT / OKX ETH-USDT |0.0001ETH |0.01USDT/ETH |USDT |
| SOLUSDT |0.001SOL |0.0001USDT/SOL |USDT |
| ETHBTC |0.0001ETH |0.00000001BTC/ETH |BTC |

These are proposed simulation grids, not historical venue filters. Every selected
source price must represent exactly; a failure blocks admission for explicit
grid review, never a silent price rounding. Quantity always floors to the lot.
Supplied baseline gross-risk profile IM100%/MM5%uses actual assets/liabilities,
fresh allowed FX/marks and explicit no-extra-credit constraints; this does not
claim venue liquidation/tier fidelity. Debt/risk currency units are per binding.

Proposed small-pilot envelope: at most128orders/32reports each,16package plans,
10,000clockevents and V1capture no more than12,000snapshots/1,000,000cells.
Builders must prove an actual upper bound including callbacks/feedback/financial
nodes before launch; these caps are not an output-count certificate. Any excess
returns for review, without switching silently to the larger V2budget.

No new data: bounded parsing of retained sources only. A bar is a price source,
not BBO/mark/depth/fill truth. Modeled opportunities need explicit provenance,
age, capacity, side, latency and one-run shared depletion. Whole future high/
low/volume is never exposed before interval completion. Invalid/stale valuation
is invalid, not zero/forward-filled; pending obligations survive the horizon.

## Recipe And Clock Details To Approve Before Pilot

### Pair: Borrowed Spot Short Is Not A Perp Shortcut

Fixed week3..10January2022; prefix lookback24hours, compare the two completed
spot returns. Long laggard/short leader,1,000USDTnotional per leg, supplied
notional ratio1, no fitted beta/cointegration. Decision3January00:00+1ms,
entry01:00, exit10January01:00. Do not spend the leader's requested borrow.

Per base asset, freeze a finite capacity equal to2,000USDT divided by its
declared opening price, rounded down to its currency quantum; draw only the
required representable sold quantity. Rate5%simpleActual/365, no capitalization;
interest is owed in the **borrowed base currency**, marked with that currency's
current permitted FX. A long sale/short buyback must use actual fills, fees and
remaining principal/interest; partial buyback retains base debt. Repayment comes
after available buyback inventory, never from projected quote PnL.

Oracle: draw cancels cash/debt in NAV; sale converts actual base to quote but
leaves debt exposure; interest is expense once; buyback/repayment extinguishes
actual principal/interest. Literal rates, quantum rounding, partial legs and
insufficient base for repay are required before any financial run.

### Basket: Shared Resources, Not Three Standalone Equity Curves

Same fixed week and hourly clocks as pair.2,000USDTtotal notional, ETH/BTC/SOL
weights40/30/30; immutable priority ETHthenBTCthenSOL. Fees reserve from the same
20,000wallet; no pro-rata promise, unlimited credit or silent weight renormalization.
Missing constituent blocks new cycle, not the valuation/exit of surviving assets.
Old-cycle actual inventory exits before incompatible new entry; unsold assets,
cancel-pending orders and cash reservations remain visible.

Oracle: native integer wallet changes plus actual inventories valued with
per-asset FX, reservation continuity and allocation error versus requested
weights. Test the last available cash counts, partial fill and missing/stale leg.
Do not substitute actual quote-volume or aggregate Sharpe for these checks.

### Triangle: Three Actual Prices And Net Received Resources

Same fixed week, one decision per day at00:00+1ms, first execution01:00.
Direction fixed USDT->BTC->ETH->USDT,200USDTinitial budget. Use BTCUSDT,
ETHBTCandETHUSDT, not a synthesized direct cross. Three leg opportunities have
explicit increasing execution/received clocks; no claimed venue atomicity.
Proposed clocks are01:00,01:00+1ms,01:00+2ms using their exact01:00source opens;
availability is modeled at01:00and maximum price age2ms. Do not refresh economic
timestamps to each downstream action or use a later candle's prices/volume.

Each downstream `PackageResource` references positive **net available output**
of its predecessor in the matching currency. Native resource-funded buys with
quote-paid fees need `quote_fee_inclusive` or admissible fixed-lots sizing;
do not pass a fee-exclusive notional demand equal to the entire resource.
Allocate once, deduct actual debits, preserve dust and bounded retries; no new
liquidity/credit when partial output is insufficient. No forced profitable cycle.

Oracle: every leg's actual input/output/fee currency, half-even counts, fractional
resource cap, lot-floor and terminal unswept currencies. Required adverses include
partial predecessor, delayed availability, repeated snapshot and exhausted budget.

### Cross-Venue: Resolve Two Existing Mismatches Before Any Run

**Cadence:** OKXdata is daily, not hourly. Proposed control uses each completed
UTCday's two venue closes, decision at next midnight+1ms, execution at the
following midnight's actual daily open. This intentionally adds a full day of
latency; it is not an invented01:00OKXquote or an upsampled observed book.
Example:2January's closes decide3January00:00+1ms, execute4January00:00.
Daily last-entry/exit clocks and7daypilot count must be sealed before execution.

**Valuation:** native financial FX is per currency, not per account. Propose a
single caller-supplied Binance ETH/USDTvaluation for both accounts, distinct from
each venue's execution quotes. Each account starts with1ETHand quote cash
`10,000 - common opening ETH value`; net total NAV20,000. This prospectively
clarifies the old draft's "own opening ETH value", which would not reconcile to
20,000under one shared FX when venue prices differ. No prior receipt changes.

Buy0.01ETHon cheaper lagged venue/sell0.01on dearer, limited by each account's
actual cash/base; no cross-account borrowing/netting/transfer. Each package has
one account; coordinate separate plans under the same native owner without
cross-venue rollback. A failed leg leaves the successful leg/residual intact.
Oracle: reconcile each wallet/fee/exposure, then aggregate using the same supplied
FX. Never add local-mark account values to a different common-mark total.

### Calendar: Do Not Substitute A Pre-Expiry Exit For Settlement

First eligible quarterly pair is September/December2026. Follow the
[separate review](REMAINING_CALENDAR_SOURCE_REVIEW.md), not a continuous-contract
alias. The proposed entry direction long-near/short-far and actual-fill hedge
need explicit entry/last-trade clocks and bounded modeled capacity. A
pre-expiry-only pilot may verify the two positions but receives no settlement
certificate. Through-expiry pilot remains blocked until the owner approves a
disclosed modeled fixing-publication/payment profile or supplies real clocks.
Do not automatically pick a delay, use a last close for fixing, force the far
hedge flat or call the monthly October/November windows quarterly cycles.

### Shared Account: Coordinate Policy, Not Frozen Standalone Tapes

Fixed week, one20,000wallet; combine2,000carry and2,000basket notional ceilings.
Supplied policy priority closes old obligations first, then carry, then basket.
All see the same actual currency/reservation state. If both touch ETH, the native
wallet is fungible/netted; sleeve IDs do not create hedge inventories or isolated
collateral. Track allowed actual-fill/order ownership for intent attribution,
not a separate Python cash/NAV account. If ownership cannot be reconciled, sleeve
PnL is unavailable rather than fabricated.

Oracle: full shared-account resources/debt/UPL/fees, order lineage, last-currency
contention and residual state. Include literal nonflat opening plus existing
debt/reservation controls with explicit opening/accrual clocks. No sum of two
independent20,000accounts, shared mutable state across counterfactual runs or
hedge mandates that each try to neutralize unrelated sleeves silently.

## Proposed Test Ladder And Budget, Not A Grant

1. Freeze per-family request/identity/unit and permitted source manifest. Complete
   literal independent golden/adverse traces and pure prefix/age/fee/reservation
   tests; an implementation needing new core capability stops for scope review.
2. Build request envelopes and exact output/event bounds without execution. Reuse
   the lossless writer, but qualify every new semantic group/empty optional
   array; no reuse of the two-currency oracle outside its contract.
3. Separate owner approval before native restore/pilots. Proposed stages: basket
   andtrianglefirst;pair/cross-venuenext;sharedcomposition/calendaronly after
   dependencies/clock decisions. Do not launch all families opportunistically.
4. Per admitted family propose4runs: base family/generic pair plus a fixed adverse
   family/generic pair. The latter is explicitly modeled conformance/fault
   coverage, not an extra profitable-alpha trial. Maximum24new sessions if all
   six families are separately admitted; blocked cases are not spare retries.
5. Proposal budget: one worker/numericthread, RSS2GiB,120seconds/run,
   3,600secondsaggregateincluding preparation/qualification/cold checks,
   scratch64MiB, entire16.4retained128MiB(target96MiB), at most32MiB incremental
   forecast, diskreserve5GiBplus512MiB, RAMavailable512MiB. No extra environment,
   build, HTTP, optimizer or automatic retry. Actual pilot runtime/output must
   be measured before any longer campaign is proposed; these are caps, not ETA.
6. Scratch would be exact verified nativeV2import and a separately registered
   remaining-family pytest root, removed after host-owner checks. Neither is
   created by this preparation; all prior wheels/evidence/data stay protected.

## Exit And Owner Decisions

This preparation can close only when source/units, conditional clock/risk
decisions, independent oracle work and proposed pilot limits are explicit and
all historical evidence is preserved. It cannot close a financial acceptance
gate. Ask the owner to approve actual recipe semantics and implementation/test
budget first; pilot launch additionally requires their source/output/accounting
gates PASS. No long24monthrepeat is authorized by a short pilot.

Whole16.4still needs required-family evidence or explicit owner-reviewed
BLOCKEDdisposition. The accepted basis/carry8/20shortfall stays INSUFFICIENT;
economic outcomes are not retuned.16.5/16.6remain gated; no CI/push/release.

## Actual Preparation Receipt

`remaining-admission/preparation-01/receipt.json`under the retained attempt root
records`PASS_SOURCE_CONTRACT_PREPARATION_ONLY`:1,493prior source/evidence hashes
match,28Markdown link/anchor checks PASS,1.127197seconds cold verification,
49,491,968bytes peakRSS. No test/native import/finance/build/network/optimizer
run occurs. Retained57,331,712bytes, available disk14,035,435,520bytes at check;
no new scratch or environment is created and both former registered roots stay
absent. No deletion/recovery is claimed in this source-only round.

The six recipe/budget rows remain **proposals**. This receipt verifies custody
and preparation consistency, not constructed-request validity, financial
accounting, executable pilot admission or whole16.4PASS. Historical claims and
the completed9run receipts are unchanged.

### Selected-Week Source And Tick Check

Within the already approved source/units preparation, a separate standard-library
cold inspection verifies the fixed3..10January2022pilot's original ETHUSDT,
BTCUSDT, ETHBTCandSOLUSDTJanuary archives. The four archive/checksum/member
identities match;445,938CSVbytes are decoded only in RAM. The selected hourly
lookback/action/valuation window has no missing or irregular rows. All32action
open prices (8per binding) represent exactly on their proposed tick grids;
there is no rounded or substituted source price.

Receipt:`remaining-admission/source-week-01/receipt.json`;11source/proposal
files pinned,72role rows retained with original ordinal/row hash and explicit
modeled information clocks,0.156264seconds/23,289,856bytes peakRSS. Full OHLCV
remains custody-only where not permitted at action time. No source volume is
used as hypothetical fill capacity. No PnL/return or favorable-week selection
is computed; the week was frozen before this inspection.

The small role manifest is **not** a complete native mark/valuation event tape,
typed request, price-availability observation, full financial fixture or native
pilot gate. Builders/oracles/pure tests remain unstarted pending Stage1approval.
No software test/native import/finance/build/HTTP/scratch is performed; registered
old scratch remains absent, no deletion. Retained at this check57,389,056bytes,
still below96MiBtarget/128MiBcap. Every earlier receipt stays unchanged.
