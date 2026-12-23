# Q121-09 Queue, Latency And Bar Limits

**Status: OWNER_APPROVED / LOCAL_CONTRACT_GATES_PASS / FINAL_CLEANUP_PENDING.**
Owner approved the recommended contract on2026-11-06 Asia/Saigon. No settings
here change the legacy default. This accompanies the versioned
[replenishment contract](liquidity_replenishment_contract.md).

## Conservative Queue Proposal

Use an explicit risk-averse estimate, not a claim of actual venue priority:
external displayed quantity at the eligible resting price starts ahead; simulated
orders at the same price use deterministic arrival priority. A price change or
size increase loses priority; same-price size reduction keeps priority under the
already versioned lifecycle policy. Accepted/pending-cancel quantity remains
working until its effective cancellation, including late fills.

Eligible aggressor prints remove estimated external queue first, then compete
among own orders against the one shared print budget. Unattributed cancellations
do not improve estimated queue position; a later valid reset explicitly
re-estimates it. Do not invent partial hidden queue rank from L1, `queue5`, a
touched candle or a quote size alone. Native venue policies require separate
historical profile evidence.

This can underfill relative to a live order. Report the assumption, known depth,
missing trade direction/order, reset and sensitivity; do not tune cancellation
allocation against the evaluation outcomes.

Qualify each print against its exact source observation and own-order priority
cutoff, then execute through the shared clock after cancel/expiry boundaries.
Later same-time arrivals cannot use that earlier print or receive ahead-credit
from it. A resting limit requires passive print evidence; only entry/reprice can
act as a new taker. Unsupported reset prices lose their queue estimate, not the
real working order/reservation; the valid new epoch can continue safely.

## Latency Proposal

Reuse the existing causal scheduler and nonnegative exact-ns submit, cancel,
amend and feedback latencies. Each profile declares fixed values or an explicitly
keyed scenario distribution; no random latency is silently introduced. Test
overflow/retrograde scheduling and exact source identity separately.

Actual execution time, exchange availability and client receipt remain distinct.
Zero configured latency does not permit a command before its cause or before
its source observation is known. Supplied recorded execution times retain their
recorded meaning; new modeled matches use actual execution frontiers.

## Bar And Synthetic Path Proposal

Keep the legacy deterministic bar contract explicitly versioned. For a new
participation-based finite-capacity profile, require a declared volume unit and
finite participation in `[0,1]`; zero/missing volume never uses an epsilon to
create fill capacity. Every accepted order shares the capacity for that bar.

Recommended first explicit bounded bar profile: end-of-bar evaluation using
only orders eligible before its close, with ex-post capacity labeled as such.
The final volume/high/low cannot become an earlier strategy observation. This
is not an intrabar queue/path reconstruction or a promise of early fill feedback.

If an explicit latent path is selected, distinguish two cases: a path conditioned
on final OHLC is `BAR_CONDITIONAL`, even if its event objects have timestamps;
a genuinely causal synthetic generator must be independent of unseen source
suffixes and pass the corresponding mutation tests. Do not choose high-first
versus low-first after seeing which benefits the strategy. No default path or
participation number is silently selected; each new profile must declare it.

Joint-factor/basis scenarios must declare shared shocks and actual leg signs;
independent high/low extrema remain stress bounds, not simultaneous realized
liquidation. Observed L1/L2, synthetic paths and OHLC cases retain separate
fidelity/calibration labels and cannot be forced into execution/policy parity.

## Calibration And Claims

Additional impact is off unless a declared profile provides its units,
coefficients, reference, fit cutoff and permitted cohort. Spread/depth already in
fill price is not charged again as flat slippage; native fees remain cashflows.
No live-impact coefficient or confidence claim is inferred from tiny synthetic
fixtures. The owner/data handoff remains required for the relevant qualification.

## Maker priority across fee tiers

A resting buy with a fee-inclusive budget of 202 at 100 can afford one
lot with a minimum fee of 3. If a sibling execution lowers the minimum
to 1, two lots fit. The depth matcher refreshes affected maker sizes
after the depth walk or print completes. An increase rejoins the queue
behind the existing orders and displayed depth at that price, including
when the trade crossed the fee threshold on another symbol in the same
account and quote currency. An unchanged size keeps its place.

