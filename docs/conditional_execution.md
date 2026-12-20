# Conditional orders and portfolio execution assumptions

**RETIRED for new work** — unordered candle matching, legacy DCA including
`static_legacy`, and legacy or `native_vectorized` portfolio rebalancing.
Read [active replacements and the fail-fast guard](ohlcv_execution.md#retired-execution-profiles).
Examples using these profiles are historical compatibility examples.


## Changing a protected target during a partial fill

When multiple strategies share the symbol, check the
[opposing owner examples](strategy_inventory.md#opposing-owners-on-the-same-symbol).
A signed reversal target can trade more than its absolute value to clear
opposing inventory. Protection follows the lots actually acquired.

For chronological V4/V5 with `OwnedProtectionV2`, use a fresh group ID
for a new cycle and set `allow_reversal=True` explicitly for reversals.
Use the actual per-strategy inventory to size the remaining change.
For example, moving from +5 to −3 requires selling 8. If only 5 execute,
the old protection ends at zero. The reversing GTC or unexpired GTD
order retains 3 lots when it has its own group and both bracket legs.
The legs stay inactive while flat. After the next fill, protection uses
the new quantity and cost basis. A cancel, expiry or superseding target
can still retire those leaves. IOC cannot carry them forward.

A partial stop exit locks out new exposure while it is closing. A partial
take profit also blocks additions unless the policy explicitly enables
`refill_after_partial_tp`. On V5 a standing stop can finish at Open before
a fresh decision enters at Close. Do not interpret a zero inventory sample
as either an order cancellation or permission to repeat an 8-lot sale.
Check the [fill, fee and lifecycle examples](../tests/q12116/test_target_flat_bridge.py).

## Minute risk and scheduled entries

* Use [chronological candles](ohlcv_execution.md) for modeled order
  priority. Preserve the source flags including `listed_mask` on **every**
  row, even when the position already has a stop. Reject a gap or use
  an explicit non-executable interval. Never pad from the first price.
* `max_drawdown_pct` measures drawdown on the reported equity samples.
  A short of 200 at 100 on 20,000 equity sees 16,000 at a high of 120
  before taking profit at 90 under OHLC. If the next sample is 22,000,
  sampled drawdown can be zero despite a modeled 20% excursion. Under
  OLHC that high arrives after exit. Measure path risk on ordered marks
  while inventory is active, including the mark before each close.
  Candle extrema alone cannot identify a venue's actual worst drawdown.
* Check `liquidated`, liquidation time, fills and the account adjustment.
  With the supported chronological full-closeout policy, read
  `chronological_liquidation_v1` for equity **before** closeout and MM.
  A zero terminal NAV can follow a signed deficit. It conveys neither
  the size of the deficit nor the price of an actual closeout.
* Feed a TWAP child only information available at its own decision.
  Use a completed history for impact. Do not backfill the beginning
  of a rolling series from future minutes or post OHLC4 at the Open.
  Check protection against actual inventory before increasing exposure.
  An exit must account for pending orders, late fills and cancel receipts.
  A schedule alone does not attach stop management to independent tasks.
* In the BB session example, 2% of historical turnover estimates the
  number of slices. This is **not a participation limit**. If a hard
  cap is required, supply separately authorized executable quantities
  per opportunity, with causal availability, shared consumption and
  a completion audit. In the tested native spot profile each market
  child reserves at the instrument's upper price bound. This does
  not guarantee the parent will complete or fund its full remaining size.

Use the BB signal adapter and native account session for execution
experiments. The frozen standalone alpha's impact and adaptive TWAP
simulators are historical research controls. In stress tests their
reported equity floor and constant liquidation flag can hide deficits.
Do not rely on those modes for pilot risk or capacity claims.

**Native actual closeout / current:** the [scoped report](upgrades/q121-16/RUST_FORCED_CLOSEOUT_REPORT.md)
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

**Current native working-trigger check:** [report](upgrades/q121-16/NAUTILUS_TRIGGER_AUTHORITY_REPORT.md)
verifies six actual long/short policy accounts, including zero liquidity at a
stop crossing. Activation reads the accepted native working trigger; recorded
events retain the submitted trigger too.2025pure checks and409original packets
per current installed target retain prior V4/V5/portfolio/intrabar boundaries.
General margin/async/FX/hedge/outcome/restore remain OPEN. Declared OHLC/OLHC
price paths do not establish observed intrabar order.

**Current full execution readback:** [report](upgrades/q121-16/CROSS_ENDPOINT_READBACK_REPORT.md)
joins unchanged705core1d29195f/native04 with1533fresh pure checks per source/
target and403original packet paths in the current cold union. Intrabar,
V4/V5 Python/Rust, DCA/conditional portfolio and native stop accounting retain
their declared contracts; legacy/general margin/async/FX/hedge limits remain.

**Current native stop successor:** [report](upgrades/q121-16/NAUTILUS_LATCHED_STOPS_REPORT.md)
qualifies opt-in owned stop activation with actual native cancel ACK and
MARKET IOC continuation. Eight complete new returns/one retained failed pin
prefix,756pure per source/target and55originals cold per target. Default V2
guards stay unchanged; standalone/async/general margin remain OPEN.

```python
from quantbt import NautilusCandleExecutionV2, NautilusVertexLiquidityV1
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1

profile = NautilusCandleExecutionV2(
    ChronologicalOHLCV1(tuple(opening_ns), 'OHLC'),
    price_ceiling=1300.,
    liquidity=NautilusVertexLiquidityV1(sizes=tuple(vertex_bid_ask_sizes)),
    stop_market_activation='persistent_native_market_v1',
)
# Pass to existing orders(backend='nautilus', execution_contract=profile).
# Use generated OwnedProtectionV2 stop-loss; standalone STOP_MARKET refuses.
```

Once triggered, an owned stop obligation persists through price recovery and
empty snapshots. Native IOC children consume only current declared side depth;
no repeated retry at the same vertex. TP/entries retire on activation. At the
horizon residual inventory and intent stay open; partial TP is not a closed
trade. Root/child IDs and original cancel ACK appear in
`owned_cycle_lifecycle_v1.stop_market_intents`. The declared price envelope
must finance the entire scenario; this is not native dynamic margin support.

**Current package/accounting successor:** [report](upgrades/q121-16/FUNDED_REVISION_REPORT.md)
joins705coree58d4e99/sdist6871231b/native04,729pure and46distinct original
packets cold per target. Actual native same-clock funding-before-correction
and later known-revision controls pass. This extends financial outcome
attribution; OHLCV matchers/defaults retain their declared contracts.

**Current partial-native/action installed successor:**
[report](upgrades/q121-16/GENERAL_INSTALLED_QUALIFICATION_REPORT.md) qualifies
the named source additions below on core4782d5cd/native9e29b7ef. Broader
isolated/cross-margin, persistent stop/async and ordinary allocation composition
remain OPEN. This checkpoint's historical scope covered V2/V3 reproduction
and explicit V4/V5 verification.

**26November partial native liquidity source:**
[report](upgrades/q121-16/NAUTILUS_PARTIAL_EXECUTION_REPORT.md) adds explicit
`NautilusCandleExecutionV2` with immutable per-side vertex capacity and native
L2consumption. Thirteen complete cases qualify; two persistent-stop situations
refuse with actual prefixes. The partial-stop cancellation defect is repaired.
This source is unbuilt; general margin/async/hedge accounts and ordinary
portfolio allocation through conditional orders remain OPEN.

**Current installed qualification:** [report](upgrades/q121-16/SIX_EXECUTION_FINAL_REPORT.md)
and [result](upgrades/q121-16/six_execution_final_result.json) supersede older
Python-only/source-pending restrictions below for explicit V4/V5 Python/Rust,
owned adaptive protection, scenario partial capacity and conditional portfolio.
Current core91ab77ad/native9e29b7ef; exact descriptors/artifact pair are required.
Static DCA retirement retains its planned-ladder TP basis; use actual-fill/owned
policy for actual entry VWAP. Frozen legacy defaults are not causally promoted.

**Current Rust source candidate:** [actual producer report](upgrades/q121-16/RUST_OWNED_SOURCE_REPORT.md)
extends the existing FullSession with explicit V4/V5 owned protection, dynamic
amendment/safety, partial scenario capacity and actual-state portfolio targets.
`event_driven_chronological(..., backend='rust')` and conditional portfolio
`native_backend='rust'` require the owned-execution/clock descriptors; older
wheels refuse. Nativef793c9b2/ELF354a06c0 is locally verified; current core/
sdist/installed composition follows separately. Frozen defaults stay historical.

**26 November quantity/close successor:** [source report](upgrades/q121-16/QUANTITY_LEGACY_SOURCE_REPORT.md)
repairs declared-lot closure, stale safety retirement, equal-price false wins,
minimum partial lots and small material-notional leaves/targets. Additive
`CloseIngressOHLCV1` uses `event_lifecycle_v5_close_chronological`: standing
orders traverse the declared path; new commands enter after close funding/risk
and standing orders, seeing only the remaining close point. Explicit Python
source only; current distributions/installed/native/final gates remain pending.
V2 and legacy DCA keep their range assumptions. Historical V3 evidence
records its original range and risk ordering.

```python
from quantbt import QuantBTEndpoint, CloseIngressOHLCV1

# index contains UTC close labels; opening_ns is supplied explicitly.
profile = CloseIngressOHLCV1(tuple(opening_ns), "OLHC")
endpoint = QuantBTEndpoint.event_driven_chronological(
    chronology=profile, input_mode="orders", backend="python",
    initial_capital=1000, leverage=10, fee_rate=.001, use_funding=False,
    qty_step=.001, min_qty=.001,
)
# endpoint.simulate(data=ohlcv, symbols=["A"], order_commands=commands)
```

Use `migrate_legacy_order_commands` with an explicit source clock and timestamp
role. The source timestamp must match a close on the supplied UTC calendar.
Already effective labels are preserved. Close observations schedule the next
label after validating the opening clock. A source timestamp between labels is
retained as audit-only with `SOURCE_CLOCK_NOT_ON_CALENDAR`.
Owned DCA and `PortfolioConditionalV1` can explicitly select this
close profile. Portfolio metadata declares `next_bar_close_after_funding`;
its V4 option retains `next_bar_open`. No automatic old-result equivalence.

**26 November source successor:** [owned adaptive/portfolio report](upgrades/q121-16/OWNED_ADAPTIVE_SOURCE_REPORT.md)
adds explicit Python V4 `OwnedProtectionV2`, exogenous `CandleFillCapacityV1`
and `PortfolioConditionalV1` target lowering. 1146 pure and40 accepted public
source accounts/cold accounting PASS; wheel/sdist/native qualification is pending.
Existing default routes below keep their named contracts.

The [Nautilus successor](upgrades/q121-16/OWNED_NAUTILUS_SOURCE_REPORT.md) adds
explicit `NautilusCandleExecutionV1` for actual native owned TP/SL/cycles, with
discrete quotes/pulses, a financed envelope and native currency witnesses.
Installed proof is pending; earlier source generations retain their scope.

This guide applies to the unreleased core1.2.1/native0.4.4 candidate. Installing
a version does not select a different model. See the
[current local audit](upgrades/q121-16/PORTFOLIO_CONDITIONAL_AUDIT_REPORT.md)
for exact source/artifact tests and remaining limits. No release or automatic
default migration is implied.

## Select the owner of the order

Public V3 execution and planning requests raise `EVENT_V3_RETIRED`. For
supported next-open conditional execution, explicitly select V4 with
`ChronologicalOHLCV1`, verified `opening_ns`, and an OHLC or OLHC path.
Historical V3 reports preserve their original contracts and results.

| Route | What it executes | Boundary |
|---|---|---|
| `orders`, explicit `NautilusCandleExecutionV2` | Native L2snapshot capacity, actual partial fills/cash and owned protection | Exogenous scenario capacity; IOC/FOK market entries. Generated owned GTC stops support explicit `persistent_native_market_v1`; default/standalone residual guards remain. Current installed originals qualify the named profile; async/general margin remain OPEN. |
| `orders`/`nautilus_dca_grid`, explicit `NautilusCandleExecutionV1` and owned policy | Actual Nautilus1.230.0 owner, strategy NETTING inventory and native TP/SL/lifecycle | Modeled quotes/pulses, full eligible quantity, native fees/lot/currency and financed ceiling. Named installed originals are current; async/general margin and V1 partial capacity remain unqualified. |
| `portfolio`, native/legacy/vectorized target backends | Targets/signals at close, interpreted by the selected sizing and one shared-capital account | No TP/SL/limit/stop matcher. Target generation and any shift remain caller owned. |
| `portfolio`, explicit `PortfolioConditionalV1`, `backend='native_event'`, explicit Python/Rust | Close-observed unit/notional/weight targets; V4 next-open or V5 next-close sizing, optional limit entry and owned TP/SL | Current named source/installed controls qualify one NETTING owner and optional full-quantity closeout. Explicit clocks/path/reentry/adoption/reversal; general partial/async/FX/hedge remains separate. |
| `signal_notional`, `pct_equity` | Declared target/close contracts | TP/SL/trailing columns do not create protective orders. |
| Legacy `orders` with `OrderIntent`/V1 | Market-at-close and limit orders; unsupported stops reject | Use lifecycle commands for the explicit V4 clock. |
| Event lifecycle/strategy aliases, V2 | Explicit orders and legacy whole-bar matching | A limit entry followed by TP can reuse a pre-entry extreme. Parent/OCO does not establish price order. |
| `event_driven_chronological` / V4 | Lifecycle orders/supported object callbacks, explicit opens and OHLC/OLHC path | Correct declared order is not observed trades or venue liquidity. Static multi-symbol mapping and callback capabilities remain distinct. |
| `native_event_bracket_orders` | Static entry/TP/SL lowered to the selected event contract | Parent-linked price protection requires an explicit contract. V4 and V5 follow the declared path. Explicit V2 reproduces the legacy unordered result. |
| `native_event_dca_grid`, default `static_legacy` | Static base/safety/exit plan, maximum planned exit quantity | TP/SL does not automatically cancel pending safety orders; later fills can reopen unprotected inventory, including under V4. |
| `native_event_dca_grid`, `cancel_pending_on_exit_v1` | Explicit qualified Python/Rust chronological owner, declared reference/quantities, base-fill activation and fill-phase retirement | Exit-to-flat cancels pending group orders and refuses later placements. Native source/installed controls supersede the earlier Rust-pending row; Nautilus and adaptive actual-VWAP use their separate named policies. |
| `dca_ladder` | Legacy close entry, whole-range safety limits and TP priority | TP and post-fill liquidation can reuse pre-entry extrema. Disabling same-bar TP does not certify chronological risk. |
| Legacy intrabar reference/Numba/Rust | Market entry at eligible open, declared protection policy | No limit-entry input. Stop-first/TP-first are scenario conventions. |
| `intrabar_bracket_chronological` | Market entry at eligible open, path-ordered protection/risk | Explicit OHLC/OLHC and actual backend capabilities. A signal cannot replace a limit-entry order. |
| `fill_replay` | Supplied fills and accounting | No inferred OHLC matching fidelity. |
| Rust market-target helpers | Their own units/target/admission/clock contracts | Separate public APIs from `portfolio`; no conditional capability from a target matrix. |

Native-currency/options/book/venue adapters have separate data and execution
contracts. The optional installed Nautilus1.230.0 owner has the explicit
profile controls above; generic historical bar routes retain their own scope.

## Unsupported input fails before accounts

The common `backtest`/`simulate` signature does not mean every route consumes
every argument. Unused non-None order/callback/bracket inputs now raise before
dispatch, including explicitly empty lists/maps. For example:

```python
from quantbt import QuantBTEndpoint

portfolio = QuantBTEndpoint.portfolio()
# Raises: portfolio does not consume order_commands.
portfolio.simulate(order_commands=[])
```

Portfolio/target/legacy-ladder routes also refuse ignored `execution_contract`
configuration. It cannot convert targets into V4 orders. Passing both `orders`
and `order_commands` raises rather than shadowing one source. Services should
pass None for unselected inputs. Native-currency routes keep their exclusive
request validation.

`fill_replay` and `funding_replay` belong only to the fill-replay route.
Explicit `funding_event_timestamps`/`funding_event_rates` belong to intrabar
brackets; passing them to portfolio/event targets now refuses instead of
silently omitting requested funding. Runtime `basket` belongs to basket;
`hedge_ratios` belongs to arbitrage/WFO. A basket's hedge configuration is
declared in its BasketSpec, not a silently ignored standalone ratio argument.
Legacy DCA sizing aliases also emit the ladder warning before accounts.

Intrabar column roles are explicit: `entry_signal`/`signal`, `entry_side`,
`entry_size`, `stop_value`, `take_profit_value`, `trailing_value`,
`technical_exit`, `exit_long` and `exit_short`. Unknown roles such as
`limit_price`, `entry_limit`, `stop_loss` or `take_profit` now reject; they
cannot silently produce market entries or omit requested protection. Column
names remain caller selected, for example `{'take_profit_value': 'tp'}`.
An explicit `intent` tape owns entry/protection and cannot be combined with
`signal`, `signal_col` or `intent_cols` that it would otherwise shadow.

Configure warning policy before constructing endpoints:

```python
import warnings
from quantbt import ConditionalProtectionWarning, UnorderedOHLCVWarning

warnings.simplefilter("error", UnorderedOHLCVWarning)
warnings.simplefilter("error", ConditionalProtectionWarning)
```

The first catches legacy event/ladder risk and portfolio conditional-column or
missing-range misuse. The second refuses static native DCA plans with safety
orders and exits. Native-vectorized conditional-column notices retain their
`RuntimeWarning` category and now occur before execution; an error filter can
refuse them before an account runs. Feature columns are not protective orders.

## Portfolio sizing and risk

`PortfolioConditionalV1` admits targets in the order of `symbols` supplied to
the run, then the endpoint's configured `symbols` if the run omits it. In
the absence of both declarations it uses market dictionary order. The market
and target columns must contain the same unique symbol IDs. An explicit
symbol order takes precedence over column order. Every target cell must be a
finite real number, including the final close observation. Boolean and string
values fail before account creation.

For a positive quantity step, the conditional target owner computes the
difference between the sized target and the actual inventory in whole lots.
For example, moving from 0.17 to 0.18 at step 0.01 requests one lot. When
building a static order tape, subtract lot counts before converting to units.
A raw floating-point subtraction can fall below the minimum and is still
subject to the ordinary order quantity rule.

For a conditional target fill, inspect `portfolio_target_resolution`
in the fill metadata. Its `actual_owner_units` and `account_equity`
describe the sizing decision before the fill. Read the ledger for the
post-fill balance. Preserve the built-in numeric types when replaying
the audit. If an earlier Python build failed with `unsupported native
event public fill provenance` after resizing, rerun on the corrected
build with the original inputs.

Compare predeclared close targets with V4 or V5 only after aligning the
eligible bar, price and funding entitlement. A reversal at the funding bar
can change which side pays. V4 can trade at the open before fixing. V5
processes the close command after funding. The result records a positive
funding cost for a debit. Subtract this cost once when reconstructing NAV.
A spot BAR1M round trip can share the same terminal quote balance as an
unleveraged linear simulation when prices, quantities and fees coincide.
Reserved balances and client receipt times must be checked separately.

V4/V5 and chronological intrabar brackets compare marked equity with
maintenance along each modeled price segment. The preview includes the
ledger's carried rounding remainder once, alongside the change in PnL.
Equality still triggers liquidation. For example, a displayed balance of
80 before a loss of 64 can leave equity one binary64 step above maintenance
of 16 after accounting for the carried fraction of the entry fee. Rounding
each posting separately can turn that surviving position into a liquidation.
For older runs near the boundary, replay the original inputs with matching
updated core and native builds. A later price recovery cannot undo an exit.

With candle capacity, the command report's `working_qty` is the remaining
executable quantity. Fully filled orders have zero working quantity on both
backends. Superseding a partially filled entry retires its leaves and keeps
protection sized to the actual position.

The `native_vectorized` portfolio alias implements `longshort` only. Other
allocation modes now reject on both the public endpoint and direct engine
facade; select `native_portfolio` for supported allocation transforms.
Its `close_target_v2` kernel uses sequential symbol-order admission and can
accept only some targets in a rebalance. With capital1000,leverage1,prices100
and targets(8,8), it accepts(8,0); the audited portfolio rebalance owner refuses
the whole request. This is a distinct account policy, now warned before
execution and exposed as `target_admission` in report assumptions.

`unit` is scaled: signal × allocation / (first close × contract size). With
allocation100000 and first close100,signal1 means1000contracts,not1. The native
portfolio `target_units` mode is literal units. Legacy/vectorized capabilities
must be checked separately; do not change sizing names as a parity shortcut.
The audit uses explicit allocation100 at first close100 for scale1 and retains
the rejected original fixture that accidentally requested1000units.

Portfolio risk combines carried positions with simultaneous adverse symbol
extrema. One symbol's low and another's high need not occur together; this is
a conservative joint stress convention, not observed portfolio chronology.
A breach settles the account to zero under its declared model, not an observed
exchange liquidation price. Newly opened close inventory must not be tested
against earlier extrema from that entry bar.

Supply explicit high/low ranges for every symbol. Missing/partial ranges may
fall back to closes and now warn before execution: that does not qualify
intrabar risk. Same-close filling of a close-derived target is an explicit
execution assumption. Shared capital, accepted units, fees and slippage must
reconcile on one account; per-symbol buying power is not separate capital.

## Legacy static DCA and explicit cycle retirement

Base1buy100,safety1buy99,TP103,bar O100/H104/L98/C100:

| Path | Static order sequence | End of candle |
|---|---|---|
| OHLC | Base100,TP1at103,safety99 | Long1,equity+4; exits retired |
| OLHC | Base100,safety99,TP2at103 | Flat,equity+7 |

V4 orders both sequences correctly. “TP ends the cycle and cancels remaining
safety orders” requires an explicit on-fill cancellation/protection contract
that this static plan does not supply. A later close callback cannot undo an
earlier intrabar reopening. Refuse this plan when complete cycle protection is
required; do not infer that policy from the chronological matcher.

The opt-in `DcaGridSpec(cycle_policy="cancel_pending_on_exit_v1", ...)` adds
retirement on the existing Python V4 owner. It requires explicit `entry_price`,
`base_qty`/`safety_qty`, GTC safety/exits, reduce-only protection and one
entry/exit activation boundary. The reference must be known before activation.
The legacy fallback uses the entry bar's close, which is unsuitable for
open-effective placement. Example, with explicit UTC close-labelled OHLC `df`:

```python
from quantbt import QuantBTEndpoint
from quantbt.core.event_chronology_contract import ChronologicalOHLCV1
from quantbt.core.schema import OrderSide
from quantbt.core.structured_orders import DcaGridSpec

opening_ns = tuple(int(t) - 15 * 60 * 10**9 for t in df.index.as_unit("ns").asi8)
clock = ChronologicalOHLCV1(opening_ns, "OHLC")
spec = DcaGridSpec(
    symbol="A", entry_timestamp=df.index[1], side=OrderSide.BUY,
    entry_price=100., base_qty=1., safety_qty=1., safety_order_count=1,
    take_profit_price=103., stop_loss_price=95.,
    cycle_policy="cancel_pending_on_exit_v1",
)
endpoint = QuantBTEndpoint.native_event_dca_grid(
    spec, native_backend="python", execution_contract=clock, report_level="audit",
    initial_capital=10_000., fee_rate=0., slippage_bps=0., use_funding=False,
)
result = endpoint.simulate(data=df, symbols=["A"])
```

Safety and exits wait for an actual base fill. Exit-to-flat cancels pending
orders in its symbol/group before another match and refuses future placements
in that group. A rejected replacement leaves its old target intact. Other
symbols/groups are unaffected; partial reduction keeps the group open. Use a
new group ID for a new cycle. In the table above, protected OHLC ends flat with
PnL+3 and OLHC with PnL+7, before fees and for multiplier1.

This is a declared-path full-quantity model. Percentage TP uses the full
**planned** ladder average, not actual fill VWAP. Notional sizing needs a
multiplier-aware contract and refuses here. Rust/Nautilus/legacy clocks refuse;
adaptive refill, partial-liquidity protection and campaign inventory segregation
remain unsupported. `OrderCommand.close_group_on_flat_fill=True` declares the
same reduce-only lifetime action with a nonempty `group_id`; it does not create
independent inventory within the account's net symbol position.

The explicit `actual_fill_vwap_v1` option is qualified on the
[current exact artifact pair](upgrades/q121-16/ADAPTIVE_DCA_FINAL_ACCEPTANCE_REPORT.md).
It updates percentage TP/SL and quantity from actual accepted entry fills on
exclusive-symbol Python V4 cycles.1@100+1@99 has VWAP99.5, protective quantity2
and TP102.485 at3%; fees remain separate posted costs. Refused safety fills
do not enter the basis, and flat exits retire pending safety orders.
1090source/431pure tests per exact target,30 original returns and18 new installed
controls have full retention-aware accounting/outcome readback. Audit supplies
actual closed-episode facts; score retains unavailable closed-outcome status.
Final cleanup/custody is bound by the report's terminal pointer.
Concurrent strategy inventory, partial liquidity and native/Nautilus support
remain OPEN; do not treat exclusive ownership as separate strategy accounting.

`conditional_protection_assumptions_v1` appears separately from
`ohlcv_execution_assumptions_v1` in full/default text reports. Correct path
order does not establish complete campaign protection. Legacy text reproduction
remains available explicitly.

## Matching and outcome accounting are separate gates

### Normalize an open-labeled market for FillReplay V2

Use `QuantBTEndpoint.fill_replay(accounting_backend="rust_v2",
bar_timestamp_semantics="open")` with `backtest(data=bars,
datetime_index=close_times, fill_replay=fills)`. Supply one aware close per
source Open in the same row order. Intervals must have positive duration and
may have gaps. A run with funding supplies `funding_replay` at the declared
Close boundaries. The replay retains both market signatures and applies its
declared same-close funding phase. The clock binding certifies the accounting
axis for supplied fills. It provides no lifecycle or order-placement evidence.

### Check a new OKX SWAP conditional at placement

Pass an optional `VenuePlacementReferenceV1` to
`OKXSwapExecutionAdapter.translate(..., placement_reference=reference)`. Use
the same instrument definition and trigger source as the order. Supply integer
ticks and the economic, available and received clocks for the observed
reference. An expired or later-received reference fails before translation.
An already crossed stop or TP raises `TRIGGER_PRICE_ALREADY_CROSSED` with the
source-specific OKX code. Equality requires the actual venue verdict. A
working stop may trigger at a subsequent eligible market event. The optional
check records caller-declared reference evidence. For a supported V4 lowering,
the placement check is bound to the declared Open frontier and the matcher
uses its own modeled prices. Venue ACK, attached OCO activation and execution
parity require their own evidence. [OKX API v5 error codes](https://app.okx.com/docs-v5/en/#error-code)

### Place and amend venue limits with declared state

The OKX adapter's `limit_with_pending_margin` and
`limit_batch_with_pending_margin` bind a single-instrument USDT SWAP net cross
view. The result includes initial margin, adverse order loss and the declared
positive fee allowance. The batch projects prior accepted limits before
checking the next one in the given priority order. Native admission still
checks live modeled funds, position and order eligibility when it executes.
[OKX cross margin and order loss](https://www.okx.com/en-ae/help/futures-margin-calculation-rules)

OKX and Binance USD-M adapters accept a `VenueWorkingLimitV1` and explicit
`quantity_basis` in `amend`. Use the working revision's received cumulative
fills to translate leaves to the wire total. Match the requested amendment
against an observed terminal or working effect with the same order, request
and clock. The quantity oracle accounts for fills arriving before the
effect. A protective pair remains pending until both leg effects are known
and both legs' cumulative fills reconcile to the authorized position.

Use integer UTC nanoseconds or timezone-aware instants for the economic,
available and received clocks. Working orders and effects store all three
as UTC nanoseconds. At the receipt cutoff the cumulative fill is visible,
including when a cancellation arrives before an earlier fill report.
Replaying the same event with an equivalent time zone leaves the total
unchanged. A request ACK alone does not release inventory. Order counts
are exact integers. An amendment whose filled plus remaining lots exceed
int64 fails with `NUMERIC_OVERFLOW` before an order is submitted.
[Clock and quantity checks](../tests/q12116/test_exact_venue_effect_inputs.py)

In `read_protection_pair_v1`, a `REJECTED` amendment with positive
`working_lots` leaves the leg active. Inspect the original effect for the
rejection and use the received leaves when deciding whether to replace
protection. A rejected leg with zero leaves is terminal. Later reports
may repeat a terminal state with the same quantities. A change to that
state or its quantities fails reconciliation. This projection has no
correction event. A terminal pair can still leave unprotected inventory,
so check `remaining_lots` before declaring the position flat.
[OKX amend](https://app.okx.com/docs-v5/en/#order-book-trading-trade-post-amend-order)
· [Binance Modify Order](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/trade#modify-order-trade)

### Ledger and outcome readback

The V4/V5 bar owner advances its processed-bar frontier only after the bar
has finished. A matching, funding or projection failure aborts the endpoint
call. The failed owner retained on the exception is for diagnostics. Recover
through a fresh run or a supported checkpoint taken at a committed frontier.
For modeled capacity, terminal cancellation reports include the accepted
remaining quantity at retirement, including the remainder of an IOC fill.

`closed_outcomes_v1`/net-open lifecycle reporting reduces authoritative recorded
inventory episodes. It does not select a path or repair a wrong fill. Correct
PnL arithmetic can summarize an invalid execution sequence. Check eligibility,
each retained fill/fee, every position/equity mark and actual outcome authority.
Missing ledger/action support remains unavailable; profitable bars are not
closed wins.

See [chronological examples](ohlcv_execution.md), [intrabar policies](fast_intrabar.md),
[outcome authority](outcome_accounting.md) and the
[current matrix](upgrades/q121-16/OHLCV_EXECUTION_MATRIX.md).

See the [general portfolio inventory and upgrade contract](portfolio_execution_upgrade.md)
for target/weight, explicit-order, multi-alpha and WFO integration boundaries.
# Strategy inventory source candidate

Python V4 now has explicit typed strategy ownership for shared-account fills,
owner-only reductions and lifecycle scopes. See [strategy inventory](strategy_inventory.md)
and the [in-progress completion program](upgrades/q121-16/SIX_WORKSTREAM_PROGRESS.md).
Its source controls pass; the earlier wheel/sdist do not include this addition.
General adaptive, portfolio target+conditional and native compositions remain
pending. Historical execution assumptions below retain their exact scope.
# Strategy margin comparison successor

[Isolated/cross strategy margin](strategy_margin.md) uses the existing Python/Rust
V4/V5 order matcher and independent actual accounts on common immutable data.
Both paths/clocks qualify TP/SL/OCO with a still-pending other-strategy limit;
global group IDs prevent cross-strategy alias cancellation. Explicit actual
liquidation closes through the shared fill commit, preserves residual and
halts that account. Partial-liquidation/native general-margin remain OPEN.
See [source evidence](upgrades/q121-16/STRATEGY_MARGIN_PAIR_REPORT.md);
the historical704-member artifact gap is superseded by the current707-source
composition named at the top of this document.
# Current installed margin successor

[Installed report](upgrades/q121-16/STRATEGY_MARGIN_INSTALLED_REPORT.md) joins
704-member core0cba96d5/sdist14d4771f/native04:273pure and43original packets cold
per target, plus one new three-account short/slippage/funding/liquidation
comparison per target. The named source-only artifact gap below is superseded.
General native/partial liquidation and ordinary allocation limits remain.
# Current canonical-side guard

[Current report](upgrades/q121-16/CHRONOLOGICAL_SIDE_GUARD_REPORT.md):core9b050c61/
sdist26a24f2d/native04,283pure/44original packets cold per installed target.
Canonical OrderSide enums are required before V4/V5 static financial owners;
raw/non-enum values cannot fall through the compiler's historical SELL branch.
Five public refusal dispatches/four accepted guard cases start zero accounts;
the earlier raw-string quantity refusal is retained. The report preserves its
original V2/V3 comparisons.
