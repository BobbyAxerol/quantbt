# Venue Profile Translation Contract

Source freeze19November2026UTC under the [admission](VENUE_PROFILE_SOURCE_ADMISSION.md).
This increment implements usable translation/eligibility boundaries, not an
exchange matching engine or full P2 acceptance. Financial integration is still
subject to a later admitted control roster. No current venue default promotion.

## Primary References And Evidence Rights

Reviewed current official [Binance USD-M trade schema](https://developers.binance.com/en/docs/catalog/core-trading-derivatives-trading-usd-s-m-futures/api/rest-api/trade)
and [OKX place-order/instrument rules](https://www.okx.com/docs-v5/en/#order-book-trading-trade-post-place-order).
The Binance New-Order/New-Algo URLs resolve to the same current document;
two unique documents, three initial page opens, no authenticated calls/download.
Rules are paraphrased here, not a retained copy of the publications.

Binance uses `/fapi/v1/order` for ordinary orders and the explicit conditional
profile routes to `/fapi/v1/algoOrder`. Stop and take-profit predicates differ.
Close-All does not accept quantity or reduceOnly; it requires an explicit
account-position scope authorization, never a campaign's guess of account size.
Its quantity/multiplier definitions must be supplied, not inferred from ticker.
Mark and last are distinct; an index trigger is not this Binance profile.

OKX SWAP quantity is contracts, with caller-supplied contract multiplier and
lot/tick/minimum definition. Cross/net is the admitted current account shape.
Ordinary orders and independent algos have separate routes. Attached split TPs
require matching source/type constraints, distinct TP levels, at most10TPs,
at most1SL, and TP allocation equal to parent size. A residual runner is not
therefore a valid split-attached payload. Parent activation wording is not used
to claim exact terminal-partial activation; attached execution remains guarded
until its lifecycle is independently qualified. Post-only is not silently
translated to an ordinary resting limit.

Revision/source retrieval and bitemporal validity are explicit. Use the existing
`RevisionWindowV1.permits`; current-rules counterfactual needs explicit consent.
Unknown historical revisions must not be synthesized from today's page. Fixtures
can use synthetic dated revisions but must label their provenance accordingly.

## Frozen Shared Interface

Shared DTO/helpers live in `quantbt.adapters.venue_execution`; adapters in
`quantbt.adapters.binance_usdm_execution` and `okx_swap_execution`.

- `VenueExecutionProfileV1(venue, revision, window, source_urls)`: frozen exact
  venue string `binance_usdm`/`okx_swap`, typed revision window and immutable
  1..8HTTPS sources,at most2048characters each. Fingerprint includes every source/vintage field.
- `VenueExecutionContextV1(profile, definition, venue_symbol, account_id,
  decision_ns, known_at_ns, minimum_lots, minimum_notional, allow_counterfactual=False, position_mode="net",
  margin_mode="cross", close_all_authorized=False)`: typed existing
  InstrumentDefinitionV1, identifier account/symbol, signed UTC-ns clocks.
  minimum_lots and exact decimal minimum_notional are supplied, not guessed defaults.
  Definition and profile must both permit the requested effective/knowledge
  cutoffs. Only linear positive-price quote-settled net/cross is executable.
  Explicit unsupported account/product modes reject before lowering.
- `VenueOrderSpecV1(side, kind, lots, limit_ticks=None, trigger_ticks=None,
  trigger_source="last", tif="gtc", expires_at_ns=None, reduce_only=False,
  post_only=False, close_all=False, client_id=None)`: side +/-1; counts exact
  positive int64, lots=None only for Close-All. Kinds market/limit/stop_market/
  stop_limit/take_profit_market/take_profit_limit. Limit ticks only for limit
  kinds; trigger ticks only for conditional kinds. Unknown fields reject via
  ordinary dataclass construction. Real booleans; no silent numeric coercion.
- `VenueAttachedExitV1(kind, trigger_ticks, order_ticks, lots=None,
  trigger_source="last", tp_kind="condition")`: kind tp/sl; positive trigger
  ticks or None only for resting-limit TP; order_ticks positive or -1 market;
  positive lots when present; tp_kind condition/limit, SL condition only.
- `VenueOrderMappingV1(context, order, route, payload_json, attached=())`:
  frozen canonical strict JSON, detached `payload` property, stable fingerprint
  and `to_metadata`. Includes source, exact definition/unit/multiplier, activation
  limitation and execution eligibility, never a synthetic financial result.
  Direct construction rejects payloads above64KiBUTF-8 before JSON parsing
  and more than11attached records; these are translation bounds,not raised
  financial/public output caps or a complete native-output admission.
  Its `to_order_command(timestamp, *, execution_config, allow_modeled_execution=False)` requires
  explicit modeled-execution consent and reuses the existing OrderCommand only for
  ordinary market/limit or last-source stop types whose semantics are exactly
  representable. Reject attached/Close-All/TP-predicate/mark/index/post-only
  rather than losing their meaning. Exact decimal-to-float roundtrip back to
  count is required at this legacy float boundary; payload itself stays exact.
  The consent distinguishes an OHLC execution model from venue price-band,
  queue/STP and partial-fill behavior; no venue-equivalent matching is claimed.
  The exact original EndpointConfig must bind net/cross, settlement currency,
  symbol, multiplier, instrument tick and effective lot/minimum grid plus an
  explicit chronological OHLC policy. Both configured and instrument multiplier
  must match. This avoids a correct contract-count payload silently executing
  with an unrelated default multiplier1. Caller must execute on that unchanged
  endpoint; this translator does not mutate it or create a second account.
  Later command timestamps may not reach/exceed GTD expiry. Source URLs exclude
  query parameters as well as user-info credentials; source provenance must not
  become a vehicle for exporting a signed/token-bearing URL.
  Independent review's actual pure counterexample showed44032lots at step0.1
  lower to4403.2but the existing shared quantity preflight returns4403.1,
  or44031lots. Lowering now checks that exact existing helper and rejects an
  unstable lot count, preserving the original exact payload. Half-even count
  decoding only identifies the helper's returned lot count; it never rewrites
  requested quantity. Ordinary sub-ULP artifacts such as0.3remain admissible.
  Existing core rounding/defaults are unchanged; real account proof is separate.

Adapters are immutable wrappers: `Adapter(context).translate(order, *, attached=())`
returns a mapping. Only exact supported DTOs/tuples. No API client, account,
callback, hidden mutable registry, market lookup or fill inference.

Common helpers: `validate_context(context, venue, quantity_unit)` checks typed
vintage/product/account/units, `validate_order(context, order)` checks grids and
declared lot minima; `amount(quantum,count)` emits an exact fixed-point decimal
string without caller Decimal-context rounding; `mapping(context, order,
route, payload, attached=())` constructs canonical output. Minimum notional
requires an actual permitted valuation, so this translation does not pretend
that a quantity-only preflight has proved market-order affordability.

## Venue-Specific Frozen Mapping

Binance requires BASE quantity units and multiplier1 for this explicit linear
USDT/USDC-style profile; other denominations reject instead of guessing.
Ordinary route supports market/limit, TIF GTC/IOC/FOK, GTX for post-only limit,
GTD when expiry is an exact whole second, strictly more than600seconds after
decision and below the documented maximum. Algo conditional route uses
algoType=CONDITIONAL, triggerPrice/workingType, correct STOP/TAKE_PROFIT names.
Conditional market permits only default GTC/no post-only. Explicit priceProtect,
priceMatch/trailing/STP/hedge/inverse/attached features are not silently accepted.
Close-All only stop_market/take_profit_market, no lots/reduce_only/post_only,
and context.close_all_authorized must be true. No dynamic quantity lowering.
Client ID follows the documented36-character alphabet. Fixed-quantity payload
uses the exact quantity quantum; no leverage multiplication of quantity.

OKX requires CONTRACTS units, linear quote-settlement and SWAP suffix; ordinary
market/limit/ioc/fok/post_only use `/api/v5/trade/order`, cross and net explicitly.
Independent stop/TP route `/api/v5/trade/order-algo`, ordType=conditional,
TP/SL source and market sentinel remain distinct. Independent conditional
TIF/post-only/GTD and Close-All are guarded unsupported in this increment.
Client ID alphanumeric<=32. Attached only on ordinary market/limit GTC parent,
no parent reduce-only/post-only. Each child is one-way TP or SL. For multiple
TPs, every TP has lots, same tp_kind/source, distinct applicable prices;
sum lots equals parent, no runner; SL maximum1 and no own lots. A single
ordinary TP has no lots and may be paired with a separate SL. At most11children.
No cost-price-SL/trailing/raw undeclared fields are added.

## Expected Witnesses And Outstanding Obligations

Positive: exact base versus contract/multiplier payload quantities; ordinary
and conditional routing; stop/TP predicate separation; permitted sources;
cross/net eligibility; exact GTD; independent TP/SL; valid split2TP+SL;
canonical source/vintage identities and detached payloads. Only representable
OrderCommand types lower, preserving grid/fee/backend ownership.

Negative: wrong revision/knowledge/consent, wrong product/settlement/unit,
hedge/isolated, bool/floating counts, off-grid legacy float, missing/extra fields,
forbidden Close-All ownership/quantity, unsupported trigger-source substitution,
post-only weakening, split runner/oversubscription/duplicate/source/type/size,
nonwhole-second/too-early GTD and metadata/inspection mutation.

This does not close recorded+algorithm ingress, partial/cancel/fill-race or
attached-activation execution, exchange queue/STP, full P2/P3, WFO, installed
artifact or performance gates. They remain required where not already proved.
