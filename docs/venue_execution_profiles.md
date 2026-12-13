# Venue Execution Profiles

Local Q121 candidate, not released or a live API client. The typed
`BinanceUsdMExecutionAdapter` and `OKXSwapExecutionAdapter` translate explicitly
declared products/account scope/orders to versioned, inspectable payloads.
They do not place trades, obtain fills, calculate fees or create an account.

```bash
python -m examples.venue_execution_profiles
```

The runnable example constructs mappings and canonical commands only. Its
grids and multipliers are illustrative; current rules are used retrospectively
with explicit counterfactual consent, not called historical/causal venue facts.
Read [the source contract and current limits](upgrades/q121-16/VENUE_PROFILE_SOURCE_CONTRACT.md).

## Configure And Inspect

Supply an `InstrumentDefinitionV1`, exact tick/lot grids, quantity denomination,
multiplier, minimum lots/notional, settlement asset, venue symbol and a typed
profile revision with source URLs/effective/knowledge window. No symbol-suffix
guess can replace those declarations. Current translation supports linear
quote-settled net/cross scope only; unsupported hedge/isolated/inverse shapes
reject before any account. Today's rules are not an automatically valid vintage.

```python
from examples.venue_execution_profiles import build_example

mapped, endpoint, command = build_example("okx_swap")
print(mapped.route, mapped.payload)
print(mapped.to_metadata())
```

Both illustrative examples express one ETH of underlying exposure, but the
payload quantities differ: Binance `quantity="1.000"` in declared base units;
OKX `sz="10"` contracts with multiplier0.1. **Do not multiply that multiplier
into `sz`**. The original financial endpoint uses it for notional/PnL. The
mapping retains source, units, minimums and counterfactual status.

## Explicit Modeled Execution

`mapped.to_order_command(timestamp, execution_config=endpoint.config,
execution_index=market.index, allow_modeled_execution=True)` can lower ordinary market/limit and last-source
stop types to the existing `OrderCommand`. It verifies symbol, settlement
currency, net/cross account, multiplier, effective tick/lot/minimums and explicit
chronological OHLC policy. Execute using that unchanged config; the translator
does not modify it or certify an unrelated endpoint. Minimum-notional
affordability still needs the actual eligible execution price and native gate.

The command timestamp is an **effective bar-close label**, not its execution
instant. Supply the exact aware, ordered market calendar aligned with the
chronological policy's opening clocks. The adapter rejects the initial snapshot
row, unknown labels and any decision later than the selected row's actual open;
it never shifts the command or backdates a decision. GTD is checked against that
actual open and explicit calendar boundaries. Metadata
`venue_modeled_execution_binding_v2` records the row, close label, actual open,
calendar and policy fingerprints. Full calendar hashes are input identities,
not fingerprints of a past causal decision.

The consent does **not** assert venue-equivalent book/price-band/STP/partial-fill
behavior. Price or size unavailable at decision is not invented by this adapter.
Mark/index triggers, post-only, TP predicates, dynamic Close-All and attached
plans refuse this narrower lowering when their semantics are not represented.
Triggering never becomes a fabricated fill. No legacy/default route changes.

## Editing a working order

Validate the definition and profile at the effective opening even when
there is no account policy override. For a finite window, new mappings
store its earliest exclusive end in `valid_until_ns`. Rebuild historical
commands from typed inputs to recover missing window information.

A V4 AMEND supplies **remaining** quantity. On a mapped order, each
supplied price, trigger and quantity must already fit the placement grid
and minimum lots. REPLACE retains this check through the original ID
and replacement aliases. The callback uses the actual next opening.
If the opening is outside either window, cancel and resolve a current
definition before placing again. A malformed mapped edit fails input
validation. CANCEL remains available. Ordinary unmapped commands retain
their existing quantity rules. The original mapping in an amended fill
describes the placement. Inspect the lifecycle and actual fill for the
revised price and executed size.

V4 models a fixed instrument. It does not automatically cancel a resting
order or switch grids when a revision becomes available. To replay
intraday rule changes use an explicit native-currency
`OrderExecutionDefinition` with `cancel_all`. Represent a new tick as a
multiple of the underlying price unit. Keep canonical quantity units
fixed. Check released reserves and refresh depth after the grid changes.