A failed FOK adds no volume. A print qualified before the refresh cannot
spend the increased size. No extra snapshot is required before the next
eligible print. This refresh updates queue eligibility. Cash holds and
actual fee postings still follow the financial lifecycle of each order.
Re-run the original input tape when comparing old results across a fee
threshold. A saved historical fill ledger preserves the original fills.

## Spot inventory and queue size

After a depth sweep or a trade print completes, the native matcher
rechecks standing spot reduce-only sales whose spendable base or fee
volume changed. This includes a purchase on another symbol sharing the
same base wallet. A debit in quote or a third currency leaves the purchased
base intact. A posted base rebate adds inventory. An expected rebate
cannot finance the current fill. Positive base fees and the sale itself
share one capacity.

For example, a resting sale for six with two available lots starts with
two eligible lots. Buying four fee-free grows its estimate to six and
moves it behind the existing queue. An unchanged estimate keeps priority.
The replacement slot cannot consume a print already qualified before it
joined. A failed FOK cannot grow the estimate. The matcher still checks
each grant against actual funds and charges the fee for that fill.

Replay the original events from before the inventory change to compare
revisions. Restoring a later checkpoint preserves its historical queue.
Dynamic fee tiers still require a supported completion-price witness.
These rules describe the modeled depth queue, without a venue rank claim.

## Reserve changes without a fill

In the native depth model, suppose the account has eight units of base.
One sale holds four. A second, reduce-only sale for eight can initially
queue four. At effective cancellation or GTD expiry of the first order,
the second sale can queue eight. Reducing the first order to two instead
allows six. This example assumes no fees or debt. The calculation uses
remaining holds after partial fills and includes the actual fee currency.

A change to a working hold applies across symbols sharing the affected
account and currency. The matcher projects the net change in one step.
It does not move cash into a second reservation just to update a queue
estimate. A grant still has to pass the funding check. Keep the original
slot on a rejected amendment or an unchanged estimate. A persistent
decrease keeps priority, and a subsequent increase goes to the tail.
An immediate IOC or FOK attempt that fills nothing cannot turn a temporary
hold into a loss of priority.

A larger slot cannot use a print already qualified before the release.
A delayed trade must also meet the slot's time cutoff. The next eligible
print can reach the new size without a duplicate snapshot. Client feedback
can arrive later. To compare with earlier versions, replay the original
events from before the first affected hold change.

## Simultaneous orders against one wallet

Continue the eight-unit example. After cancellation, another account
joins at the same price behind the eight-unit sale. At the next clock,
two FOK sells each request two units on different symbols. Each symbol
has only one eligible bid lot. Both attempts expire unfilled. A later
three-lot buy print clears one external lot and fills two units of the
older sale. The other account keeps its two units. The same result holds
if two prints at that clock trade two lots and then one.

Queue sizing ignores pending immediate locks across symbol sweeps for
the same account and currency. A partial IOC sale reduces inventory by
the actual execution and any fee charged in base. A GTC remainder still
reserves funds. Actual grants and new admissions always check spendable
inventory. The estimate grants no permission to reuse a pending hold.

Check order IDs, balances and fees per account. A change of seller can
leave aggregate NAV unchanged. Replay from before the simultaneous
admissions when comparing with older runtimes. See the
[competition tests](../../../tests/q12116/test_same_tick_reserve_competition.py).

## Late print during an immediate hold

A delayed trade must pass both the original priority cutoff and the
funding check when processed. In the native spot model, an admitted
IOC or FOK can hold inventory on a second symbol before its own sweep.
If the qualified trade runs first, that hold limits this grant. Only
the amount actually executed consumes the simulated trade volume.
Other eligible makers can still use the unfilled volume of that trade.

For example, a reduce-only seller can queue eight units. A FOK on a
second symbol holds two of those units. A buy trade from time 7 arrives
at 8 with seven lots, one of which clears external depth. The seller
fills six. The next eligible one-lot trade at 12 has three possible
outcomes for the same seller, assuming zero fees and no intervening edits.

