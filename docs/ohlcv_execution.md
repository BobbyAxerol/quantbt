# Choosing an OHLCV execution model

## RETIRED execution profiles

For new research, agents and users should choose an explicit active contract
before preparing data or running a study. A historical default can still be
selected by omitting an argument. Preserve the original IDs for old studies.

| RETIRED for new work | What can go wrong | Choose for new research |
|---|---|---|
| Unordered event V1 and V2 candles | A wick can predate entry. Matching priority can decide OCO. | Explicit V4 for next open, V5 for close ingress, or a qualified BAR1M profile with complete minutes. |
| V3 next open | Later extrema can change an earlier exit. New execution is blocked. | Rebuild the tape against verified V4 openings. |
| Legacy ladder, close-ingress ladder and DCA `static_legacy` | The ladder can use range priority. Static protection can leave a safety order working after exit. | V4 with explicit reference and an owned cycle such as `owned_actual_fill_v2` on a supported backend. |
| Portfolio `native_vectorized` and legacy portfolio aliases | Sequential admission can accept only part of a rebalance. | Use `portfolio(backend="native_portfolio")` for portfolio targets or explicit native orders for conditional execution. |

For the candidate containing this change, use the following at process
startup in new research to fail before compatibility execution. The guard
does not retire single-signal vectorized sizing, the typed native-currency
orders route or V4/V5. Older installed releases may lack this warning class.
Pin the candidate and check its import origin first.

```python
import warnings
from quantbt import RetiredExecutionWarning

warnings.simplefilter("error", RetiredExecutionWarning)
```

Without the strict filter, compatibility runs retain their original
economics and issue a visible RETIRED warning. V3 always refuses new
execution. Check `ohlcv_execution_assumptions_v1.lifecycle_status` and
`retired_execution_model` where provided. Historical artifacts without these
fields still require a contract check. A missing label does not certify
execution quality. Keep complete high/low prices for intrabar margin tests.


## Funding insolvency and venue requirements

For the round 30 candidate, inspect the account model before interpreting a
negative or zero balance. A long of 10 contracts at 100 with multiplier 1
and a funding rate of 0.006 owes 6. With 5.1 starting equity, zero fees,
200× leverage and 0.005 maintenance, the shortfall at settlement is 0.9.

* Rust FillReplay V2 closes the exposure at its marks and keeps signed
  equity of −0.9. Check `liquidated`, `liquidation_bar`, the position path
  and `diagnostics.liquidation_state` (5 liquidated, 6 bankrupt).
  At the maintenance boundary, FillReplay V2 breaches on `equity <= MM + 1e-12`,
  while V4 requires strict `>` at admission and breaches maintenance on `<=`.
  An explicit zero maintenance ratio disables this check. In that case
  `metadata["ending_deficit"]` can be positive while exposure remains open.
* Legacy zero-equity allocation after funding reports NAV 0. Read
  `metadata["bankruptcy_ledger_v1"]` on the transition for the bar,
  timestamp, source, equity before the floor and uncovered loss. Legacy
  orders and targets reconstruct the transition from the preceding balance,
  scaled carried PnL and the actual net funding bill. V4/V5 use the
  chronological point witness, including eligible same-bar fills.
* For either terminal case, `diagnostics["bankruptcy_deficit"]` reports
  the amount once. This is a memo in account currency. Never deduct it
  again or infer an insurance transfer. The independent event audit
  identifies the deficit within the signed terminal allocation. Executed
  closeout profiles keep their own fills and insolvency writeoff.
  Original core 1.3.0 can return bar −1 for a terminal FillReplay result.
  Inspect its native state path when reading historical evidence.

