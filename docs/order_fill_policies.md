# Order Fill Policies

QuantBT separates signal sizing from order execution.

## Candidate Native Package Coordination

The Q121-11 opt-in source candidate uses
`FinancialReplayRequest.order_bundle.package_bundle` on the existing native
financial `event_driven` route. It coordinates trade/carry nodes and actual
available resources in one account authority; it does not change legacy fill
defaults. See the [package contract](upgrades/q121-11/package_graph_spec.md) and
[atomic/RFQ boundaries](upgrades/q121-11/atomic_transaction_boundaries.md).
Modeled firm quotes are not observed venue RFQ/native-spread certification.
This is not an announcement that the published native wheel supports the new
schema; capability checking rejects older wheels rather than silently falling back.

## Legacy Single-Symbol Engine

`BacktestEngine` converts `Position` into target units according to
`hedge_type`, then executes target-unit changes at close.

Sizing modes:

- `signal_notional`: freeze units on signal transitions;
- `%_equity`: dynamic target from live equity, allocation percentage, and signal;
- `notional`: rebalance to the same notional each bar;
- `unit`: fixed unit count from the first bar;
- `dca_ladder`: structural grid levels with High/Low limit simulation.

## Native Event Backend

`NativeEventBackend` and `BacktestEngineV2(backend="native_event")` consume
explicit `OrderIntent` records.

Phase 30 adds `OrderCommand` as the lifecycle-v2 contract. `OrderIntent`
remains the stable immediate-place shorthand used by existing endpoints.
`OrderCommand` can express place/cancel/replace/amend/cancel-all, parent-child
activation, OCO groups, stop trigger fields, reduce-only flags, and GTD expiry.
Use `NativeEventBackend.run_order_commands(...)` or
`QuantBTEndpoint.native_event_lifecycle(...)` for the opt-in v2 lifecycle route.

Rules:

- market orders use the observed close. A carried close can mark positions;
  an unobserved bar provides no executable price or wick;
- if a bar has an observed close, V1/V2 use it for a missing, nonpositive or
  nonfinite high/low bound. Previous wicks expire with their bar. V4/V5
  require valid observed OHLC on direct and prepared inputs;
- buy market price includes positive slippage, sell market price includes
  negative slippage;
- buy limits fill when `Low <= limit_price`;
- sell limits fill when `High >= limit_price`;
- fill price is the limit price, not close;
- IOC orders cancel if the order bar cannot fill them. A reduce-only IOC
  can reduce up to the current position;
- FOK orders require the full admissible quantity. If a reduce-only request
  exceeds the current position, the FOK cancels without reducing any of it;
- GTC orders stay active until touched on an observed bar;
- GTD requires an `OrderCommand` with an explicit expiry clock;
- orders above buying power are rejected.

Current limitation:

- partial fills are not yet modeled; fills are full-size or rejected/canceled.
- the default endpoint route executes v1 market and limit orders;
- stop and linked lifecycle commands require the opt-in v2 lifecycle route.