| FOK or IOC outcome at 8 | Units left in the wallet | Seller fill at 12 |
| --- | ---: | ---: |
| FOK fails | 2 | 1 |
| IOC sells one | 1 | 1 |
| FOK sells both | 0 | 0 |

A temporary shortfall leaves the original priority intact. A new trade
is required to use released inventory. A second trade processed before
the release still sees the hold. Apply actual base fees as debits and
keep a working GTC reserve separate. Reconcile the exchange effects
before comparing client reports, which can arrive later. Replay from
before the first affected grant when migrating historical simulations.
The [cutoff and restore cases](../../../tests/q12116/test_late_print_reserve_frontier.py)
also cover changes to the remaining order before the fill report arrives.

## Base rebates and the next spot sale

For a working reduce-only spot sale, reconcile the next maker grant
in integer base units. Deduct liabilities and exclude units locked by
other working orders. The current grant must fit before its rebate.
After posting the sale and its signed fees, check the next executable
lot at the resting price using the resulting fee tier.

Suppose one lot contains 500 units and a maker earns one base unit per
lot. A sale of 500 lots consumes 250,000 units and credits 500. With
no further base charge, the next eligible trade can fill one more lot.
A minimum charge of one unit requires 501. With only 500, the remaining
order closes. Splitting one fill into two may incur two minimum charges.
Rebates in another currency leave this calculation unchanged.

On a depth book, any newly eligible size joins the tail after the
current trade has finished. Even if the net wallet change is zero,
the grant consumed queue size. Committed turnover on another symbol
sharing the fee profile can also remove the final affordable lot from
a queued seller. Check the cancellation report and released hold at
the exchange step, then apply the client receipt delay. A temporary
IOC or FOK hold still needs its own settlement before concluding the
inventory is gone.

Replay from before the first affected sale or fee change to recompute
historical results. See the [integer wallet and restore tests](../../../tests/q12116/test_spot_fee_debt_frontier.py).

## Liabilities between spot fills

On the modeled native order route, a working reduce-only GTC or GTD
sale can lose backing while waiting for the next trade. Include the
order's own held base when measuring its spendable units. Subtract
principal, accrued interest and payables from total liquid inventory
to obtain the ownership ceiling. A receivable alone supplies no base.

For example, start with eight units of base and borrow two. Selling
two leaves eight in the wallet, including two borrowed units. At that
point the seller can hold six. Accruing three units of interest cuts
the funded hold to three. Paying the interest reduces cash and the
liability by three together. The next sale can still execute three.
Repaying principal also reduces both sides together. Neither payment
constitutes another charge against net inventory.

When a liability shrinks the backed quantity, the account journal
releases the excess hold at publication. Existing reductions share
the ownership ceiling in active order sequence. Each retained hold
uses the instrument lot and split-fee bound. Immediate holds and
ordinary sales keep their own contracts. Check eligible lots separately
from working leaves. A dormant order has no right to spend held debt.
A seller with an already recorded fill keeps its source-backed working
remainder. Deduct this hold before assigning units to modeled sellers.
A later recorded correction must still finance the full revised remainder.

A direct positive `accrue_payable` fact can be resized by a linked
`correction` with an explicit replacement. Preserve the original ID,
source, economic time, wallet and definition. Advance the revision by
one and use the correction's availability for the replacement.
This applies to standalone facts without attached fees, causation
or reservation. A payment, derived interest or product settlement
requires its own lifecycle. A revision cannot invalidate a prior
reduce-only fill or lower the payable below payments already made.

A larger funded estimate rejoins the depth queue at publication
behind existing peers and displayed depth. It cannot spend a trade
from before the revision. A reduction or unchanged size preserves
priority. Client decisions still wait for feedback. To compare with
earlier versions, replay from before the first affected obligation.
See [the wallet, priority and restore cases](../../../tests/q12116/test_spot_liability_frontier.py).

## One base wallet and two quote currencies

In the modeled native spot profile, a reduce-only seller can use its
own hold plus free liquid base after debt. Compute this on the account
and base currency before applying each instrument's lot size and fee
rules. Deduct principal, accrued interest, payables and other holds
together. Only the queue estimate can disregard pending IOC/FOK locks.
The execution itself must still respect them.

