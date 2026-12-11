# Validate execution assumptions before using a backtest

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
3. Compare decisions and their complete audit prefix after changing future
   quotes, marks, volume, delays and the unobserved part of the same bar.
   Run label-equivalence checks, exact touch and one-tick-miss controls,
   repeat against both modeled paths and cold restore around a working
   order. Compare fill identities, position, fees, cash, working remainder
   and reservation at each cutoff.

## Check orders and the account

- For GTC, IOC, FOK and post-only, specify the eligible depth and the behavior
  for a marketable order at arrival. Capacity used by one order is gone for
  the others. Queue rank and maker fees on a venue require evidence of
  resting priority and the account's liquidity role at each fill.
- Treat an amend or cancel request as pending until its effective receipt.
  Compare total size and leaves using the active revision and actual
  cumulative fills. When exiting a partially filled bracket, inspect its
  residual protection and any sibling state. Classify a stop trigger, an
  accepted child and the actual fill as distinct receipts.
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

## Compare a simulation with Paper, Demo or live evidence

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
requires the same profile, market, instrument and intent digests. Use a
single instrument per capture with a stable logical event `key` and
`facts.order_key` across lanes. Keep original
IDs as text in `source_id`, `order_id`, `trade_id` and `bill_id`. Provide
economic, availability, receive and delivery sequence fields. Amounts, lots
and price ticks are integers in the declared units. Put opening, reconnect
and terminal `cash_counts`, `position_lots` and `working_orders` into their
own snapshots. [Runnable fixture](../tests/q12116/test_execution_receipt_comparison.py)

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
