# Validate execution assumptions before using a backtest

For a new version, [check which results still apply](acceptance_evidence.md)
to the resolved route, account profile and execution clocks.

**RETIRED for new work** — unordered candle matching, legacy DCA including
`static_legacy`, and legacy or `native_vectorized` portfolio rebalancing.
Read [active replacements and the fail-fast guard](ohlcv_execution.md#retired-execution-profiles).
Examples using these profiles are historical compatibility examples.


Choose the execution contract from the alpha's order behavior and data.
Record the resolved backend, execution contract, wheel/ELF identity,
instrument units, account profile, calendar and fee/funding schedule with
each result so it can be reproduced on the same contract.
[Endpoint reference](endpoint.md) · [Venue profiles](venue_execution_profiles.md)

| Required behavior | Route and evidence |
|---|---|
| Target exposure at a declared bar price | `portfolio()` or a prepared portfolio. Declare the contract multiplier, lot step, target units and rebalance timing. Check that `signal`/`signal_notional` produce the desired notional *after* rounding. Inspect the accepted long and short exposures for `market_neutral`. |
| Next-open or close-arrival order instructions | Use V4 with verified opens for next-open execution and V5 for closing ingress. Bind the source observation clock as well as the command clock. Use a named OHLC or OLHC path and record the capacity policy. See [clock and migration](ohlcv_execution.md). |
| Higher-timeframe signal with limit, bracket or amend execution during the bar | Opt in to the qualified [native BAR1M route](ohlcv_execution.md#when-to-use-bar1m) with separate parent and minute observations. Verify the order/account features in the selected profile. |
| Pending-order reserve, actual fill feedback, funding or maintenance | Use `event_driven(accounting_backend="native_currency_v1")` with the applicable typed risk, liquidity and order plan. Inspect both the received frontier and the native economic journal. Use a matching venue profile to qualify buying power. |
| Supplied fills and cash reconciliation | Use the supported `fill_replay` contract. Preserve `trade_id` and its parent `order_id`, exact integers or decimal text, signed fees, fills, timestamps and corrections. Use explicit open/close market-label binding. Signed recorded venue facts belong to the native-currency recorded-fact route. |

## Check the clocks and path

1. Keep bar start, bar end and availability independent of the signal time.
   The high, low, close and total volume of `[01:00, 01:01)` are available
   after that minute finalizes. An order eligible at `01:00` can size impact
   from prior completed minutes and available quotes. Require a complete
   tradable interval and reject synthetic execution candles. Use a distinct
   valuation source and age limit for mark prices.
2. For a long entered at 100 with TP 105 and SL 98, an eligible one-minute
   candle `100/106/97/101` reaches TP first under OHLC and SL first under
   OLHC. Retain both results when neither sequence is observed. For a fill
   at the close, both paths have already traversed the earlier extremes.
   Activate protection only against received or simulated actual parent
   lots as required by the execution owner. A gap stop can execute at a
   later available price after it triggers.

   Treat the two paths as scenarios. With a resting BUY LIMIT at 99 and
   the same TP and SL, both paths stop out at 98. The sequence
   `100 → 99 → 105 → 106 → 97 → 101` reaches the TP after entry and has
   the same OHLC. Even agreement between the two paths can hide material
   sensitivity to the sequence. A PnL bound requires a defined set of
   admissible sequences and a bound over that set. TradingView's emulator
   selects an assumed path by distance from the open. Its Bar Magnifier
   adds detail wherever lower-timeframe data is available.
   [TradingView broker emulator](https://www.tradingview.com/pine-script-docs/concepts/strategies/#broker-emulator)
   · [NautilusTrader bar execution](https://nautilustrader.io/docs/latest/concepts/backtesting/bar-execution/).
3. Compare decisions and their complete audit prefix after changing future
   quotes, marks, volume, delays and the unobserved part of the same bar.
   Run label-equivalence checks, exact touch and one-tick-miss controls,
   repeat against both modeled paths and cold restore around a working
   order. Compare fill identities, position, fees, cash, working remainder
   and reservation at each cutoff.
4. For higher-timeframe signals, bind the finalized bar and its receipt
   before evaluating a decision. For macro and regime signals, bind the
   observation period, published revision, release time and receipt time.
   Inspect the trade prefix after delaying the release across a decision
   or replacing a later revision. A provider's daily vintage identifies
   an as-of date. Intraday decisions also need the release and receipt
   clocks. Use point-in-time universe membership and keep synthetic chart
   prices and adjusted signal inputs distinct from executable prices.
   [TradingView higher-timeframe data](https://www.tradingview.com/pine-script-docs/concepts/other-timeframes-and-data/#avoiding-repainting)
   · [ALFRED real-time periods](https://fred.stlouisfed.org/docs/api/fred/realtime_period.html).

## Check orders and the account

- For GTC, IOC, FOK and post-only, specify the eligible depth and the behavior
  for a marketable order at arrival. Capacity used by one order is gone for
  the others. Queue rank and maker fees on a venue require evidence of
  resting priority and the account's liquidity role at each fill.
  IOC and FOK specify how long the order can work. In the native fixed-lot
  opportunity model, provide the eligible price, capacity and fee role at
  arrival. Verify fees, reserve and margin when multiple orders arrive
  together. [Shared-account IOC/FOK fixture](../tests/q12116/test_bb_native_causal_session.py)
- For NAV-based sizing with observed L2, the sequential native stream can
  read delivered quote NAV for a single linear NET account through
  `received_nav_at_pending_decision`. Bind the current decision and event
  IDs, and keep mark availability distinct from book availability. Specify
  contract factors, book age, arrival latency and fee rounding in the
  result. Archive push timestamps qualify displayed depth at the archived
  observation. Passive fills and queue rank require their own evidence.
  [Clock and observed-L2 test](../tests/q12116/test_bb_native_causal_session.py)
- Treat an amend or cancel request as pending until its effective receipt.
  Compare total size and leaves using the active revision and actual
  cumulative fills. When exiting a partially filled bracket, inspect its
  residual protection and any sibling state. Classify a stop trigger, an
  accepted child and the actual fill as distinct receipts.
- Use Chronological V4's atomic OCO when the research contract closes the
  group on its first modeled fill. For two independently admitted limits, pass
  `ClientCoordinatedOcoV1` from `quantbt.adapters.client_coordinated_oco` as
  the native currency order strategy. Bind one cancellation command to each
  order in the pair. The first positive fill received by the client triggers
  cancellation of the sibling. Include both orders in the account's pending
  risk. The native owner posts fills that execute before cancellation takes
  effect and retains their fees and positions. Save the actor's `checkpoint()`
  bytes under its `caller_schema` in the native checkpoint.
  [Modeled BNB fixture](../tests/q12116/test_g97_coordinated_orders.py)
- On a venue effect feed, use `read_protection_pair_v1` from
  `quantbt.adapters.venue_order_effects` with the original authorized lot
  count, the exact TP/SL IDs and the received cutoff. The resulting
  `remaining_lots` gives the owned quantity after cumulative fills.
  Keep each leg's reported working quantity and revision in `effects`.
  For a TP protecting 758 lots with 200 filled, keep 558 lots of the held
  leg and retain the TP while its effect shows 558 working lots.
  Wait for a terminal order effect before retiring its order ID.
  [DOGE partial-fill control](../tests/q12116/test_venue_order_effects.py)
- Use complete eligible funding data when claiming funded economics. An
  explicit empty schedule in an otherwise complete interval, disabled
  funding and missing coverage have different meanings. Attribute booked
  funding to the position held at the fixing. Inspect pending reservation,
  maintenance, cash, fees and collateral as separate quantities; report an
  unavailable field as unavailable. NAV alone can hide both missed fills
  and lost identity.
- For virtual sleeves on a shared NET instrument, use the
  [same-instrument allocation contract](alpha_portfolio.md#allocate-virtual-targets-on-one-instrument).
  Bind native funding and closeout receipts and inspect the virtual sum
  beside the physical position. Keep venue margin tied to the account and
  product that actually owns it.

## Compare event-driven execution on the same book

For a NautilusTrader differential, bind book type, bid and ask, tick and
lot, order eligibility, latency, before/after fill callbacks, depth use and
fee rounding. Compare order effects and fills before account totals. A
stop on a continuous OHLC path can cross at 98 while a discrete quote
sequence first exposes 97. Test both engines on the same event sequence or
record the difference in the modeled quote tapes.
[NautilusTrader execution flow](https://nautilustrader.io/docs/latest/concepts/backtesting/execution-flow/)
· [Fill prices and matching](https://nautilustrader.io/docs/latest/concepts/backtesting/fill-prices-and-matching/).

1. Keep exchange event time, exchange availability and client receipt as
   separate clocks. Compare the book eligible at order arrival and the
   information the strategy has received at decision time. Keep the declared
   Last, Mark or Index trigger independent of the price available for the
   resulting order. For a trade at the same published timestamp as the
   cancel effect, use a captured sequence if available. Otherwise record the
   modeled precedence and test both possible orderings.
   [OKX algo orders](https://app.okx.com/docs-v5/en/#order-book-trading-algo-trading-post-place-algo-order)
   · [NautilusTrader data timestamps](https://nautilustrader.io/docs/latest/concepts/data/).
2. Check a failed FOK using an IOC immediately afterward on an unchanged
   book. With five lots available and FOK size six, expect zero FOK fills
   and five lots available for the IOC. NautilusTrader 1.230.0 with
   liquidity consumption enabled consumes the five provisional lots in
   this fixture before canceling the FOK, so use the quantity and fee
   oracle for that case. In a separate snapshot test, both simulators'
   results depend on their policy for replenishing simulated liquidity.
   Record the policy and keep a sequence heartbeat with empty depth
   updates separate from a book refresh.
   [OKX IOC and FOK](https://www.okx.com/en-gb/help/x-basic-order-types)
   · [OKX order book sequence](https://app.okx.com/docs-v5/en/#order-book-trading-market-data-ws-order-book-channel)
   · [Event replay](../upgrade/QUANTBT_CAUSAL_PORTFOLIO_EXECUTION_CONFORMANCE_V1_VI.md#đối-chiếu-event-driven-với-okx-và-nautilustrader--2026-12-11).
3. Bind amend effects to the exact request and order. OKX `newSz` is a
   total. A shrink to or below the already filled size can produce
   `FILLED` on OKX and `CANCELED` on Binance USDⓈ-M. Use cumulative
   execution size for the fill total, keep the latest trade size separate,
   and check the old and requested totals when fills race the amendment.
   Apply the received effect when its receipt is eligible.
   [OKX amend](https://app.okx.com/docs-v5/en/#order-book-trading-trade-post-amend-order)
   · [OKX order channel](https://app.okx.com/docs-v5/en/#order-book-trading-trade-ws-order-channel)
   · [Binance USDⓈ-M Modify Order](https://developers.binance.com/docs/derivatives/usds-margined-futures/trade/rest-api/Modify-Order).

## Compare a simulation with Paper, Demo or live evidence

For engine qualification, state the execution contract and verify expected
order effects, quantities, clocks and ledger postings with an independent
oracle. A deterministic fixture or a trace with equivalent inputs can
exercise the contract. Require the historical configuration and artifacts
when reproducing a specific study. Use observed receipts from the declared
environment when claiming execution parity with that environment.

Use the same intent, profile and entitlement cutoffs. Preserve source
market data, order effects and execution receipts separately. Compare the
first difference in accepted/rejected intent, actual fill, price, maker/taker
fee, funding, cash and position. Capture the opening account, state after
reconnect and terminal account. OKX order and trade IDs identify different
entities. A partially filled order can have several trade IDs. Use the
production fee and funding profile for the observed account and product.
[OKX order channel](https://app.okx.com/docs-v5/en/#order-book-trading-trade-ws-order-channel)
· [OKX funding mechanism](https://www.okx.com/help/perps-funding-fee-mechanism)

The read-only [receipt comparator](../tools/compare_execution_receipts.py)
reports the first normalized difference. Supply the normalized capture for
each lane and the exact raw bytes referenced by its `raw_sha256`. The tool
requires the same profile, market, instrument and intent digests. Use
one receive sequence per account and a stable logical event `key` and
`facts.order_key` across lanes. For an account with multiple instruments,
put the agreed `facts.instrument` on every order and funding receipt.
Keep logical order keys unique across the account. A single-instrument
v1 capture can use its implicit instrument scope.

Preserve the envelope `source_id` as text and reuse it for an exact
redelivery. Keep original native `order_id`, `trade_id` and `bill_id`
as text within their instrument. The comparator preserves whether an
order ID is present on acceptance, trigger, amend, cancel and expiry
effects. A submit can precede assignment of a native ID. Use a distinct
revision for a funding correction. The comparator binds revisions to
the first captured logical event for that instrument and bill. Include
the original bill when qualifying corrections to a posting before the capture.
Provide economic, availability, receive and delivery sequence fields. Amounts, lots
and price ticks are integers in the declared units. Keep order flags such as reduce-only
as JSON booleans. Put opening, reconnect
and terminal `cash_counts`, `position_lots` and `working_orders` into their
own snapshots for the account. Include the active revision, cumulative fill and pending
amend or cancel status for each working order when qualifying recovery.
[Runnable fixture](../tests/q12116/test_execution_receipt_comparison.py)

```bash
python tools/compare_execution_receipts.py modeled.json observed.json \
  --expected-raw modeled-receipts.jsonl --observed-raw observed-receipts.jsonl
```

An exact match proves agreement of the compared normalized fields. Keep
the normalization mapping and the permissioned source provenance to
review evidence from the named account. An independent Fraction/Decimal
oracle guards arithmetic. A pinned Nautilus run adds a check where its
fill policy, price path, capacity and clocks match. A fixed-fact ledger
match establishes accounting for those fills. Execution claims depend on
the order effects, realistic liquidity and clock evidence from the tested
environment. [Nautilus backtesting](https://nautilustrader.io/docs/latest/concepts/backtesting/)

## Shared portfolio and gap controls

- Route overlapping linear targets through [one shared NET session](alpha_portfolio.md#shared-net-targets-across-instruments).
  Test the same decision before and after a delayed funding receipt.
  Compare allocated lots, signed fee counts, fixing ownership and physical
  margin separately. A net flat wallet can still have opposite virtual lots.
- When a gap crosses multiple eligible OCO limits at the opening quote,
  the path after Open cannot order their first touch. Record priority and
  run both admissible placements. With bids at 95 and 98 and Open at 92,
  the earlier eligible sibling can change the filled size. A continuous
  decline from 100 visits 98 first. Read `open_gap_priority` in V4/V5
  assumptions and keep these [scenarios](../tests/q12116/test_limit_bracket_tick_walk.py)
  distinct from an observed book.

### PLACE in transit during maintenance

Use the native event orders profile to model positive submit latency.
An ordinary PLACE can have a local ID before the venue has accepted it.
An unadmitted submission without fills or a reservation cannot consume
a maintenance quote or veto an earlier risk check. The engine rechecks
the mandate at IOC arrival against the current position and committed
risk inputs. A working order on the affected position can still block
reduction. Pending maintenance orders retain their own exclusion rules.
A later rejection cannot release cash twice. Compare the native ledger
at economic time and the strategy's view at receipt time independently.

On active [BAR1M](ohlcv_execution.md), submit latency must remain zero.
A callback later in the same minute cannot change which orders were
eligible at a prior cursor. Check each reduction against its own quote,
remaining lots, FX and mark. Restore from a committed checkpoint with a
runtime that supports its diagnostic labels, including pooled margin
rejections. Test these rules with the [in-flight order cases](../tests/q12116/test_inflight_maintenance_authority.py)
and [shared account cases](../tests/q12116/test_inflight_shared_capital.py).