Suppose one wallet owns eight units and borrows two. The first pair
holds six units to sell at 101. The second pair can initially hold two
to sell at 103. After the first pair sells two and a payable of one
accrues, five more units can sell. With no fee in base, the next
eligible trades on the second and then the first pair can fill as follows.

| First order at the exchange | Second pair at 103 | First pair at 101 |
| --- | ---: | ---: |
| Unchanged | 1 | 4 |
| Amended to three total, two already sold | 4 | 1 |
| Canceled | 5 | 0 |

If each first-pair fill costs one unit of its quote currency and each
second-pair fill costs two of its own, the unchanged case credits 604
and 101 respectively. Reconcile each wallet at the applicable FX rate.
A larger slot after release cannot spend a print from before the release.
Historical results can differ by fill price and fee even with identical
total units sold. Replay from before the competing reservations to pick
up the change. See the [two-book tests](../../../tests/q12116/test_shared_spot_quote_wallets.py).

## One asset used as both base and quote

In the modeled native order profile, suppose a wallet owns 12 BTC.
A bid for three ETH at 2 BTC each reserves 6 BTC. After buying one
ETH, 10 BTC remain in the wallet and the bid still holds 4 BTC.
A resting reduce-only BTC/USDT sale can sell at most 6 BTC. Assume
unit lots, no debt, no trading fee and sufficient matching liquidity.

| Event before the next eligible trade | BTC available to the sale |
| --- | ---: |
| A receivable of 3 BTC accrues | 6 |
| That receivable settles | 9 |
| Funding credits 3 BTC and costs 1 BTC in fees instead | 8 |
| Funding debits 3 BTC instead | 3 |

These are alternative paths from the partial fill. A correction changes
the wallet by the difference from the previous payment. Use the exchange
availability clock for the order and the receipt clock for the client's
next decision. A larger resting quantity rejoins the depth queue at the
tail. A trade from before the increase cannot fill that new slot even
if its message arrives later.

For a funding debit, the engine can shrink modeled spot GTC/GTD
reduce-only sale holds in the settlement wallet. It preserves ordinary
holds, recorded remainders and senior claims. If the debit still cannot
be paid, the proposed batch fails atomically. Inspect the pre-failure
wallet and order reservations. This rule covers the settlement asset
and same-currency fee in the example. Keep separate evidence for other
fee currencies or venue-specific liquidation rules. Replay from before
the affected bill or settlement when comparing historical fills.
See the [wallet and order tests](../../../tests/q12116/test_spot_base_quote_competition.py).

## Shared fee currency across spot books

On the modeled native orders route, track principal and fee collateral
separately for each account and currency. Two spot books denominated in
USD can charge the same third token. At admission, budget for the
declared fee on each permitted split. At execution, post the actual
components of that fill. A later order can spend an earned maker
rebate at exchange posting, even while its receipt is in flight.
An earlier order cannot anticipate that rebate.

A funding bill or revision can settle in BTC, charge ETH and use a
fee token in one batch. Check each affected wallet even when the BTC
amount is zero. A debit can shrink a modeled reduce-only spot GTC/GTD
sale and release part of its fee hold. Preserve other commitments and
apply the budget in existing order priority for each asset. A credit
can increase executable quantity. The enlarged slot needs a fresh
eligible trade. Apply the client feedback clock separately.

For example, assume 22 fee tokens and a minimum of one token per fill.
Two sales initially hold fees for 12 BTC lots and 10 ETH lots. After
one ETH lot fills, one token has been charged and 21 remain reserved.
A bill that reduces the backed ETH sale from nine to seven lots frees
two tokens. A two-token charge fits. A three-token charge fails the
whole batch, leaving the wallet and reservations as they were before
the bill. A fee in one currency cannot draw on the reporting value of
another wallet.

Replay from before the first affected bill to compare historical
results. The [shared fee tests](../../../tests/q12116/test_shared_fee_currency.py)
use synthetic balances, fixed FX and declared fee rules. Verify actual
discounts, conversion rules and token availability against the intended
venue profile before applying this example.

## Working orders during locks and transfers