Venue adapter amendments declare `total` or `leaves` at submission.
A request for six leaves with two filled produces a total of eight.
If another lot fills before the request takes effect, an accepted increase
leaves five. A rejected increase on an old total of four can leave at
most one. Use the received effect and its revision to distinguish these
cases. A transport ACK alone grants no new quantity.
[Receipt and venue checks](execution_validation.md#check-orders-and-the-account).

## Attached And Independent Protection

The adapters preserve ordinary versus conditional routing. Binance Close-All
requires an explicit account-position scope authorization and incompatible
quantity/reduceOnly combinations reject; the adapter never freezes a guessed
account quantity. Close-All execution remains unsupported by this lowering.

OKX independent conditional and attached split orders stay distinct. Split
targets must satisfy the exact common source/type, unique levels, child-count
and parent-size allocation constraints. A residual runner is not silently
encoded as a valid split-attached order. Generated payload validity is not
proof of attached activation, partial-parent protection, cancel/fill races or
recorded reconnect/accounting; those require the separately qualified lifecycle.

The [source qualification report](upgrades/q121-16/VENUE_PROFILE_SOURCE_REPORT.md)
states what was actually tested. The
[bounded native controls](upgrades/q121-16/VENUE_PROFILE_NATIVE_REPORT.md)
qualify supported modeled financial lowering on the exact local wheel, including
actual units, fees, trigger-versus-fill and clock boundaries. Installed final
artifact qualification and full P2/P3 closure remain separate; unsupported
combinations are not fake PASSes.

## Explicit Attached Native Binding

`quantbt.adapters.venue_attached` adds `OKXAttachedRuleV1` and
`VenueAttachedBindingV1.compile(...)`. It compiles supported attached intent to
the existing `ExecutionAlgorithmTask`/`ActualFillBracket`, not another engine.
Pass the binding through the existing static financial-order call:

```python
result = endpoint.backtest(financial_request=request, venue_binding=binding)
```

The request must already contain exactly `binding.task`; compilation does not
insert orders, infer an account, or mutate the request. `simulate` forwards the
same keyword. The caller explicitly binds numeric account/symbol/settlement IDs
to the venue context, which preserves its string identity, units and source
revision. Result metadata `venue_attached_binding_v1` records that association.
The core financial transport and native schema remain unchanged.

Single TP uses its actual filled quantity; split TP uses fixed contract quotas
and requires full parent fill. The explicitly dated rule chooses old full-only
or updated full/partial-then-canceled activation for single TP. No rollout clock
is inferred from the announcement date. This subset admits conditional limit
TP plus one SL, common last/mark/index source, a native GTC market/limit parent,
and an isolated static task with subsequent parent cancels. Exact grids,
multiplier, minima, native profile and window must match before native access.
Actual-VWAP direction remains native-validated at activation.

Market/resting TP, SL-only, mixed sources, opening inventory, external operations,
additional policies, lifecycle/definition/carry overrides and feedback/family/WFO
binding routes explicitly reject. Close-All execution is still unsupported;
authorization for payload translation does not resolve current position size.
Fill-OCO, reservations and execution retain the generic modeled native contract,
not full OKX equivalence. The nested mapping's `attached_activation` remains
`NOT_QUALIFIED` for translation alone; binding metadata separately identifies
the compiled activation. No automatic default promotion occurs.

The [source report](upgrades/q121-16/VENUE_ATTACHED_BINDING_SOURCE_REPORT.md)
distinguishes pure/method-body proof from actual accounts and installed
qualification, which remain required before runtime/release claims.

The later [eight actual attached controls](upgrades/q121-16/VENUE_ATTACHED_PUBLIC_REPORT.md)
qualify this named single/split/full/partial-cancel/prefix subset on exact
native91e5aa78. The16deferred legacy lowering nodes also pass with zero accounts.
Partial-cancel can finish the financial account while retaining a generic
algorithm `Incomplete` request-remainder status; do not report policy success
from flat inventory or NAV alone. Final installed-core qualification and
dynamic Close-All remain separate requirements.

## Quantity-Free Close-All Candidate

`quantbt.core.order_close_all` defines `AccountPositionCloseAllMandateV1`,
`AccountPositionCloseAllTaskV1` and explicit `ExecutionAlgorithmBundleV2`.
The mandate authorizes the whole native net account/instrument position,
including inventory unrelated to a campaign. It is not inferred from a Boolean
translation guard, opening position size or client-received inventory.
The new capability `order_account_close_all_v1` is mandatory; old wheels must
reject before account construction. Legacy V1inputs remain unchanged.

The [source report](upgrades/q121-16/CLOSE_ALL_SOURCE_REPORT.md) is followed by
[native qualification](upgrades/q121-16/CLOSE_ALL_NATIVE_REPORT.md):1,261current
Rust nodes and one exact26-capability wheel pass units/artifact metadata.
At that native-only cutoff actual public accounting/lifecycle remained required;
the named controls below now supply that static subset. Final installed-core
and matched cost proofs remain required. Do not call this candidate usable on the previously
qualified25-capability wheel. Its explicit modeled first-observation/IOC /
pending-exit conventions are not blanket Binance/OKX or live OMS conformance.

The later [15named public controls](upgrades/q121-16/CLOSE_ALL_PUBLIC_REPORT.md)
qualify this synthetic static subset on exact4c5153b6with actual accounting,
prefix/retention and detached getter checks. `full_report/show_metrics` add
`account_position_close_all` only when the feature is configured, directly from
native state. A task can be Filled while later inventory remains; partial IOC
remainder, no liquidity and rejected commitment/minimum remain explicit.
No campaign/closed-action claim is inferred. Final installed-core, supported
lifecycle reconciliation and matched cost gates remain separate requirements.