For OKX, validate a **new** independent stop with
`OKXSwapExecutionAdapter.translate(..., placement_reference=...)` and
a timely, instrument-bound `VenuePlacementReferenceV1`. [OKX API v5](https://www.okx.com/docs-v5/en/)
lists 51280 for a sell SL above last. A resting stop can trigger later.
Generic candle matching has no fresh-placement verdict. AMEND is available
through lifecycle commands. Working-order margin needs a funded order
profile (or the OKX pending-margin projection for admission). Post-only
needs an eligible book. Independent marks require clocked native account
events. Candle order metadata cannot enable these features. The engine
rejects active `post_only`, `working_im`, `placement_reference` and
`mark_px` metadata, and BacktestEngineV2 rejects a `mark_px` input column.
If that column is only for research, explicitly select the intended OHLCV
columns and retain the mark separately. Keep the production placement and
account checks for paper or live comparisons.

### Reusing a modeled venue command

Keep the complete `OrderCommand` returned by
`VenueOrderMappingV1.to_order_command` for the original V4 execution
calendar. The command carries a `venue_digest` covering its submitted
fields and the two adapter records. It detects accidental changes.
It provides no exchange authorization or proof of execution.

Direct, prepared, reactive and compiled-score runs check the effective
instrument grid, multiplier, order minima, account currency and mode,
calendar and V4 policy. A callback must target the original opening.
For example, a ten-contract position with multiplier 0.1 gains one
quote unit on a one-unit move before costs. Reusing that order with
multiplier 1 would report ten units and is rejected.

When any bound field changes, validate the typed order again and build
a new command. This also applies to historical mappings without the
digest. Preserve the original for audit. Do not copy placement metadata
onto an amendment or replacement, convert the command into an
`OrderIntent`, or edit the metadata to bypass a rejection. The fill
keeps a separate copy of both adapter records. Independent `mark_px`
columns are rejected at market preparation as well as execution.

For mapped AMEND and REPLACE, follow the [working-order grid and expiry checks](venue_execution_profiles.md#editing-a-working-order).

Current live-order quantity amendments: [report](upgrades/q121-16/EVENT_QUANTITY_AMENDMENT_REPORT.md).
V4/V5 validate new remaining quantities at the actual target symbol before
changing any field. Invalid requests reject and keep the working order. Native
support requires the exact new descriptor; use the qualified core/native pair.

Current requested-lot repair: see [report](upgrades/q121-16/REQUESTED_QUANTITY_BOUNDARY_REPORT.md).
Explicit V4/V5 and chronological bracket profiles use bounded_ulp_lot_floor_v2;
new requests materially below a lot cannot create entry/TP fills. Static/callback
quantities and actual target sizing share the rule. Source and native artifacts
must match; stale request cores refuse. Legacy reproduction remains distinct.

**Continuing capacity closeout / current:** [report](upgrades/q121-16/CAPACITY_CLOSEOUT_REPORT.md)
and [result](upgrades/q121-16/capacity_closeout_result.json) qualify734core/e6e9d634 with
native12/ce45c940. Shared lot-capacity floor repaired; explicit V2static
Python/Rust V4/V5linear-perpetual partial mandatory reductions keep inventory,
funding and debt until actual flat settlement.2488pure/source/per target;
990+166Rust/47product/6recorded/12safety PASS.40calls/48physical accounts/120known
fills;39returns/47accounts/117fills. One native completed capture FAIL has
4typed steps/3fills and cold-verified money; its missing return/native outcome
header is not a closed-outcome PASS. Each reader checks the39returns, separate
failed-capture witness and52+6+6+12old action/history/FXviews;1443raw paths.
Require capacity-closeout-24/exit-custody.json. All missing/unknown/FAILs retained,
0financial replay. General outcome/restore/native async/FX/hedge and whole
completion remain required. NoCI/release/default promotion.

**Historical checkpoint — Observed action FX basis:** [report](upgrades/q121-16/OBSERVED_ACTION_FX_BASIS_REPORT.md)
qualifies an explicit original-request-bound analytical FX lens using actual
native dispatch. Default guards and native cash/matching stay intact. Static
journal exception is explicit; general execution/outcome/restore remain required.
NoCI/release/default promotion.

**Historical checkpoint — Foreign action authority:** [report](upgrades/q121-16/FOREIGN_ACTION_AUTHORITY_REPORT.md)
fixes zero-net foreign activity bypassing action/cost conversion-basis guards.
Native cash/net and valid internal transfers remain unchanged. Historical FX
fixings are required where absent; no zero scalar or closure is inferred from
netting alone. General execution/outcome/restore remain work; noCI/release.

**Historical checkpoint — Funded order history:** [report](upgrades/q121-16/FUNDED_ORDER_HISTORY_REPORT.md)
qualifies complete imported native linear lifetimes with observed funding,
terminal orders and committed corrections through `with_outcome_history` V2.
No price PnL or financial replay; pending obligations and incomplete history
remain unavailable. Whole program/native general execution remain work.

**Historical checkpoint — Native action funding costs:** [report](upgrades/q121-16/NATIVE_ACTION_FUNDING_COSTS_REPORT.md)
adds actual native action funding allocation without changing net PnL, support,
winrate or execution. Missing imported history and unproven foreign-cost scalar
conversion stay unavailable. No financial replay/CI/release/default promotion.

**Historical checkpoint — Actual financial clock:** [report](upgrades/q121-16/FINANCIAL_CLOCK_AUTHORITY_REPORT.md)
qualifies actual dispatch attribution for corrected paid funding and fixes bust
zero-slot reporting. Original failed report remains; corrected cold/installed
trade/action denominators and costs reconcile. Broader outcome/native execution
and general restore remain required. No CI/release/default promotion.

**Historical checkpoint — Modeled settlement/fill repricing:** [report](upgrades/q121-16/MODELED_SETTLEMENT_REPRICE_REPORT.md)
qualifies opt-in V3 dependent model claims in the shared native journal, including
paid cash, supplied-right precedence, native costs and received/restore authority.
Original missing raw capture stays a failure; current source variant/installed
proof is explicit. General outcome/native execution remain required. NoCI/release.

**Historical checkpoint — Supplied claim total revision:** [report](upgrades/q121-16/PENDING_CLAIM_REVISION_REPORT.md)
documents versioned supplied claim TOTAL remeasurement, actual paid cash and
currency-safe PnL/received/restore tests. Existing endpoints/shared native journal
are reused. Automatic fill-dependent settled claim revision and general outcome/
execution remain required; this is not whole endpoint acceptance. NoCI/release.

**Historical checkpoint — Product fill revision:** [report](upgrades/q121-16/PRODUCT_FILL_REVISION_REPORT.md)
documents the fixed raw-order correction bypass, versioned native admission,
pre-settlement product revisions, fee-only settled revisions and actual installed
accounting/restore controls. Settled quantity/price claim remeasurement and
general execution/outcome families remain required; whole completion false.

**Historical checkpoint — Imported action lifetime:** [report](upgrades/q121-16/IMPORTED_ACTION_HISTORY_REPORT.md)
adds explicit `with_action_history` for complete prior physical-owner cash/cost
history, without financial replay or equity-based trade inference. Current708core
and unchanged native07b qualify2100pure per target and6actual public requests/
12fills; both installed targets read originals cold. General product/correction/
package/shared-owner/FX-capital/append/native margin/hedge remains required.

**Historical checkpoint — Financial owner restore:** [API](native_session_checkpoint.md) and
[report](upgrades/q121-16/FINANCIAL_OWNER_RESTORE_REPORT.md) add explicit financial
owner continuation with pending received callbacks and qualified-print queue
state. Stale liquidity authority after restore is fixed.963+166Rust/12safety;
19accepted controls/28fills, both installed targets checked cold. General outcome,
product correction/settlement, append restore and native margin/FX/hedge remain
required; this is a scoped immutable-request contract. NoCI/release.

**Historical checkpoint — Durable committed history:** [native checkpoint API](native_session_checkpoint.md)
and [acceptance](upgrades/q121-16/COMMITTED_HISTORY_RESTORE_REPORT.md) fix lost
restored outcome/owner history and incompatible restore configurations. The
707core is unchanged; current native06 and both installed targets qualify
13two-process cases/29actual fills plus953+166Rust and12session safety tests.
Read the named terminal custody receipt. This is explicit FullSession/driver
continuation; broader financial CarrySession/product/action/FX/hedge restore
remains required. Retained credit is separate from closed-trade PnL. Ordinary
matcher/cost/funding bodies retain their previous behavior.

**Historical checkpoint — Native actual closeout:** the [scoped report](upgrades/q121-16/RUST_FORCED_CLOSEOUT_REPORT.md)
qualifies explicit Python/current Rust V4/V5 synchronous full-quantity linear
perpetual closeout through static, callback and conditional-portfolio owners.
Current707corec2b6a780/sdist52938650/native05b9ae55f9a:2071pure per source/
installed target,941+166Rust,49complete endpoint returns/75accepted accounts,
409inherited originals plus current packets cold. Exact ingress authority fixes
V5funding liquidation before new input admission. Older native wheels refuse
that missing descriptor before account creation. Named host custody is required.
General outcome/restore/partial/async/FX/hedge remains required; Nautilus's
separate owned-stop profile and conventional close-target allocation retain
their declared models. No CI/release or changed default.

See [conditional input and portfolio contracts](conditional_execution.md) for
unsupported-input refusals, legacy V1 clock rejection, static DCA reopening,
portfolio close/range assumptions and warning policies. V4 orders price events;
it does not invent a strategy's missing cancellation/protection policy.

Use the chronological constructors for a new ordered-bar experiment. They
select the existing account owners with explicit path assumptions and audit
retention. They do not infer ticks or order-book liquidity from candles.

## Replacing an order across a gap in V4 or V5

For a GTD replacement, choose an explicit opening or closing boundary
strictly after admission. V4 checks the command at the bar open. V5 checks
at the close. If the deadline has already passed or equals that instant,
an otherwise eligible replacement of a working order is rejected with
code `16` (`REPLACEMENT_EXPIRED_AT_INGRESS`). Inspect the command outcome
and rejection event. The target retains its priority, aliases and trigger
state. A valid replacement can expire later without ever finding liquidity.
A deadline inside a calendar gap without an explicit boundary fails input
validation. The simulator does not move it to the next open.

For example, a sell stop-limit at trigger 96 and limit 94 can trigger
at 90 with no available lots. If an expired replacement arrives at 86,
the old order can still sell three lots at a reopening price of 120 and
two at 104, given those capacities and zero slippage. An expired original
order cannot do this. Declare capacity explicitly when modeling a halt
on observed candles. A missing candle supplies no trigger observations.

Replay affected studies with matching core and native builds. Earlier
builds could cancel the original order before expiring its replacement.
This policy models atomic replacement within QuantBT. It makes no claim
about exchange acknowledgements or the actual path between observations.

## Reading reduce-only cancellations in V4 and V5

When a touched reduce-only order has no position it can reduce, the
order ends with a `cancel` event. Another exit may have already closed
the position, or the order may point in the same direction as the
remaining position. In an audit run, match the order ID across
`chronology_lifecycle_v1` and `command_report`. Both report
`reject_code=5` for this cancellation. An untouched IOC can carry
code 0. Filtering only `reject` events misses these cancellations.

Earlier Python runs could show 0 on the lifecycle event even when
the order report carried 5. Use the matching command report when
reviewing those archives. Preserve original event and receipt times.

## Amending a V4 or V5 owned bracket

Use an explicit `OrderAction.AMEND` on a managed leg with the same
symbol, strategy and a group in the active cycle. Supply the desired
`OwnedProtectionV2` policy for **both legs**. The owner uses the actual
remaining quantity and cost basis after fills. Check rejection events
before treating an edit as effective.

For an audit run, use `result.metadata["chronological_command_outcomes_v1"]`.
Find an amendment by its action, target ID, owner and timestamp. Check
`command_outcome`, `reject_code` and `reject_reason`. A foreign owner
receives code 11. A new parent with a stale protection policy receives
code 12. The two managed children can each produce another rejection
in `chronology_lifecycle_v1` (filter `event_name == "reject"`). Count
the affected user commands separately from the lifecycle events.
Generated children also occupy rows, so a positional lookup by the
original input index can select a different order.

With fill capacity enabled in V4/V5, an accepted command may later
fail its margin check at match time. Read the command result and the
final order lifecycle separately. A terminal rejection has zero
`working_qty`. Earlier partial fills still belong to the account.
A rejection does not add cancelled quantity or consume depth. A live
GTC remainder can still have working lots until it becomes terminal.

For example, five lots protected at 95 may sell only two lots when the
stop triggers. The remaining three have a market exit pending. Setting
`stop_loss_pct=None` on either leg at that point rejects the whole edit
(code 12), including a simultaneous TP change. A subsequent fill can be
at a different price. Before the trigger the same policy change can be
valid. An edit naming a different symbol also leaves the bracket unchanged.
Replay affected studies with matching core and native builds. These
rules apply to managed V4/V5 cycles, not to a venue's asynchronous ACKs.

When an owned V4/V5 stop-market triggers, the take-profit leg for
that strategy and symbol becomes `POLICY_DISABLED` while the stop awaits
capacity. A gap back beyond the TP cannot cap market slippage or transfer
the remaining lots to the TP. The TP ID still addresses the policy for
amendments. A different strategy on the same symbol keeps its own TP.
A partial TP alone does not latch the stop.

For example, a five-lot buy at Open 100 with 312.5 bps adverse slippage
fills at 103.125. A 10% TP is 113.4375. A 5% stop triggers on a gap to
91 with zero capacity. If the next available Open is 114 with three lots
of capacity, those three sell at 110.4375 under market slippage. Check
the SL order ID, quantity, fee and remaining two lots. Replay older
affected runs with updated core and native builds together. Explicit
fill-OCO pairs and BAR1M stop-limit children keep their own rules.

## Limit entry and a TP in the same candle

V2 and historical V3 results can reuse a candle's extrema from before a limit
entry. Parent activation/OCO alone does not resolve that ordering. For example,
buy limit100/TP103/SL98 on O102/H103.5/L99.5/C100.5 remains open on OHLC:
the high happened before entry. It closes at TP on OLHC. Historical V3 slot
matching can return entry100 then TP103 for both possible histories.

Historical V3 also evaluates full-bar maintenance before processing a market
exit priced at the open. A later wick can therefore prevent that exit. If two
OCO legs are eligible somewhere in the same bar, legacy matching order can
choose the winner.

V3 execution and planning requests raise `EVENT_V3_RETIRED`. For supported
next-open execution, explicitly select V4 with `ChronologicalOHLCV1`, verified
`opening_ns` and an explicit OHLC or OLHC path. V4 processes the opening exit
at its modeled time and resolves OCO at the first eligible fill along the path.
Compare both paths when both legs are touched and the actual order is unknown.
A maintenance failure already present at the V4 open still takes precedence over
a scheduled market exit.

For a legacy order tape, provide the observation or effective-label role to
`migrate_legacy_order_commands`. Migration validates the UTC close calendar and
opening clocks. Rows between calendar closes keep their original timestamps
with `SOURCE_CLOCK_NOT_ON_CALENDAR`.

Retired V2 reproduction configurations emit `UnorderedOHLCVWarning` before
execution. To refuse this model in a research process:

```python
import warnings
from quantbt import UnorderedOHLCVWarning

warnings.simplefilter("error", UnorderedOHLCVWarning)
```

For SDK order tapes and object callbacks, parent-linked limit or stop OCO
protection requires an explicit execution model. Select V4 or V5 for a new
bracket with an ordered path. Historical V2 study reproduction uses
`execution_contract="event_lifecycle_v2_next_bar_close"` explicitly and
retains the unordered assumption in the report.

Select V4 below and supply actual opening clocks and close-labeled data. Its
OHLC/OLHC path is still an explicit scenario. Smaller bars/trade prints can
resolve ordering only where their coverage and remaining ambiguity permit it.
The range across tested paths describes those runs. Even when OHLC and
OLHC agree, another sequence with the same candle can change whether a
limit entry reaches its TP before a stop. Declared-path reports expose
`pnl_bounds_established=False`.
Missing finer data is not permission to call a chart-level slot outcome an
observed fill. A per-fill ambiguity code of NONE does not certify the joint
entry/exit sequence.

The default full report adds `ohlcv_execution_assumptions_v1`, and the default
text formatter displays it. Explicit `legacy_v1` text reproduction is retained.
See the [current TP/limit audit](upgrades/q121-16/TP_LIMIT_MATCHER_AUDIT_REPORT.md).

### Own the TP and SL when migrating a callback

A limit entry and independent reduce-only orders have separate lifecycles.
A marketable reduce-only order can be canceled while the account is flat.
For a fixed-size bracket, link both protective commands to the actual entry
and give them the same OCO group. The full-fill activation policy starts
protection at the committed entry, including during the same candle.

Check the exit policy separately. A bracket from `build_bracket_order_plan`
declares `cancel_sibling_on_first_exit_fill`. If an entry fills two lots
and the take-profit sells one, the stop-loss is canceled at that first
sale. The remaining lot can still lose value on a gap through the former
stop. Check working quantity, the sibling cancellation and the actual
position before treating the remainder as protected. A new stop can
protect it only after that stop becomes eligible. This example applies
to the structured OCO policy. Owned protection has its own lifecycle.

For tapes built from `OrderIntent`, a metadata `parent_order_id` names the
actual lifecycle order ID. A `parent_tag` resolves within the instrument,
strategy and package of the child. A tag must identify one parent in
that scope. Structured packages can reuse display tags across scopes.
The converter assigns distinct lifecycle IDs and OCO memberships where
those tags or group names collide.

```python
from quantbt.core.orders import OrderCommand
from quantbt.core.schema import OrderSide, OrderType


def place_short_bracket(context, qty, entry_price, tp_price, sl_price):
    # Call once for the signal. Use unique IDs for each bracket.
    timestamp = context.timestamp
    parent = "ict-entry-1"
    bracket = {
        "reduce_only": True,
        "parent_order_id": parent,
        "activation_policy": "on_parent_full_fill",
        "oco_group_id": "ict-exit-1",
    }
    return [
        OrderCommand(timestamp, symbol="BTCUSDT", side=OrderSide.SELL, order_type=OrderType.LIMIT,
                     qty=qty, price=entry_price, order_id=parent),
        OrderCommand(timestamp, symbol="BTCUSDT", side=OrderSide.BUY, order_type=OrderType.LIMIT,
                     qty=qty, price=tp_price, order_id="ict-tp-1", **bracket),
        OrderCommand(timestamp, symbol="BTCUSDT", side=OrderSide.BUY, order_type=OrderType.STOP_MARKET,
                     qty=qty, trigger_price=sl_price, order_id="ict-sl-1", **bracket),
    ]
```

Emit these from `on_bar_close` with the explicit V4 chronological strategy
endpoint and real bar opening/closing clocks. Full-fill activation assumes the
parent reaches the requested quantity. Partial fills and protection that must
start on the first fill need their own declared quantity/activation policy.
The BTCUSDT acceptance exercises this migration on Python and Rust.
[Market replay](upgrades/q121-16/ICT_V13_MARKET_REPLAY_REPORT.md).

## Explicit chronological selection

```python
from quantbt import QuantBTEndpoint, ChronologicalOHLCV1

# The data index labels bar closes. Supply actual UTC openings independently;
# never infer a constant interval across gaps without a declared data contract.
chronology = ChronologicalOHLCV1(opening_ns=tuple(opening_ns), path="OLHC")
event = QuantBTEndpoint.event_driven_chronological(
    chronology=chronology, input_mode="orders", backend="python",
    initial_capital=20_000,
)
result = event.simulate(data=bars, order_commands=commands, symbols=["SYNTH"])

bracket = QuantBTEndpoint.intrabar_bracket_chronological(
    path="OLHC", backend="rust", initial_capital=20_000,
)
result = bracket.backtest(data=bars, signal_col="entry_signal", symbols=["SYNTH"])
```

`OHLC` and `OLHC` are alternative modeled paths, not observations. They can
produce different stop/TP and liquidation outcomes. Compare declared scenarios
when sequence uncertainty matters. Event chronology currently uses last-price
risk, gross-cross/net inventory and full eligible quantity, not venue mark tiers
or an available-volume/queue model. Funding remains at its declared boundary.

Chronological orders and callbacks require an observed Open, High, Low and
Close for each timestamp and instrument. Raw frames keep each complete row
bound to its timestamp when sorted. Duplicate timestamps and conflicting
calendars are rejected before execution. A prepared market requires its
canonical calendar to be ordered on input.

Keep source eligibility columns through candle preparation. Where supplied,
`observed`, `tradable`, `listed_mask` and `is_final` must be true, and
`synthetic` must be false on executable rows. A false `listed_mask`
vetoes even a row marked tradable, including while managing an existing
position. Preserve this flag as a column for each instrument. A detached
mask cannot protect a frame that contains invented prices. A true listing
flag alone does not establish coverage. Validate the expected minute
calendar and mark any missing observation before preparing the tape. The strict candle tape, chronological events,
prepared markets and compatibility candle routes reject a flagged row before
matching. A zero-volume
observed row is still eligible under its declared execution model. If an
upstream loader removes the flags, QuantBT receives the row as an observation.
Retain the producer's gap metadata and rebuild prepared data if it came from
a padded feed.

An explicit `datetime_index` binds positional candle rows. Where the strict
candle tape already has a timestamp column or a time index, all declared
clocks must identify the same instants in row order. On an already prepared
tape, any explicitly supplied funding events must match the sealed event
times and rates. A run that sets `use_funding=False` uses an immutable
funding-disabled view, including when the prepared tape has a settled schedule.
Explicit offsets can vary from row to row. Strict tapes require a consistent
source timezone for naive clock labels and reject a clock that mixes naive
and offset-aware rows.

Raw frames and prepared order replay accept `funding_rate` with an
explicit `funding_event_mask`. The event mask uses the exact bar calendar
and must be shared across instruments. An endpoint rate can supply the
schedule when the market has no funding source. `FundingEventRates` supplies
only the timestamps in its settled series, including explicitly supplied zero
rates. When both an event mask and that series are supplied, the event clocks
and effective rates must agree. An explicitly empty mask declares zero
events. V4/V5 require the same event clock across symbols. The prepared intrabar route preserves explicit zero-rate
events as part of the market signature. An explicitly empty intrabar tape
has zero events. Scalar rates and
observation series keep their recurring UTC settlement schedule. A disabled
funding policy produces zero postings. Event flags accept booleans or exact 0/1
values.

### Decimal lots and exact touches

For V4/V5 candle capacity, the engine floors the declared bar budget
once to whole lots and subtracts the lots already consumed. For example,
with a 0.1 step and a 10.1 budget, an earlier fill of 10 leaves one
executable lot. FOK checks the entire remaining request at its turn.
A 10.099999999 budget leaves zero executable lots after that fill.

Use the instrument's actual quantity step, multiplier and minimum. On
these chronological routes a minimum is inclusive. For example, 29 lots
of 0.01 at 100 with multiplier 1 meet a minimum notional of 29. The
same grid calculation applies at initial margin admission and the two
ends of each price segment for maintenance. New exposure must leave
equity strictly above positive maintenance after costs. This check is
separate from forced closeout of existing exposure. See the
[bracket example](fast_intrabar.md#first-mark-and-maintenance). The bar
budget is an explicit model input. End-of-bar volume cannot establish
queue position or the executable budget at an earlier decision time.

For conditional portfolio and DCA orders, a 10% upward offset from 100
sets the level to 110. A high of 110 visits it. A high strictly below
110 does not visit it on the unquantized event path. Compact decimal
levels and grid products use exactly representable integer factors
and a single final division. Values beyond that representation retain
binary64 arithmetic. This preserves the modeled touch rule without
rounding the source candle. See [intrabar tick rules](fast_intrabar.md)
for the distinct bracket adapter.

A due FOK replacement is checked at its own matching priority, after
any earlier fills, against full executable quantity, size minima, fees
and post-fill margin. The working order retains its standing priority and
aliases until the replacement passes those checks. A standing fill or
cancel can retire the target first, making the replacement ineligible.
Waiting children and untriggered stops keep their existing activation rules.
Rust requires `native_event_chronological_fok_replace_v2` for this command.

Chronological linear orders check margin and fees when a fill is feasible.
For scheduled native-currency orders with ordinary Gross margin, admission
also checks the projected exposure from working orders. A pending order
can consume that admission capacity while cash, NAV and held-position
margin stay on the actual ledger. Fills transfer exposure into the held
position and an effective cancel frees the unfilled commitment.

The bracket constructor uses post-entry-fee initial-margin admission and checks
maintenance/protection in path order. It does not force a terminal exit by
default; request `close_on_last_bar=True` only when that is your experiment.
Reference/Numba/Rust remain separate explicitly selected backends. Multi-TP and
net-outcome reporting require the selected backend's actual capabilities.
The bracket family enters at its eligible open; it cannot represent the
strategy's limit entry by replacing a signal or supplying a TP level. Use the
event route for explicit limit, stop-limit and parent/OCO orders. In V4 a buy
limit fill is capped at its limit price and a sell fill is floored there,
including the declared adverse-slippage model; gap improvement stays explicit.
The event constructor defaults to Python; Rust is an explicit capability-gated
choice, not a speed promise. Existing legacy constructors/contract IDs retain
their historical financial conventions.

The V4/V5 compiled timing fingerprint uses the complete UTC open and close
calendars, the exact source submission and expiry timestamps, and the ordered
primitive tape. A direct V4 static command must use an exact close label from
that calendar, including for amendments and cancellations. V4 rejects an
off-calendar command before opening the account. Compatibility callback runs
with audit retention also expose
`chronological_command_provenance_v1`. Each batch names the callback, its
context cutoff, the effective bar close label and its row range in the
scheduled tape before quantity preflight. This evidence covers the engine's
callback boundary. A static tape or an external feature producer needs its
own source and data-access evidence for a causal claim.

A V4 static producer can record its actual delivered input window using
`chronology.prepare_order_tape`. Pass the exact OHLCV frame or aligned
symbol-to-frame mapping with aware close times in the index and only lowercase
`open`, `high`, `low`, `close` and optional `volume` columns. Declare the ordered
symbol roster, lookback bars, producer manifest SHA-256, and
`(effective_close, cutoff)` schedule. The entire schedule is validated before
the first producer call.
For each decision, the producer receives a detached immutable window of
completed bars, with the cutoff at or before the Open that can execute the
command. The producer returns an immutable tuple of ordinary
`OrderCommand` rows at that decision's close label. The row ordering,
window contents, calendar and market are bound before account creation.

```python
tape = chronology.prepare_order_tape(
    frame, symbols=("BTCUSDT",), schedule=((closes[2], closes[1]),),
    lookback_bars=2, producer=produce_orders, producer_sha256=producer_manifest_sha256,
)
result = event.simulate(data=frame, symbols=("BTCUSDT",), order_commands=tape)
```

Save `tape.payload` and retain `tape.identity` in an independent custody
manifest. Read the sealed JSON with
`CausalOrderTapeV1.from_json(payload, expected_sha256=...)` from
`quantbt.core.causal_order_tape`. Result metadata
`chronological_static_tape_provenance_v1` records the bound tape and
decision windows. Raw V4 command sequences identify their source as
`caller_supplied`. The evidence describes data delivered through this
route. A producer's closure, external reads, fit inputs and data ownership
still require its own review.

Audit retention now supplies automatic closed-position net reporting on the
qualified Python event, reference/Numba bracket and Rust routes. For example:

```python
from quantbt import ChronologicalOHLCV1, QuantBTEndpoint

event = QuantBTEndpoint.event_driven_chronological(
    chronology=ChronologicalOHLCV1(opening_ns=opening_times, path="OLHC"),
    input_mode="orders", backend="rust", initial_capital=20_000,
)
bracket = QuantBTEndpoint.intrabar_bracket_chronological(
    path="OLHC", backend="rust", initial_capital=20_000,
)
```

`opening_times` is the immutable tuple of actual UTC nanosecond bar opens;
event data timestamps are closes. Choose the scenario rather than assuming
OLHC was the observed market path. Python chronological event and reference/Numba
bracket sources bind actual committed fill/fee/funding facts to every retained
account mark. Missing, truncated or unsupported facts remain unavailable.
The [accounting guide](outcome_accounting.md) describes scope, carry-in,
correction and explicit asynchronous action authority.

`closed_outcomes_v1` reports profitable completed **net position episodes**,
not profitable bars, fill count or TP count. Partial exits with a runner remain
open. Synchronous campaign metrics require the recorded action roster; pending
settlement/repayment is not completion. Missing source/cost/scope authority is
unavailable; zero closed support means undefined win rate. A path alone cannot
supply this authority: audit facts and successful reconciliation are required.

See the [current matrix](upgrades/q121-16/OHLCV_EXECUTION_MATRIX.md),
[execution clocks](contracts/v1_1_execution_clock.md),
[intrabar assumptions](fast_intrabar.md) and
[candidate migration](upgrades/q121-16/migration.md).

## When to use BAR1M

Check [minute validity and parent receipt boundaries](upgrades/p0/bar1m.md) before preparing inputs.

**Opt in to BAR1M when a higher-timeframe strategy depends on execution within
that interval.** Typical cases include resting GTC limits, amend/cancel timing,
partial fills and a supported actual-fill TP/SL bracket. One-minute data narrows
the sequence of possible touches and lets the selected model apply minute-level
volume limits. This can expose fill and PnL differences hidden in a 15-minute
or hourly candle and help design a paper execution comparison.

Keep the signal at its original timeframe. For a signal received at the UTC
10:15 close of a 15-minute bar, the first execution minute in the close route
is 10:15–10:16. A new order from that signal cannot use a price touch in
10:14–10:15. The native ledger records eligible execution at the modeled close
and the actor sees each report at its configured receipt frontier. Supply the
complete minute coverage, use the declared participation cap and inspect the
result's order/fill clocks and source fingerprints.

| Workload | Route to select |
| --- | --- |
| Cash-spot GTC limits with minute-close matching and shared participation | [Rust native-currency strategy endpoint with BAR1M close inputs](#modeled-bar1m-cash-spot-close) |
| Cash-spot GTC limits and supported amend/cancel or one `ActualFillBracket` with finer modeled order | Same endpoint with explicit `modeled_path` (`OHLC` or `OLHC`), and the arrival and lifecycle options documented below. Run both paths when the within-minute order can change the outcome. |
| Trailing stop updated at the strategy's bar close | [Intrabar bracket](fast_intrabar.md#execution-semantics) with a declared trailing value. The updated stop first applies in the next bar. |
| Trailing triggered by ordered Last, Mark or Index observations | [Native order algorithms](upgrades/q121-10/policy_examples.md#timing-and-budget-rules) with `AlgorithmTrailing` and independent executable liquidity. |
| Isolated linear with modeled maintenance, partial IOC and qualified mark, FX and quote depth | Same endpoint with [active maintenance](#modeled-bar1m-active-maintenance), including same-minute delayed action and scheduled funding. |
| One linear market and one trading campaign with a collateral-only account | Same endpoint with an explicit [gross collateral pool](#modeled-bar1m-cross-gross-pool). |
| Next-open execution with only parent OHLC data | [Explicit V4 chronology](#explicit-chronological-selection) on supported routes. |
| Finer risk inputs on a static native order tape | [Independent mark and FX point inputs](#independently-timed-marks-and-fx-for-native-orders) with executable opportunities on the tape. |

Trade OHLCV gives an interval and volume. It leaves queue priority, venue
latencies and the path inside each minute unobserved. Keep the two modeled path
results separately where a limit, TP and SL can compete. Use qualified
independent mark/FX for derivatives risk and an eligible executable quote for
liquidation. For venue calibration, compare the modeled fill, fee, receipt and
state to a trace from the corresponding venue and account profile.

On chronological V4/V5, provide the actual quantity step per symbol.
Rebuild both core and native together before comparing results near fee,
funding and maintenance thresholds. Three 0.1 lots at 10 with a debit
rate of 1/32 should cost exactly 0.09375. At this scale an extra floating
point increment can move a solvent position to the liquidation boundary.
The [event tests](../tests/q12116/test_event_economic_frontiers.py)
also close 0.3 in slices of 0.1 and 0.2. For liquidation readback, preserve
`liquidation_quantity_steps_v1` with the fill history so the audit can
reconstruct remaining lots independently. Older results without the
field retain their original quantity arithmetic. Use binary64 precision
limits when interpreting very large products or long decimal expansions.

At a V4/V5 funding cutoff, the account nets the signed funding legs
before checking maintenance. Changing the order of symbol columns must
preserve that net when the same positions are held. The engine sums
the contributions of the projected book for initial and maintenance
margin on each proposed fill. This requires a scan across instruments.
Equality with positive maintenance still blocks an increase in exposure.
For example, three unit longs at 1 with rates 0.009, 7/1024 and -0.009
owe exactly 7/1024. The [permutation tests](../tests/q12116/test_simultaneous_account.py)
cover a solvent account one representable increment above maintenance.
The [reporting example](../tests/q12116/test_simultaneous_funding_report.py)
checks that two offsetting debits and credits still leave the smaller
funding cost of 0.01 in closed PnL. Keep each symbol's entitlement and
use the net posting per bar when reconstructing cash. Re-run on a matched
core and native pair if a prior build rounded away a leg. Preserve the
original archive for comparison.

Keep actual order priority fixed in that comparison. Two commands
competing for capital or liquidity can change each other's outcome.
Use effective arrival times from the selected profile, and distinguish
fixing, payment and client receipt. The [shared account examples](../tests/q12116/test_same_tick_feedback.py)
rebuild cash and inventory across cold resumes. For example, a payment
at a scheduled maintenance check can trigger a partial close even when
the client receives the bill later. A payment after that check cannot
retroactively trigger it. Resume at supported bar or callback boundaries.

For long chronological V4/V5 studies, retain the entire checkpoint.
A nonzero equity rounding remainder travels in a tagged `QBTEQ001`
body extension on the native full-session and bar-stream routes.
With zero equity remainder this extension is omitted. Earlier
packets start with zero equity remainder. Re-run the prefix to recover charges
lost in earlier builds. Use the same corrected build for restore and
keep the old packet and matching artifact for rollback. Older readers
cannot be assumed to accept the extension. A NAV scalar alone cannot
resume an account. [Seeded cold cuts](../tests/q12116/test_residual_stream_restore.py)
cover eight successive resumes per path. The engine retains binary64
rates and charges. On capacity liquidation it rounds each fee component
and posts their sum. Audit the actual posted amounts alongside the
[ideal decimal tariff](../tests/q12116/test_long_ledger_decimal.py).

When auditing a V4/V5 exit, compare signed fill cash flows over the
whole position, including both sides of a reversal. For example, buy
one at 100 and two at 101, then sell one at 102 and two at 100.
The realized gross is exactly zero in this fixture. Rounding the
displayed average entry before allocating the two exits can turn
a break-even trade into a win or loss. The chronological observers
carry the unallocated cost through partial closes. A reversal exhausts
the preceding position's share and opens the residual at the fill price.
The [cash-flow checks](../tests/q12116/test_closed_book_invariance.py)
also cover liquidation fees. Prices and monetary outputs remain binary64.

Keep the full native packet for a [cold resume](../tests/q12116/test_entry_cost_restore.py).
An open entry cost remainder or partial episode gross can add a
`QBTAC001` prefix before the equity extension. Use a compatible reader.
Untagged legacy packets lack the lost entry cost. Historical reports
preserve the amounts recorded by their original producer. To correct
a past study, replay from before the first affected fill and retain the
old artifact with its report. For shared accounts, reconcile internal
transfers separately from external fills. Check each wallet in its own
units before applying FX. A late correction posts the difference from
the previous funding amount and has its own receipt clock.
[Examples with two owners and signed fees](../tests/q12116/test_closure_history.py)
use declared maker and taker roles and a fixed FX frame.

When changing resolution, pin the strategy and trailing update clocks and
preserve the opening discontinuities. Compare the first eligible trigger,
then the executable price under the chosen order type. For example, a long
entered at 100 with TP 105 and SL 98 can reach 105 in minute one, then trade
97, 106 and 101 in minute two. Replacing those minutes with one OLHC bar
loses the earlier 105 and selects the stop. A gap from 100 to 94 can also
turn a stop-market fill at 94 into an interpolated touch at 98 on a merged
bar. Keep both outcomes labeled by resolution and path in sensitive studies.
The [minute tests](../tests/q12116/test_resolution_bar1m.py) also show why
the actual-fill bracket's trigger and its next eligible fill are separate.

The example below uses the existing strategy endpoint. BAR1M is selected by
passing the typed `market_inputs`. Default strategy, WFO, and RI/APF calls keep
their existing market preparation. The [runnable cash-spot fixture](../tests/q12116/test_oma_bar1m_public_close.py)
checks that the actor sees the signal at the parent close, the order uses the
execution minute, and the fill remains hidden until its receipt clock.

## Modeled BAR1M cash-spot close

`Bar1MCloseInputsV1` from `quantbt.contracts.bar1m` selects the modeled
cash-spot close route. It accepts the qualified parent signal, the minute
coverage of that parent and a separate trade-minute source. By default the
trade source supplies the minute immediately after the parent closes.
Set `execution_interval=DataIntervalV1(start_ns, end_ns)` to opt in to
consecutive execution minutes. Start at the UTC parent close and provide
each whole minute in that interval. Declare the UTC clock origin, asset
basis, participation and receipt assumptions. The audited financial request
supplies the spot account, integer tick/lot grid, order policy and clock horizon.

```python
endpoint = QuantBTEndpoint.event_driven(
    input_mode="strategy", backend="rust", profile="audit",
    accounting_backend="native_currency_v1",
)
result = endpoint.simulate(
    financial_request=spot_request,
    market_inputs=qualified_close_inputs,
    strategy=actor,
    feedback_policy="SEALED_BATCH_FEEDBACK",
)
```

In `on_order_event`, `context.parent_bar_close(instrument_id)` returns the
parent selection when visible at the received clock. The trade minute is
used by the native matcher at its own close. Participation caps using integer
lots, order arrival and client feedback use the existing native owner. The
result retains the execution plan and the separate source fingerprints.

For continuation, `quantbt.planning.bar1m.prepare_bar1m_close` prepares the
same plan for `Bar1MCloseStreamV1` in `quantbt.backends.bar1m_stream_adapter`.
Use an audited request with an explicit empty `CarryBundle`, admit cumulative
horizons through the stream, and persist `checkpoint.manifest()` alongside
`checkpoint.packet` and its expected seal. Restore checks the plan, native
progress and caller bytes before the next callback.

For this one-instrument route, orders share each minute's participation
capacity. GTC orders retain unfilled size across consecutive minutes. The
interval models execution at trade closes. Leaving `market_inputs` unset
skips minute preparation. See the
[C1.1 installed result](upgrades/oma/convergence-a182c-close-stream-installed.json)
and the [C1.2 installed result](upgrades/oma/convergence-a185-multi-close-installed.json).

The explicit `modeled_path="OHLC"` or `modeled_path="OLHC"` option
selects the completed-minute path for one funded cash-spot account. Its
initial scope supports plain lot-sized GTC limits with a stable revision
accepted before the minute opens. A later order waits for an eligible
minute. The account and both sides of the path share one volume cap per
minute. The modeled ledger commits at close and the client sees eligible
reports at the later of market receipt and the configured feedback clock.

The audit getter `result.native.modeled_bar_path_fills_v1()` links a
fill to the native operation, source interval, path segment and distance
in ticks. Segment and distance describe the assumed path. A pending
terminal execution error is published at the same frontier and leaves
committed facts available in the partial audit. This path scope has
local qualification on both core roles with the dedicated native build.
The full BAR1M capability remains opt-in and its coverage is tracked
in the OMA guide. [C1.3 installed result](upgrades/oma/convergence-a189-a190-modeled-path-installed.json)

With `modeled_arrival_policy="equal_thirds_v1"`, the specified minute
interval also accepts plain GTC limit arrivals during execution. The
policy assigns each of the three OHLC or OLHC segments one third of
the minute. An arriving order can first use the next distinct modeled
tick. A flat OHLC minute supplies the opening price for resting orders
and has no later modeled tick, even with positive volume. The close-only
profile can match an eligible order arriving inside that minute at the close.
The equal-thirds path applies admission and funds checks in modeled order
at the close, and the usual feedback frontier governs publication.
The audit exposes `modeled_arrival_at` for a fill from an order admitted
in that minute. Source checks cover this route and checkpoint cuts.
Installed qualification and native protection are tracked in the guide.
[C1.4 source receipt](upgrades/oma/convergence-a192-modeled-suffix-source.json)

`modeled_lifecycle_policy="native_limit_lifecycle_v1"` adds ordinary
cash-spot GTC limit amendment and cancellation to that explicit
equal-thirds path. The request uses the existing per-command latency
and needs a typed native capability with sequential or sealed feedback.
A touch already eligible at the effective tick executes first. Valid
amendments use the remaining path and native priority rules. The audit
retains the accepted revision of earlier fills. Commands, ledger effects
and client receipts keep their existing close/publication boundaries.
An order takes one pending lifecycle action. A second amend or cancel
submitted while the first action is pending gets `ORDER_ACTION_ALREADY_PENDING`
at the receipt frontier. Submit the next revision after the earlier response.
The qualified scope and artifact evidence are recorded with the option.
[A198 lifecycle source receipt](upgrades/oma/convergence-a198-native-lifecycle-source.json) ·
[A198 lifecycle installed receipt](upgrades/oma/convergence-a198-native-lifecycle-installed.json)

The equal-thirds lifecycle path can also carry one native
`ActualFillBracket` on the same cash-spot account. Ordinary GTC orders can
amend or cancel. The bracket owns its parent and reserved child IDs. Both
share the minute's participation limit and the native balance. An
amendment can reserve proceeds from a protective fill once that fill is
committed at its path cursor. Publication to the strategy still follows
the receipt frontier. The combined request requires the native
`modeled_bar_path_lifecycle_protection_v1` capability. This cash-spot
route rejects active derivatives maintenance before starting the owner.

BAR1M protection accepts the native `ActualFillBracket` profile. The planner
rejects `AlgorithmTrailing`, client-managed brackets and separate trigger
observations on that profile. Preserve the parent strategy's declared trailing
clock when adding minute data. A triggered sell stop-limit remains working
through a gap below its limit. It can execute on a later eligible touch with
remaining minute capacity. Posting follows the modeled close and client
feedback follows the receipt clock.

With BAR1M fill-OCO, a partially filled TP retains its remaining lots
until cancellation takes effect. Once a stop fill cancels that TP,
the native bracket rechecks the released lots before advancing the
path. Any new stop child needs a later eligible price visit and unused
minute capacity. A single touch cannot fill both the original stop and
its new child. [Worked gap example](upgrades/q121-10/oco_bracket_profiles.md#bar1m-after-a-partial-take-profit).

### Which fee applies to a resting limit?

Modeled BAR1M path fills use the **taker** schedule, including a GTC limit
that rested through the previous minute. A minute candle cannot establish
queue priority or whether the order provided liquidity. Use this convention
when estimating costs. Do not assign a maker rebate based on time at rest.

For static quote fees, each partial fill is rounded separately in the fee
currency. The minimum applies to the magnitude, with the sign taken from
the configured rate. A negative rate can therefore credit the minimum
even when the unbounded fee rounds to zero. A zero rate with a positive
minimum still charges that minimum. Set both to zero for a fee-free run.

In the [two-minute cash-spot example](../tests/q12116/test_p0_bar1m_fee_side.py),
the OHLC scenario buys 4 and 6 at 95, then sells 4 at 106 and 3 at 91.
Starting with 20,000 leaves 19,747 before fees. With a maker minimum
of 17, a taker minimum of 3 and a taker rate of 0.00001, the four fills
leave 19,735. Changing the taker rate to −0.00001 gives 19,759.

### BAR1M when the next Open crosses both resting exits

In the cash-spot fill-OCO profile, a TP can already own lots when the
stop-limit triggers. Take the [one-tick OHLC example](../tests/q12116/test_gap_rebound_child_priority.py).
The first minute has prices 95/107/92/96 and capacity 11. The parent
buys ten at 95. A four-lot TP sells one at 106. The dip to 92 arms
the stop for six lots after the minute has used all its capacity.

With ten lots of capacity at the next Open of 112, the earlier TP sells
its remaining three. That fill cancels the six-lot stop child. The
replacement must wait for another eligible price visit. At zero fees
and a separate base valuation of 100, the two paths give these results.

| Second minute O/H/L/C | Further execution | Cash | Base lots | NAV from 20,000 |
|---|---|---:|---:|---:|
| 112/112/112/112 | None | 19,492 | 6 | 20,092 |
| 112/113/112/112 | Sell six at 113 | 20,170 | 0 | 20,170 |

Keep order IDs when comparing paths. An existing stop can fill at the
Open if the first minute already completed the TP quota. The
[V4/V5 owned market stop](../tests/q12116/test_owned_tp_then_stop_rebound.py)
has its own trigger and priority rules. Identify the protection profile
before using either example as an oracle.

### BAR1M after the parent fills again

For the cash-spot `ActualFillBracket` with `anchor="activation_vwap"`,
the activation policy determines **when the prices freeze**. The quota
for a triggered TP can still grow with later parent fills. The account
deducts actual exits and pending commitments before submitting another
child. With `oco="fill"`, reaching the stop does not release lots
already committed to a TP. **A stop can trigger with no free lots to sell.**

Consider a buy limit for six lots at 95. The first minute fills two at
92. The next minute has O/H/L/C of 100/103/88/96 and ten lots of
capacity. Use one-tick visits, zero fees, a TP ten ticks above the
anchor, a stop three ticks below and a sell limit four ticks below.

| Activation | TP share | Path | Second-minute executions | Base left |
|---|---:|---|---|---:|
| First fill | 100% | OHLC | Sell 2 at 103, buy 4 at 95 | 4 committed to TP |
| First fill | 50% | OHLC | Sell 1 at 103, buy 4 at 95, sell 3 at 88 and 2 at 89 | 0 |
| First fill | 100% | OLHC | Buy 4 at 95, sell 6 at 88 | 0 |
| Full fill | 100% | OHLC | Buy 4 at 95, sell 6 at 90 | 0 |

First-fill activation uses 92. The visit to 102 triggers the TP and
the next eligible tick at 103 fills it. With a half-size TP, the first
stop fill frees the two lots still committed to the TP. The second
stop needs another price visit and enough unused capacity. With nine
lots of capacity, one lot stays reserved. Full-fill activation instead
uses the weighted price of 94 and leaves the first two lots without
this bracket until the other four fill.

Run both paths and inspect the [fill and wallet checks](../tests/q12116/test_bar1m_activation_reversal.py).
For a strategy that requires simultaneous exit rights over the same
inventory, verify that its account model supports those rights before
using this profile. Candle data alone cannot establish the observed
order of these trades.

## Independently timed marks and FX for native orders

`PointRiskMarketInputsV1` is an opt-in for the same static Rust
native-currency orders endpoint in audit mode. Use it with an audited
synthetic isolated linear account and an explicit V2 risk policy and
report request. Bind a qualified `financial_assessment` point mark to
the instrument and, when supplied, bind a separate point FX source to
the settlement currency. Declare a UTC origin, a whole-minute risk
interval and stable native source, event and revision IDs. The mark has
one point per declared minute. FX has its own point schedule.

The planner admits updates at their source availability time and
preserves their economic, knowledge and received clocks in provenance.
Funding and maintenance events still enter through the financial request.
The native risk report uses committed point prices with their age limits
and reports unavailable inputs when their eligible observations expire.
Liquidation execution uses the explicit executable opportunities on the
native order tape. A trade bar cannot supply mark, FX or executable
liquidation authority on this route. Read the plan fingerprint and
projected point records in `result.metadata`. Existing default orders
keep the existing risk path without this optional input.

For continuation, pass qualified inputs with cumulative audited horizons
to `quantbt.planning.point_risk.prepare_point_risk` and pass each lowered
request to the existing `NativeFinancialStreamSessionV2`. Keep the source
identity and ID ranges stable across horizons. The native checkpoint
preserves committed risk state and pending receipts.

[Installed A200 scope and artifact evidence](upgrades/oma/convergence-a200-point-risk-composition-installed.json)

## Modeled BAR1M active maintenance

Set `Bar1MCloseInputsV1.active_maintenance` with a
`Bar1MActiveMaintenanceInputsV1` sidecar to simulate an isolated linear
position using the same Rust strategy endpoint. The sidecar supplies
qualified mark and settlement FX points, an in-minute native
`maintenance_check` mandate, and independent `Bar1MExecutableQuoteV1`
records with synthetic price, depth and source clocks. A mandate
without a quote declares zero executable depth. Use the equal-thirds
path and lifecycle policy with one native `ActualFillBracket`. The
profile starts flat with settlement cash, uses a fixed grid and submits
the mandate without additional order latency.

The native agenda applies already eligible touches before point updates
at the same modeled cursor, then evaluates the declared maintenance
mandate. For ordinary and bracket orders, it assesses margin using
the mark and FX information already committed and still valid at the
admission or touch cursor.

In the [physical hedge example](../tests/q12116/test_bar1m_cover_increase_clock.py),
a resting buy closes six shorts at 101 as the modeled price falls.
An order to add 20 longs arrives one nanosecond earlier, at the touch,
or one nanosecond later. Before the touch, gross initial margin covers
36 lots. At the touch the existing order executes first, so the new
order needs margin for 30 lots. With the fixture's mark, funding and
fees the minimum starting balances are 130 and 108 respectively.
The shared seal and client receipt times conceal this difference.
Use the ordered reports to identify which balance was available at admission.

On breach it cancels accepted protection before the IOC.
For a standing GTC limit, a cancel or amend effective at the maintenance
cursor is processed before the mandate. A later edit keeps its command ID
while maintenance retires the working order. Its response may confirm
an already canceled order or reject an amendment with
`ORDER_ALREADY_TERMINAL`. Reconcile each command separately. The terminal
remainder is cumulative. A second confirmation releases no additional
funds and cannot suppress the maintenance fill.

Active BAR1M requires zero PLACE latency. Orders from a later callback
can already have an ID in the sealed minute's agenda. A PLACE awaiting its
own cursor with no fills or reserve cannot block or be canceled by an
earlier mandate. Admission still evaluates it at its own cursor using the
book left by prior executions. An outstanding maintenance IOC retains its
priority. The IOC can use only the declared quote depth. Any unfilled
position and liabilities stay in the native account. The modeled
ledger posts at bar close and delivers the ordered receipts at the
configured publication frontier. Source observations retain their own
economic, availability and receipt clocks. The native fill audit
identifies the mandate and the independent quote for each maintenance fill.

Maintenance reduces the current one-way position. An open long needs a
sell IOC backed by bid depth. An open short needs a buy IOC backed by
ask depth. A quote on the opposite side supplies zero executable depth.
The one-way `ActualFillBracket` requires a **buy** entry template.
A sell entry for that bracket raises `UNSUPPORTED_MODELED_BAR_PATH_PROTECTION`
before execution. Ordinary GTC orders may establish a net short while the
buy template is unfilled. Physical hedge brackets have a separate contract.

To re-check maintenance at later cursors, pass `additional_checks`
with distinct order, task and command IDs. The first and additional
mandates form a strictly increasing sequence of at most eight checks.
Each mandate cites the current mark and FX for its minute and may cite
one independent quote. Each quote belongs to one mandate. A fresh
check uses the current residual lots and cash after earlier postings.
If the account has recovered, the check creates no order. The
`bar1m_repeated_maintenance_v1` capability is required for this plan.
`declared_maintenance_event_ids` lists the plan's mandate roster.

Use the same `Bar1MCloseStreamV1` for cumulative admission and checkpoint
restore. The source plan is fixed, and partial results expose eligible
source records through the receipt cutoff. This profile covers one
synthetic isolated linear position.

For delayed action within a modeled minute, supply two native maintenance
checks. The detection check uses its eligible mark, FX and any payment
due at that cursor. The later arrival check cites the detection event ID
and its own current inputs. Bind a quote observed after detection and
eligible at arrival, or declare zero executable depth. A detection records
whether the account breached. At arrival the native engine checks the
current ledger again. Recovered headroom produces no IOC. The request
requires `bar1m_delayed_maintenance_v1`. The separate cross-minute
profile uses `bar1m_cross_minute_maintenance_v1` to retain an authorized
detection across a sealed close. The native account reevaluates risk
and eligible execution depth at the later arrival.
[Cross-minute profile and clocks](upgrades/oma/NEXT03_MODELED_ACCOUNT_PROFILES.md#bar1m-maintenance-across-a-seal)

For a single authored funding pair, set `active_maintenance.funding`
to `Bar1MFundingInputsV1`. It binds an entitlement and its payment
within one execution minute. Entitlement snapshots actual lots at its
modeled cursor. A later or same-cursor maintenance check cites the
payment in its causes and reads the cash after booking. The native ledger
books at the sealed close and retains the funding source IDs. Client
funding and dependent fill/order feedback use the later of the source
receipt and the bar publication frontier. The request requires
`bar1m_intraminute_funding_v1`.

Use `additional_funding` to append later pairs in chronological order,
with one complete pair per execution minute. Each entitlement uses
actual lots at its own cursor, including any earlier partial reductions.
A pending funding receipt also holds dependent feedback from a later
modeled close, including a minute with no funding pair. The extended
schedule or cross-close receipt requires `bar1m_multi_minute_funding_v1`.
The native cash and carry audit cover these payments.
[Funding corrections and episode custody](#bar1m-funding-corrections-and-episode-custody)
describe the funded output for the opt-in active maintenance profiles.

[Installed A201 active maintenance](upgrades/oma/convergence-a201-active-bar-maintenance-installed.json) ·
[Installed A203 repeated checks](upgrades/oma/convergence-a203-repeated-bar-maintenance-installed.json) ·
[Installed A204 funding](upgrades/oma/convergence-a204-bar1m-funding-installed.json) ·
[Installed A206](upgrades/oma/convergence-a206-bar1m-composed-risk.json)

## Modeled BAR1M cross gross pool

Set `Bar1MCloseInputsV1.cross_margin_pool_id` on the active maintenance
route to bind two declared gross accounts to one modeled collateral
pool. In the collateral-only profile, the first account holds the linear
trading campaign and its orders. The second contributes eligible settlement
cash. The native risk engine assesses the pool
before an immediate maintenance IOC and books actual fills, fees and
positions to the trading account. Audit output preserves both accounts.

The base shape is one linear market, one campaign and one immediate
maintenance check. Where the installed native declares
`modeled_bar_path_cross_market_maintenance_v1`, use
`Bar1MCrossMarketInputsV1` for the separate two-market, same-settlement
profile with a prior-seal hedge entry. Use its independent mark inputs
and executable primary-side quotes. Risk for the hedge entry uses the mark
and FX at its first Open touch. Journal posting stays at that minute's
seal and client feedback follows the receipt clock. Physical hedge sides and
pooled
funding have separate acceptance gates.
[Two-market profile](upgrades/oma/NEXT03_MODELED_ACCOUNT_PROFILES.md#bar1m-coherent-cross-market-maintenance) ·
[Unified plan and tests](../upgrade/implement.md#a206r--cross-gross-mô-phỏng-và-thanh-lý-có-arrival-riêng)

### Delayed maintenance on the two-market pool

An installed native descriptor with
`bar1m_cross_pool_delayed_maintenance_v1` accepts one
`bar1m_maintenance_detection` and its linked arrival inside the next
execution minute. Use the same optional BAR1M route and cross-market
inputs. The quote-free check records breach using the marks and FX
available at detection. At arrival, the native ledger reassesses risk
and uses the eligible primary-side quote. A recovery retains working
protection. A remaining breach can retire that protection and place
one reduce-only IOC. Fees, realized PnL and cash follow actual fills at
the close. Client feedback waits for the declared receipt clock.
Both pool members need a margin policy valid from detection through
the arrival seal. The planner reports `BAR1M_RISK_POLICY_COVERAGE`
before it opens a session if that coverage is missing.

Use this profile for one trading account and one collateral-only
account with two one-way linear instruments in the same settlement
currency. The public `1.3.0` core rejects this combination at planning.
A NEXT-07 core paired with the public `0.4.5` companion rejects it at
capability negotiation before opening a session. [Profile, examples and
limits](../upgrade/QUANTBT_NEXT07_BAR1M_CROSS_POOL_DELAY_GUIDE_VI.md) ·
[Installed phase evidence](../upgrade/implement.md#next-07-delayed-cross-pool-exit)

### Multiple delayed mandates with separate settlement wallets

Use `bar1m_cross_pool_multi_delay_v1` with the optional two-market
pool. It accepts up to four distinct detection/arrival pairs across
seals. With default admission, each quote serves one mandate. A later IOC reassesses the
same pool after earlier fills and fees. For separate wallets, declare
the second quote asset and bind the FX source for each settlement at
each cursor. A qualified funding pair can settle before the first
arrival. A later arrival reads that same payment from the ledger.
[Profile and deterministic examples](../upgrade/QUANTBT_HEDGE_POOL_BAR1M_PORTFOLIO_MARGIN_GUIDE_VI.md#hp10--chạy-chung-settlement-mandate-và-mở-rộng-venue-risk).

Use `Bar1MPooledMaintenancePriorityV1(arrival_event_ids=(...))` in
`active_maintenance.pooled_priority` on a qualified two-market or two-trader
hedge pool to rank two to four explicitly linked delayed arrivals. Arrivals
at the same clock run in that order. They may cite the same executable quote.
Each reassesses the pool after earlier postings and may spend only the quote
lots still available after earlier actual fills. A zero-depth remainder skips
the arrival. The native fill proof records the quote and priority. This
profile requires `bar1m_pooled_maintenance_priority_v1`.

On the original one-trader, two-market profile, `additional_collateral_accounts` can declare
one or two additional collateral-only members in request account order.
Use matching gross risk policies and existing settlement wallets. Only
the primary account places orders. This profile requires
`bar1m_expanded_collateral_pool_v1`.

With two traded settlement currencies, `Bar1MCollateralFXInputsV1` can
bind a third funded denomination to one collateral-only donor. Supply the
donor's haircut schedule and a qualified `asset_id/reporting_asset_id`
FX point source. The bootstrap point must be available before the
scheduled hedge entry and remain valid through the first seal.
Later maintenance mandates cite the latest eligible
point and carry its valuation through the required decision or seal.
The donor keeps the native balance. Matching, fees and funding use the
original instruments' settlement wallets. This profile requires
`bar1m_cross_pool_collateral_fx_v1`.

The two-market funding schedule accepts up to four authored pairs in
distinct execution minutes through `funding` and `additional_funding`.
The first pair follows the first detection and pays before the first
arrival. The native ledger posts each signed payment at its own minute
seal to the primary instrument's trading wallet. Its client receipt
retains the source availability barrier. Extended schedules require
`bar1m_cross_pool_funding_schedule_v1`.

### Two trading accounts and a third traded settlement

Set `Bar1MCloseInputsV1.trading_accounts` to the first two accounts in
request order on the modeled cross-market route. Both accounts can
submit a fixed-lot GTC limit on each market before the first Open.
Each additional market has a qualified opening price and shared
participation budget. The primary retains its native bracket on the
first account and can process explicitly ranked maintenance IOCs for
either trader using the remaining eligible quote depth.

Declare `third_market` with an independent trade tape, mark binding and
settlement FX. All three markets then use distinct traded settlement
currencies. The FX rates price the pool at each required cursor while
fills, fees and funding post to the instrument's own currency.
Additional pool members can contribute collateral in the traded
currencies.

Provide up to four predeclared funding pairs in `funding` and
`additional_funding`. Distinct wallets may fund at the same minute.
The native ledger uses actual position size at fixing and posts each
payment once at seal. The audit retains account, instrument, lot,
entitlement, signed posting and source clocks.

This is an optional BAR1M profile for a modeled execution path. It uses
`modeled_bar_path_pooled_market_v1` and
`bar1m_two_trader_cross_pool_v1`. The third market and owned funding
require `bar1m_three_traded_settlement_v1` and
`bar1m_owned_funding_schedule_v1`, respectively. Additional markets
take their declared entries at the first Open and contribute to pool
risk thereafter. The path models price touches under declared
assumptions. [Guide and oracles](../upgrade/QUANTBT_HEDGE_POOL_BAR1M_PORTFOLIO_MARGIN_GUIDE_VI.md#hp10--bar1m-hai-trader-và-ba-settlement-giao-dịch).

### Physical hedge traders and delayed maintenance on one market

Use a qualified native companion with
`bar1m_physical_hedge_pool_roster_v1` for two declared traders in a
shared gross pool, one linear instrument and one settlement currency.
Bind Long and Short order IDs to their physical accounts with
`hedge_order_sides`. The primary account owns native protection.
GTC orders from both traders compete for the same modeled minute
volume. Fees and realized cash post to the account that trades.

`bar1m_physical_hedge_pool_delayed_maintenance_v1` supports one linked
detection and reduce-only IOC targeting a bound side. The quote must
belong to the arrival minute. The engine checks the pool again at
arrival and applies actual depth and native cash limits. A recovery
retains protection and a continuing breach can reduce the named
side. The other trader's reserves and bracket stay under their own
order owner. Modeled fills post at the close and are delivered at the
configured receipt clock. [Qualification scope and tests](../upgrade/QUANTBT_HEDGE_POOL_BAR1M_PORTFOLIO_MARGIN_GUIDE_VI.md#hp7--mô-phỏng-theo-dữ-liệu-đã-có)

For overlapping delayed mandates on the two-trader hedge pool, use
`bar1m_physical_hedge_pool_multi_delay_v1`. Each detection cites one
distinct arrival. Default admission requires distinct arrival clocks and
quotes. Use pooled maintenance priority to authorize a shared clock and quote.
The agenda checks the pool at each
arrival after all earlier postings. A recovered pool skips the later
IOC. Checkpoints retain each detection by its original event identity.

For two linear markets in different settlement currencies, set
`cross_market.quote_asset_id` and bind both a mark and settlement FX
to `cross_market.mark_points`. The cross-market plan requires the two
settlement FX sources at each maintenance assessment. Fees and realized
cash use their instrument's native wallet, while pool requirements use
the reporting currency. The capability is `bar1m_cross_pool_multi_settlement_v1`.
[Composition scope](../upgrade/QUANTBT_HEDGE_POOL_BAR1M_PORTFOLIO_MARGIN_GUIDE_VI.md#hp9--composition-bar1m-và-portfolio-margin-cấp-tài-khoản)

### Physical hedge and auxiliary-market maintenance

On the two- or three-market shared gross pool, use
`bar1m_physical_hedge_cross_market_v1` with scoped `hedge_order_sides`
for each order-owning account and instrument. Each side can own one
scheduled fixed-lot entry per auxiliary market, strictly before the
first Open. The entries share that market's opening participation
budget. The primary market retains its configured bracket. A pool
advance exposes the original instrument and physical side in the
position view, including after restore.

A linked detection and reduce-only IOC may target an auxiliary market
under `bar1m_cross_pool_secondary_ioc_v1`. Cite a timely executable
quote on that market, its minute and the declared mark/FX frontier.
The common agenda reevaluates the pool and uses the quoted market's
depth. The native fill proof identifies that market's bar, quote and
modeled cursor. Join its operation ID to the financial audit for
position and currency. Cash and fees post at seal and the client
receives the native report at the declared clock.

When a breached mandate has room to submit the IOC, the engine
retires standing ordinary GTC limits and protection on the target
account, instrument and side before the attempt. Cancellation and
reserve release use the existing native lifecycle with explicit
receipts. A zero-depth attempt can retire those orders and leave
positions and fees unchanged. Ranked arrivals skip when earlier
IOCs have exhausted their shared quote. Other sides and instruments
keep their orders. A pending lifecycle revision on the target
position still exits through the working-exposure guard.

### BAR1M funding corrections and episode custody

In a funded active maintenance plan, use
`Bar1MFundingInputsV1.corrections` to declare up to four successive
revisions in later covered minutes. Each revision cites the original payment
and, from revision two onward, its predecessor. The native owner
reprices the original entitlement, posts the signed difference once
in the original settlement wallet at the revision's minute seal and
preserves the source and report clocks. The request requires
`bar1m_funding_correction_v1`.

With the companion capability `bar1m_funding_episode_custody_v1`,
`result.native.modeled_bar_funding_episodes_v1()` exposes the native
audit rows delivered at the result horizon. Each original payment and
revision identifies the account, instrument, side, settlement wallet,
opening position operation, native fixing visit and signed cash
posting. A zero-lot fixing emits a row with no cash operation. The
rows keep amounts in their original currencies. The getter raises a
custody error when the retained data cannot prove a required link.
The result declares `funded_episode_attribution=NATIVE_POSITION_EPISODE`
when the native reader is available. This reports the reader's
capability. The returned rows keep their own release clocks.

If a fixing source arrives after the previous publication frontier,
the affected bar and later dependent feedback wait for that fixing.
Economic booking remains at seal, with funds and fills delivered at
the latest required receipt. This input needs
`bar1m_funding_fixing_receipt_v1`. A checkpoint using the older
publication contract for those inputs requires a fresh run from its
original source. Other funded plans retain their existing contract.
Use episode rows alongside the existing financial outcome APIs.

### BAR1M joint hedge stress

Opt in with two audited accounts in a single declared
`PortfolioMarginRiskProfileV1` pool, one linear instrument, explicit
hedge sides and active maintenance. Keep pool membership and the mark
scenario grid fixed. Each member must declare exactly one collateral
schedule for the settlement currency. The engine checks this before
admission. Use V2 point observations, linear unit collateral
and identical base and scenario FX. The ledger applies the committed FX
at each cursor to both valuations. An independent FX shock or haircut
is outside this profile. A stressed mark is never an executable quote.
At IOC arrival, recheck the pool and consume only eligible depth.
Read the physical postings and the later client receipts separately.
See the [executable example](../tests/q12116/test_bar1m_joint_margin.py)
for price recovery, a two-lot partial close and checkpoint recovery.
This grid models declared stresses. It cannot establish venue parity.

When only OHLC is known, report the path and the cost model with each
outcome. In the [bounded tick example](../tests/q12116/test_path_and_receipt_oracles.py),
a resting buy at 99 with SL 98 and TP 101 can exit either way for
O/H/L/C of 100/102/98/100. The 16 admissible ten-step unit walks include
one profit exit and 15 stop exits. Those counts carry no probability
interpretation and impose no bound on other paths or execution models.

## Distinct limit prices at the same modeled path fraction

On V4 and V5, an order on a continuous modeled segment reaches the
nearest eligible price on its symbol first. The engine then checks the
remaining orders again. Two different price levels can yield the same
binary64 segment fraction. The fraction in a report cannot establish a
price tie. At the same executable price the existing priority rules still
apply. An open gap is a single observation.

For example, use two resting buy limits in one OCO group. Submit three
lots at 10 first, then one at the next representable price above 10.
On a descent from 100 to 10, the one-lot order fills first. With a
subsequent close of 100, no fees and starting equity of 1,000, the
result is 1,090. Earlier builds could give 1,270. This fixture tests
numeric ordering. Use the actual instrument tick when generating orders.

At the final segment, a touch strictly before Close precedes funding.
A touch exactly at Close follows funding. On V5 the resting order is
matched before a new close cancellation. Check the fill phase and
funding entitlement together. Replay affected studies with matching
core and native builds. These rules do not infer a real tick sequence
from OHLC.

### Orders on different symbols sharing capital

V4/V5 model a synchronous segment across symbols. An eligible limit or
trigger reaches its level when the segment has covered the corresponding
fraction of its own price range. Compare distances from the original
segment start. Recomputing from intermediate rounded marks can break a
later tie. If the other symbol's interpolated mark rounds onto a level
that has not yet been reached, that book stays one representable step
short of contact. Orders at a true tie keep existing queue priority.

For example, start X and Y at 100. X descends to 98 and Y to 99.5.
A buy at the first representable value above 99 on X touches before a
buy at 99.75 on Y. With capital for only one order, submitting Y first
must not give Y the earlier fill. Set X's limit to exactly 99 and both
touch halfway through the segment. See the [shared capital tests](../tests/q12116/test_intermarket_price_priority.py)
for both directions, multiple fills and exact ties.

Re-run affected studies with matching Python and native artifacts.
Reported fractions and the maintenance crossing still use binary64.
The comparison resolves discrete order contacts on the modeled path.
It cannot infer how different markets actually moved within a bar.