The modeled native order route uses each physical account's liquid
inventory to back a resting reduce-only spot sale. A lock moves free
units out of that inventory. Unlocking them, including cancellation
of an unconverted redemption, restores only the released amount.
A voluntary lock or transfer must fit the available balance after
reserving working orders. Include actual source fees in the same check.

Follow the [transfer contract](../q121-04/financial_operation_spec.md#transfers-and-corrections)
when reconstructing each account. Count outstanding principal once in
the sender's NAV as a receivable. Neither account may spend that claim.
Only a credit moves capital to the destination. A refund restores
the sender's available balance without reversing earlier charges.
Carry event fees are explicit postings. For a fee contingent on success,
supply the actual charge on the successful event. A refusal alone does
not reverse a fee supplied by the caller.

Suppose a wallet has eight units. It locks four and then sells two.
Unlocking three leaves one locked and five eligible to sell. With a
large enough fresh trade the depth book can fill five, just like an
equivalent net maker opportunity. When eligible size grows, the slot
rejoins the queue at exchange availability. An older print arriving
after that step cannot fill it. Keep the client receipt delay separate.
Replay from before the affected cash movement when comparing older
runs. See the [two-account tests](../../../tests/q12116/test_working_spot_transfers.py).

## Opposing transfers and retries

On the native spot order route, give each transfer request its own
identity. Resolve partial credits and refunds against the remaining
principal of that request. Keep the two directions separate even if
the net capital flow is zero. To send newly credited units onward at
the same timestamp, declare the credit as a cause of the new request.
Without that dependency, an earlier request can be refused for lack
of spendable units. Client receipt order does not determine custody.

Consider three sellers A, B and C at the same price. A and B each
receive two units from the other wallet. Both funded sizes grow.
In the depth model, a trade observed just before these scheduled
credits at the same timestamp can still fill C's three eligible
lots. A and B rejoin behind C and must wait for a fresh print.
A credit that leaves funded lots unchanged preserves priority.
A credit after a reduce-only remainder was canceled cannot revive it.
A modeled quote opportunity has no exchange queue rank. Use the
depth model when the order of competing makers matters.

For an exact retry, preserve the original event ID, source, clocks,
claim, amount and fees. Reusing the event ID with another claim fails.
Batch replay reports `duplicate_operations`. For a V2 stream, read
`duplicate_inputs` on each append receipt. It counts new duplicates
in that admission. The initial admission has no append count.
Treat an unavailable stream total as unknown. Compare postings,
balances and fills against a run with each event supplied once.
See the [three-maker tests](../../../tests/q12116/test_opposing_spot_transfers.py)
and the [carry clock contract](../q121-05/carry_contracts.md#identity-and-clock).

## Delayed trades after a depth gap

On the native order route, use the trade time for `economic_at`, the
time the exchange simulation can use the message for `available_at`,
and the client receipt clock for `received_at`. Keep the original
epoch, sequence, trade ID and payload on retry. A sequence break
blocks matching on that symbol. Recovery requires an explicit reset
in a newer epoch. Orders, their remaining quantities and holds survive
the gap unless an effective command or another lifecycle event changes
them. An omitted price needs a new observed level before it can queue.

That omission rule applies to a replacement snapshot. An `absolute`
update sets only the listed levels. If asks show three lots at 100
and two at 101, updating 100 alone leaves both lots at 101. To remove
them, set 101 to zero, apply a delta of −2 there or replace the book
with a snapshot omitting 101. A failed four-lot FOK capped at 100
leaves both levels intact. Probe the second level with a separate IOC
after consuming the first. An IOC capped at 100 cannot reveal whether
101 was deleted.
[Executable examples](../../../tests/q12116/test_fok_depth_omission.py)

A reset retains relative priority for supported prices and estimates
external size again when the snapshot becomes available. Suppose the
snapshot at 27 shows two external lots ahead of two sellers. A trade
from 24 delivered at 28 cannot consume any of this new queue, even
if the input labels it with the new epoch. A subsequent three-lot
trade at 29 removes two external lots and grants the first seller one.
A trade at 27 delivered at 28 can participate if it follows the reset
in source order. At a common timestamp the existing priority cutoff
still excludes arrivals after qualification. A delayed trade can fill
an older order while leaving a younger order untouched.

The model uses queue availability as the earliest eligible time,
including when a snapshot itself arrives late. Keep the source trade
clock intact when adapting a feed. Replaying a historical trade with
a fabricated current time or a new identity can create false fills.
Re-run affected tapes from before the first suspect observation.
A checkpoint with fills already committed preserves those fills.
See the [two-wallet tests](../../../tests/q12116/test_hedge_pool_queue_resync.py).
The [spot bid cases](../../../tests/liquidity_q12109/test_queue_trade_cutoff.py)
also cover a delayed sell that can reach only the older of two bids.

### Fee-inclusive spot bids after partial fills

In the native spot depth model a resting bid can have positive working
quote demand and zero executable lots. Size the queue from the remaining
budget after each fill, including the fee charged on that fill. A later
trade skips an order that cannot afford a lot and can reach the next bid.
No cash is held for an untradeable remainder. The owner can still cancel
or amend it.

For example, two lots at 99 cost 199 including a minimum fee of one.
Amending the total budget to 398 leaves 199. That buys two lots in one
fill. If the next trade instead supplies one lot, it costs 100, leaving
99. An increase to 399 can fund one more lot if 100 is free when the
amendment takes effect. An increase to 498 needs 199 and fails with
only 100 free. The old 99 remains editable after rejection. A pending
transfer can change the outcome. Check free funds at the effective
clock and expose the decision to the strategy only at receipt.

When restoring older checkpoints, the matcher discards a stale queue
slot for such a remainder without spending any trade volume on it.
If an earlier run already canceled that bid on the next trade, replay
from before the cancellation to reconstruct subsequent decisions.
See the [spot bid transfer and revision tests](../../../tests/q12116/test_spot_bid_transfer_revisions.py).

### Re-entering after a fee change on a different symbol

Check the committed fee volume for the account and quote currency
when a resting spot bid is too small for another lot. For example,
a budget of 204 buys one lot at 100 for 103 including the minimum
fee. The remaining 101 cannot buy another lot until the fee falls.
A fill for 101 on a second symbol brings the combined turnover to
201. If that changes the minimum fee to one, the remaining budget
can buy a lot at 100. A failed FOK contributes no turnover.

The newly eligible bid joins behind existing orders and displayed
size. A print qualified before the new slot cannot spend it. A late
print must also satisfy the source time cutoff. Check the actual
reservation separately. A change in executable size alone does not
lock the newly affordable amount. A transfer or another order can
still use free funds. The fill must pass a fresh cash check and a
rejection leaves the unused volume for the next eligible maker.

For a pending edit, use the cumulative budget and the fee in force
at the edit's effective time. A rejected increase leaves the earlier
revision in force if the order is still working. A cancel receipt
after full execution cannot undo the fill. See the
[cross-symbol tests](../../../tests/q12116/test_cross_symbol_bid_reentry.py).

### Scheduled fees and resting makers

In depth replay, a predeclared fee revision can change the size a
maker can afford even when turnover stays constant. Both clocks must
have reached the revision. For example, a rate effective at 7 and
available at 8 can affect a maker at 8. A print sourced at 7 and
delivered at 9 cannot fill a slot first acquired at 8.

With a fee-inclusive budget of 204, a fill at 100 and a minimum fee
of 3 leave 101. A new minimum fee of 1 makes a second lot affordable
without a fresh book snapshot. Size growth joins behind existing
makers at that price and displayed quantity. Unchanged size keeps
priority. Apply intervening revisions in order, since leaving and
rejoining can change priority even when the final fee is unchanged.

Queue eligibility alone creates no new hold, client report or fill.
Actual execution still checks the wallet, including base fees on a
reduce-only spot sale. These are modeled queue rules. See the
[schedule and restore tests](../../../tests/q12116/test_fee_schedule_maker_clock.py).

### A new epoch is not enough when the tick or price band changes

In native depth replay, use both the source time and the time the
exchange model learns the new rules. For example, a tick change
effective at 7 and known at 8 cancels the working leaves at 8. A
reset observed at 6 but delivered at 9 cannot establish executable
depth, even if every price fits both grids and the epoch increased.
A snapshot observed at 7 can establish it when received at 9 if the
normal reset, sequence, age and price checks pass.

A pre-change snapshot, absolute update or delta that would publish
depth under the new rules instead invalidates executable depth for
that symbol. Keep the historical observation for audit. Recover with
a valid higher-epoch reset. A replay of an already processed sequence
cannot refresh the book. An alias alone does not move the price
cutoff. The fee schedule still has its own effective and availability
times. Rebuild an older checkpoint from a safe prefix if it exposes
a book or fills authorized by stale depth. See the
[collision tests](../../../tests/q12116/test_definition_fee_collision.py).

### Client depth after reconnect

On the native event-driven orders and strategy routes, keep each
instrument's source epoch, sequence, observation time and delivery
time. A reset establishes a new client book only when delivered.
The client sees advertised size. Matching also deducts consumed lots
and checks age, queue priority and available funds.

For example, a reset processed at 5 and received at 6 displays three
asks at 100. If an older epoch's gap from 3 arrives at 9, a client
BBO decision at 10 can still reference 100 with age 5. A gap processed
*after* the reset blocks that book once delivered, even if both
source timestamps are 5. The exchange dispatch order breaks the tie.
A missing predecessor in the current epoch still needs a new reset.

A second envelope repeating the same depth identity and payload cannot
advance the first receipt, renew freshness or replenish depth. A trade
ID repeated on a new sequence advances the sequence once without
spending the print twice. Keep original clocks and identities on retry.

A gap leaves resting holds in place. If two IOC orders share the last
101 units of quote, the first can hold 100 plus a fee of 1 before its
expiry. A simultaneous peer can be denied for insufficient cash.
A later submission can use the released funds.

For an older checkpoint rejected for a superseded receipt or a depth
publication count mismatch, replay from before that receipt or before
the retransmission was scheduled. If needed, restart from the original
input. Restoring an account cannot recreate a missed client decision.
See the [receipt, budget and restore tests](../../../tests/q12116/test_reconnect_receipt_depth.py).

## Resting orders and shared fee collateral

In the [wallet example](../../../tests/q12116/test_cancel_revision_wallet_order.py)
a resting ETH sale locks three fee tokens. A one-lot fill consumes one,
leaving two locked. A scheduled bill consumes the last two free tokens.
With the cancellation already pending, a one-token refund and an effective
cancel both available at time 8 leave three tokens for a new BTC sale at 8.
Moving the cancel to 9 leaves just one at admission. A scheduled debit at
8 runs before a cancellation effective at 8 and cannot borrow that release.

The zero-rate minimum applies per fill. The new three-lot sale needs cover
for three separate prints. If it fills in one print, the wallet pays one
token and recovers the other two. Check available and reserved quantities
both before and after execution, even when terminal NAV agrees.

## A touch, a print and a queue rank

In the [one-sided snapshot example](../../../tests/q12116/test_snapshot_touch_after_taker.py),
a passive order starts with no displayed level on its own side at its limit.
A later quote on the opposite side can touch that limit. Even a subsequent
aggressor print there cannot establish the missing queue rank. The order
keeps its reservation. In the control with one external lot already visible
ahead, a print of one, two or three lots fills zero, one or two lots of
the resting order. This check includes a rejected crossing post-only order
and a two-lot IOC that consumes the original opposing depth. Replay the
snapshot sequence as well as the trade sequence when diagnosing a missing fill.

### Post-only checks at arrival in the native depth model

For a new post-only order, a price change or a size increase, the engine
checks the eligible book when the revision reaches admission. With
[synthetic group STP](../oma/oma-07-report.md#synthetic-group-stp-and-the-fok-transaction),
a crossing maker from that group can block admission even if the maker
joined after submission. An IOC or FOK awaiting its matching step cannot
rest. The matching step continues to use price and accepted priority.

A same-price reduction on an already resting maker keeps its place and
releases the excess reserve. A newer quote through the limit does not
by itself execute that order or make the reduction a new taker. An
unsuccessful aggressive amendment keeps the previous revision and hold.
Use prints and the declared queue model to establish eligible passive
fills. These rules describe simulated depth and do not establish actual
exchange queue position.