For chronological V4/V5 use the [GTD replacement rules](ohlcv_execution.md#replacing-an-order-across-a-gap-in-v4-or-v5).
Check the command disposition before assuming the original protection
was replaced. On native spot brackets [fill-OCO and trigger-OCO](upgrades/q121-10/policy_examples.md#timing-and-budget-rules)
can leave different quantities available to a stop. A fully committed
take-profit ladder may leave no free lots even after a stop triggers.

Lifecycle-v2 rules:

- a carried close can value the account. Matching requires an observed close
  for that symbol, including on prepared tapes. Immediate orders cancel on a
  missing bar and resting orders keep their declared lifetime;
- compiled tapes bind to every UTC timestamp in the execution calendar;
- place activates an order immediately unless a parent activation policy is set;
- cancel cancels a pending active or waiting order by `target_order_id`;
- replace cancels the target slot and creates a new executable slot;
- amend updates working quantity, limit price, or trigger price;
- GTD expiry cancels active orders before the expiry bar is matched;
- reduce-only exits are clipped to the current opposite position and canceled
  as no-op when no opposite position exists;
- OCO siblings sharing `oco_group_id` are canceled after the first sibling fill;
- stop-market orders trigger from high/low and fill at trigger price plus
  slippage;
- stop-limit orders require both trigger touch and limit touch in the bar.

Event admission tests post-fee maintenance headroom before increasing
exposure. With a zero maintenance ratio, V1 and V2 can execute a reduce-only
order against an account already in deficit. The result preserves signed NAV
through the close and computes returns through the first nonpositive valuation.

V4/V5 with strategy inventory scope OCO by strategy owner and group ID.
Two owners can reuse a group name. A fill cancels only the siblings of the
same owner, including after a valid replacement.

## DCA Ladder

Use `hedge_type="dca_ladder"` when `Position` is a structural level, not a
target weight.

Example level semantics:

- `0`: flat;
- `1`: base order active;
- `2`: base + first safety order allowed;
- `6`: base + five safety orders allowed;
- negative values represent short ladders.

The DCA close-ingress contract fills new bases and signal exits at Close.
Only a ladder and safety cap already in force can use the current range.
Standing take-profit orders retain priority. Safety limits fill at their
grid trigger and multiple enabled levels can fill in one bar.

On a bar with no observed Close, a carried mark can value the account. The
engine waits for an observed bar to apply a close instruction or evaluate a
touch. The last cap applied at an observed Close stays in force across gaps.
An unusable High or Low falls back to the observed Close for that bound.

`dca_allow_same_bar_exit` allows a take-profit touch after a standing safety
fill under the unordered range policy. A new base first exposes its TP and
position to subsequent observations. Increases require positive
maintenance headroom after costs.

## Typed Financial Parent Policies (Q121-10 Candidate)

This is a separate opt-in event/currency contract, not a change to the legacy
bar rules above. `OrderExecutionBundle.algorithm_bundle` accepts versioned BBO,
chase, bracket/OCO, trailing, visible slicing and TWAP tasks on the existing
`event_driven(accounting_backend="native_currency_v1")` financial-order route.
It requires the candidate native algorithm-schema capability; older wheels
reject explicitly. This source capability is not yet a published release claim.

Partial fills, working/pending quantities and fees come from the same financial
owner as ordinary typed orders. Client received facts differ from generic
modeled native-local facts. Stop triggers use explicit ordered Last/Mark/Index
observations, not inferred candle extrema. Deadline/max attempts do not silently
market a remainder. Visible slicing is not a hidden-reserve queue; generic
native locus is not a verified venue-native API.

See [runnable examples and limits](upgrades/q121-10/policy_examples.md),
[protection/OCO profiles](upgrades/q121-10/oco_bracket_profiles.md) and
[canonical result fields](upgrades/q121-10/view-data-spec.md). Installed artifact,
renderer and release certification remain separate downstream gates.

## Spot maker proceeds and capital cutoffs

For a post-only SELL on the native currency depth route, check admission
and the report reason before counting any proceeds. The [SELL risk price
contract](upgrades/q121-16-4/U04_RISK_PRICE_SOURCE_REPORT.md) can reject
a fee profile with dynamic tiers even when a BUY supports it. The explicit
reason is `SELL risk repricing with dynamic fee tiers unsupported`. Adding
quote cash cannot enable that profile. In the [price band test](../tests/q12116/test_spot_sale_fee_band.py)
a limit of 101 at an instrument ceiling of 101 leaves one execution price.
The order fills and uses the fee revision available at each execution.
With a ceiling of 102, the same SELL requires repricing and is rejected.
Keep the real price band. Use fixed instrument fees only if they represent
the intended model.

A client allocating received cash can read `context.known_balance_count(0, 0)`
for account 0 and quote currency 0. Apply any additional headroom and owner
limits separately. For example, selling two lots at 80 with a minimum fee
of 3 and zero opening quote produces 157 spendable quote at receipt. With
a fill at t5 and a four-unit feedback delay, the client still sees zero at
t8. A second fill at t9 becomes visible at t13. Using the terminal wallet
at t9 would let a second strategy spend proceeds early.

The [sale regression](../tests/q12116/test_maker_sale_recall.py) passes
observed counts to a separate capital controller in the test. Applications
must supply their own consistent resource frontier and avoid issuing it
twice for the same available funds.

### Spending sale proceeds on another symbol

In the native spot depth model, an order already scheduled at the exchange
uses the account state at admission. A strategy that reacts to the sale
must wait for the receipt. For example, a sale fills at t5 and reaches the
client at t9. An existing buy instruction arriving at t6 can use the posted
proceeds. An arrival at t5 cannot rely on that print because command
arrival precedes execution at a tie in this profile. An effective cancel
at the same clock also precedes execution.

In the [two-symbol example](../tests/q12116/test_spot_proceeds_rotation.py),
a resting bid holds 99 of the opening 100 quote units. Buying two lots at
100 needs 202 free units because each lot could incur a minimum fee of one.

| Sale of two lots at 101 | Net proceeds | Free before the buy | Admission |
| --- | ---: | ---: | --- |
| One fill with a fee of one | 201 | 202 | Sufficient cash |
| Two fills with a fee of one each | 200 | 201 | Insufficient cash |

Admission still leaves the depth check. A one-lot offer cannot fill the
two-lot FOK. The IOC can take one and release its remainder. The GTC can
take one and keep 101 reserved for the outstanding lot. Check the next
order against both remaining liquidity and free cash.

### Same-clock callbacks and order identity

An explicit decision time may coincide with several fill receipts.
Do not count callbacks as fills or use a timestamp alone to identify
an intent. Track received report IDs, pending intents and submitted
commands across callbacks. Persist this state alongside a session checkpoint.
The [feedback profiles](upgrades/oma/oma-06-report.md#same-clock-sequential-and-sealed-delivery)
control which receipts are visible together. The default may call
the strategy several times with the same received balances. Sequential
delivery can expose intermediate balances. Sealed delivery groups ready
work at the receive clock.

For the [native order contract](upgrades/q121-08/order_transition_tables.md),
keep the same command ID and identical fields for an exact retry. Reusing
the ID with changed terms raises `DuplicateConflict`. A new command ID
and a new order ID can authorize another purchase before the first report
arrives. The [strategy regression](../tests/q12116/test_spot_receipt_retries.py)
checks these cases on one shared quote wallet. Other adapters may have
different retry and deduplication rules.
