# Shared-capital alpha portfolios

For scheduled same-instrument orders, see [shared reduction rights after confirmed cancellation](upgrades/p0/shared.md). This policy is opt-in.

`QuantBTEndpoint.alpha_portfolio()` runs order-driven alphas against one
native account. Each alpha owns a disjoint instrument set and has a capital
claim, mandate and receipt history. The native account owns admission, fills,
fees, funding, positions and cash. [Execution ownership](architecture/execution-plan.md)

## Supported configuration

| Input | Supported contract |
| --- | --- |
| Account | One initially flat physical account, one quote and reporting currency, positive opening cash. Linear instruments in net position mode with native gross cross margin. |
| Strategy | At least two registered `on_order_event` callbacks. Each native instrument has one owner after alias resolution. Submit typed `OrderExecutionCommand` instructions in native lots. |
| Market | Typed `PortfolioMarket` with an audited native order request, a complete identity registry, explicit per-alpha decision slots, causal marks and unit FX. Quotes, fixed price bands and fee rules are declared inputs. |
| Capital | Static allocation or a registered capital policy. Grant and recall move claims inside the account. External quote deposits and withdrawals use the explicit native operation tape. |
| Runtime | Rust with sequential feedback, retained native valuations and `audit` retention. The core and companion wheel must support the committed-risk and capital-resource readers. Local qualification uses CPython 3.12 on Linux x86-64. |

Use the core and companion artifacts named in the [qualification
plan](../upgrade/implement.md#mac-v05-p14). Verify import and pairing with
the [native installation guide](native/install.md).

## Run the two-alpha example

```bash
python examples/mac_shared_capital.py
```

The example uses synthetic prices and initially funds the account with
1,000 quote units. The trend and reversion alphas decide at different
nanosecond slots. The policy grants 360 and 240 units and rejects an
oversized request. Two native fills cost two units each. Final cash is 996,
treasury claim is 400 and NAV is 1,026. [Runnable example](../examples/mac_shared_capital.py)

The example uses the simple configuration with `account`, `initial_capital`,
`alphas` and `capital_policy`. An advanced configuration passes a typed
`AlphaPortfolioSpec` through `spec=`. Both forms take the same trusted
`ComponentRegistry` and `PortfolioMarket`. `validate()` checks the manifest,
native capabilities, ownership and clocks before it starts factories.
`backtest()` creates fresh strategy, policy and account state.

Register each strategy or policy with its kind, reference, version, code
digest and typed parameter schema. Pass the same identity in a
`ComponentRef`. Keep money quantities in integer native counts or decimal
text where the contract asks for amounts. Bind research overrides with
`with_parameters()` using paths `("alpha", alpha_id, parameter)` and
`("capital", parameter)`. The registry validates each value against its
declared type before a candidate runs. Strategy and capital policy
factories must return a fresh instance for each run, including a
restored run. Slotted instances need weak-reference support
(`weakref_slot=True` on a slotted dataclass where available, or
`__weakref__` in explicit slots).

## Decision and receipt clocks

An alpha wakes at a declared native decision slot or when an order or
funding receipt for that alpha is delivered. Native order reports carry
`economic_at`, `available_at` and `received_at` in UTC nanoseconds.
A fill can change the physical ledger before the callback observes it.
The callback's `decision_id` is local to the alpha and follows its delivery
sequence. Use stable order and report IDs for reconciliation.

Use `context.known_position_count(account, instrument)` for received lots
on an owned instrument. Size new exposure from eligible capital in
`context.capital`. The physical wallet is shared and its balance lookup
raises `SHARED_BALANCE_UNAVAILABLE` in an alpha callback. A foreign position
lookup raises `POSITION_OWNERSHIP`. A cancel or amend must address an order
owned by the submitting alpha.

A working order can hold capital until its cancel or fill receipt arrives.
When committed native state is ahead of the delivered owner state, the
recall decision records `WAIT` with `PENDING_OWNER_RECEIPT`. A policy can
use the next frontier's delivered holds to retry with a new action key.
The policy resource view uses cash, position effects and prices received
at its decision clock. Headroom describes the received positions under
gross margin. Native admission separately checks working-order
completion on the committed account. The pending owners in the policy
view have submitted commands awaiting their delivered response.
The joint acceptance example waits for the cancel receipt before
transferring the released claim.
[Receipt and restore example](../tests/test_mac_p11_joint.py)

### Principal and owner equity at a transfer

A recall or reallocation moves granted principal. The controller limits the
transfer by the source claim less its margin charge and working holds, the
remaining account resource budget and any destination mandate. Fees and
funding change economic equity through native postings. They do not rewrite
the principal balance. This shared account permits risk sharing. Do not use
this profile to enforce a separate loss floor for each alpha.

For example, a claim of 110 with a margin charge of 80 can release 30 once
the working hold is gone and the account has enough headroom. With an entry
fee of 2 and funding debit of 78, the owner's equity immediately before the
transfer is 30. After the transfer its principal is 80 and equity is zero.
The transfer itself adds no PnL to the physical account. A decision sees
only delivered facts. Retrospective attribution uses the postings at the
flow boundary, including payments whose receipt arrived later.

Check `result.alpha_returns[alpha_id].status` before using a full-period
return. Zero equity after redemption gives `FULL_REDEMPTION_SCOPE_END_REQUIRED`.
A transfer from positive to negative equity gives `INVALID_REDEMPTION_CAPITAL`.
If equity was already zero or negative before the flow, the status is
`NONPOSITIVE_FLOW_BOUNDARY_REQUIRES_NEW_SEGMENT`. A zero attribution
residual alone cannot establish a usable owner return.
[Funding boundary regressions](../tests/q12116/test_p0_funding_redemption_boundary.py)

## Read retained results

- `result.nav` is native account NAV. `result.account(account_id)` returns the
  same retained account result for the physical account ID.
- `result.alpha(alpha_id)` exposes attributed positions, realized amounts,
  fees, funding, unrealized value and exact operation and order IDs.
  `result.alpha_returns[alpha_id]` publishes a flow-adjusted return when the
  required valuations are retained. `FLOW_BOUNDARY_UNAVAILABLE` means a
  capital boundary lacks its native valuation.
- Use `result.native_result.financial_audit_page(section, start)` to read
  account postings. Sections include `account.operations`, `account.fees`
  and `account.position_postings`. Follow each page's `next_start` to its end.
- `result.export_attribution(path)` writes run and report digests, exact
  native IDs and integer cash counts as decimal strings, the cash quantum,
  and the signed attribution residual. These views use the retained run.
- For APF and RI readback, use `result.account_observation_digest` as the
  valuation source revision in the typed evidence manifest. Call
  `result.to_account_evidence(spec=endpoint.spec, manifest=manifest)` to
  produce the full-account bundle from native observations and receipts.
  The evidence carries the delivered clocks for fills, external principal
  and fees. [P13 account evidence](upgrades/mac-v0.5/p13/phase_review.md)

Use `endpoint.begin()` to advance a session explicitly. Checkpointable
strategies and policies implement `snapshot_state()` and `restore_state()`.
Resume with `endpoint.begin(checkpoint=checkpoint)` and the same bound
inputs. Use the session as a context manager to release the native owner.
[Native checkpoint contract](native_session_checkpoint.md)

For walk-forward, return
`FinancialWfoExecutionV1(request=joint.market.request, portfolio=joint)`
from the bound financial provider. Use audit retention in both provider
and execution. The provider supplies the frozen policies for each action
window. Roll forward within the declared account role and request
observations for every scoring boundary. [Financial WFO ownership](financial_wfo_ownership.md)

## Scope and migration

This route supports declared modeled quotes, fixed fees and linear net
funding. Joint observed depth, BAR1M, same-instrument ownership, hedge mode,
options, inverse contracts, shared packages, physical inter-account
transfers, multi-currency valuation, segregated and hybrid topology, and
venue portfolio margin require other qualified endpoints or profiles.
Modeled quotes use input prices and declare their availability and size.
Venue execution and paper or live parity require their corresponding
evidence. [Profile and refusal evidence](upgrades/mac-v0.5/p12/phase_review.md)

Use `QuantBTEndpoint.portfolio()` for existing position-matrix workflows
and the existing financial event endpoint for a single callback. The
shared-capital factory is an explicit opt-in. For rollback, install the
exact prior core and companion pair together and use that release's
endpoint and checkpoint contract. Keep the source market inputs and
recorded run identifiers to reproduce results across versions.
[Release and rollback plan](../upgrade/implement.md#mac-v05-p14)

## Allocate virtual targets on one instrument

`quantbt.alpha_portfolio.netted_intents.NettedAlphaIntentsV1` is an explicit
actor for `event_driven(accounting_backend="native_currency_v1", backend="rust")`.
Bind it to the native financial request, one linear quote-settled NET
instrument and declared target batches. Each batch has an exact decision
slot, a received transfer reference, an execution limit and a lifetime.

The actor matches opposing virtual deltas internally in stable alpha-ID
order. Every internal transfer has zero physical volume and fee. Only the net
delta enters the native matcher. A sign flip reduces first and waits for
the terminal receipt before opening the other side. If the reduction is
partial, a later batch can replan from the received position. Native fill
receipts allocate external lots and signed quote fees once. The gross lot
guard covers intermediate virtual positions and the final target.
For this single-instrument actor, the stable ID split determines priority
when all partial receipts fit. If that order alone would exceed the cap,
the actor allocates reducing lots up to zero first, then growth, with
stable IDs inside each step. A checkpoint of such an in-flight batch
carries `allocation=reduce_first_v1`. Resume on a compatible runtime.
Renaming IDs can change the recipient of an indivisible lot or fee.

In the joint portfolio result, fees attached to external capital operations
are charged once at account level. They reduce NAV without reducing the
gross principal used for claims. The reconciliation therefore deducts these
fees separately from sleeve fees before computing the signed residual.

Read `accounts` for virtual lots, gross PnL at a named mark and quote-native
fees. The native result owns cash, margin and portfolio NAV. The actor's
explicit checkpoint state pairs with the existing native stream. This scope
covers one cohort, fixed instrument units and one settlement currency.
Overlapping ownership by independent actors in `alpha_portfolio()` requires
a joint allocation contract.

For the linear quote NET cohort, bind the funding schedule and any native
maintenance IOC mandate in the original financial request. Run with retained
financial audit and actual-clock pages, then call
`actor.financial_attribution(result)` on the completed result. It returns
the retained native result identity, paid funding at each original fixing
with its latest revision and receipt clock, and each actual liquidation fill.

A transfer records the order callback that changed the virtual books.
With sequential feedback this can be a client Feedback event before the
scheduled Decision at the same nanosecond. Attribution follows the native
dispatch ordinal of that callback. Keep the caller checkpoint together
with the corresponding native checkpoint and its trusted digest. Earlier
snapshots without a callback ID support scheduled Decision readback only.
To recover historical feedback transfers without that witness, replay
from an earlier verified state.

Funding is apportioned by signed virtual lots at the native fixing. A net
long position can include a short sleeve with an offsetting credit. The
deterministic integer split preserves every paid native count, including
rounding and corrections. A zero native bill at zero net exposure yields
zero attributed cash.

Each funding bill and its fee use separate cumulative allocations in
ascending owner ID order. For each prefix, multiply the signed native
count by cumulative signed lots and divide by net lots, truncating toward
zero. The difference from the preceding prefix belongs to this owner.
For lots 1, 8 and 1 and a debit of one native count, the allocations are
0, 0 and −1. Three such bills assign all three debits to the last owner.
There is no fractional carry between bills. Renaming owners can change
who receives the remainder. Use the native total for account reconciliation
and disclose this rounding effect when comparing small sleeves.

Opt-in maintenance reduces sleeves on the affected
side pro rata, using the actual filled lots. Opposite virtual lots keep
their ownership. The closeout record apportions the physical realized
quote counts and actual fees. Virtual mark PnL already incorporates trade
prices, so the allocated physical realization is a cash attribution view.

Maintenance and strategy orders use separate IDs. If a due mandate still
lacks a terminal receipt, the actor holds new targets and exposes their
slots in `outstanding_target_times`. A target may bind a declared funding
receipt wake after a maintenance order has finished. These rules preserve
scope through an explicit caller checkpoint alongside the native stream.
See the [execution validation checklist](execution_validation.md) for
market, account and venue evidence requirements.

## Shared NET targets across instruments

Use `SharedNettingV1` when several signals can own the **same** linear
instrument. It is a strategy on the existing native event endpoint. Use
`alpha_portfolio()` for separate instrument mandates, grants and recalls.
Keep one physical account. Never scale independent histories of fills to
a common end-of-hour NAV.

The example assumes an audited committed-risk request with two quote-settled
linear symbols, one gross margin profile, a decision at 3 ns and quotes
eligible after order arrival. Both symbols start flat. Use the actual native
symbol numbers, timestamps and ticks of your request.

```python
from quantbt import QuantBTEndpoint
from quantbt.alpha_portfolio import NettedMarketV1, NettedNavBatchV1, SharedNettingV1

def simulate_shared(request):
    def market(symbol, weights):
        target = NettedNavBatchV1(
            decision_at=3, expires_at=12, reference_ticks=1_000_000,
            reference_received_at=2, maximum_age_ns=1, limit_ticks=1_000_000,
            weights_bps=weights,
        )
        return NettedMarketV1(
            symbol=symbol, opening=(("A", 0), ("B", 0)), opening_mark_ticks=1_000_000,
            gross_lot_cap=250, batches=(target,),
        )

    actor = SharedNettingV1(financial_request=request, markets=(
        market(0, (("A", 1000), ("B", -500))),
        market(1, (("A", 500), ("B", 500))),
    ))
    result = QuantBTEndpoint.event_driven(
        input_mode="strategy", profile="audit", backend="rust",
        accounting_backend="native_currency_v1",
    ).simulate(financial_request=request, strategy=actor, feedback_policy="SEQUENTIAL_FEEDBACK")
    return result, actor, actor.financial_attribution(result)
```

[Executable request, fee and funding tests](../tests/q12116/test_shared_netting.py)
exercise these targets. A batch names every owner on that instrument.
Use `NettedTargetBatchV1` for fixed signed lots, including a flat target.
Use `NettedNavBatchV1` for signed basis points of **delivered NAV**.
The adapter reads one native valuation per required frontier, without
exposing the actual account or its future events to a sizing callback.
Sizing uses the decimal representation of that native float, then rational
arithmetic and truncation toward zero. Divide the signed quote budget by
reference price × quantity quantum × contract multiplier. Provide a
reference whose receipt strictly precedes the decision and meets the age
limit. The caller must prove the origin and availability of signal inputs.
Missing or nonpositive NAV fails weighted sizing. Use fixed lots for
explicit risk reduction. Expiry limits new child submissions. A submitted
IOC follows the modeled transport latency and venue effect.

At NAV 20,000 and price 100 with unit multiplier and lot size, A targets
20 lots and B targets −10 on symbol 0. Ten lots cross internally at the
declared reference. With seven external lots available, A owns 17 and B
owns −10. Physical inventory is seven. Native fees apply only to those
seven. Internal transfers change cost attribution without moving physical
cash. Books expose gross mark PnL in tick-lots. Convert each symbol with
its own price quantum, quantity quantum and multiplier before summing.
Fees and funding use quote currency counts. Never add a physical realized
cash attribution to virtual mark PnL a second time.

Ascending symbol ID determines submission priority. Stable owner ID orders
internal transfers and external fill allocation. The virtual gross limit
is per symbol. The native ledger checks capacity and fees on the physical
orders, including earlier commitments. A later symbol can be refused. There
is no guarantee of all-or-none portfolio execution. Inspect `sizing_receipts`,
`fill_allocations`, `accounts`, `internal_transfers`, native rejection rows
and `outstanding_target_times`. A terminal partial IOC can leave a target
gap. Replan at the next eligible slot. Reconcile the final audit before
using these quantities as executed exposures.

In the [shared IOC example](../tests/q12116/test_shared_ioc_capacity_clock.py),
each symbol requests ten physical lots at 100 with 20% initial margin
and one quote unit of fees per fill. Before either order matches, admission
for both requires 402. Once the first IOC fills seven lots and releases
three, the same second request needs starting capital of 342, assuming
no other postings. If funding debits seven before that request, the
threshold rises to 349 even if the client has yet to receive the bill.
Use delivered NAV for strategy decisions. An order sized from that NAV
can still fail admission on the actual account.

Use a fresh actor and the same financial request for each run. Restore only
with its matching native checkpoint and caller state. The stronger cohort
binding includes opening funds, fees, units, risk and request identity.
Old caller packets without that binding require replay from the original
inputs. The native checkpoint format is unchanged. This profile excludes
independent scheduled order producers, hedge-mode offsets, shared resting
GTC brackets, multiple settlement currencies and venue portfolio margin.

### Shared native order ownership

Use `SharedNettingV1.from_orders` when alphas issue independent orders.
This opt-in adapter uses the audited native currency `event_driven`
orders route. The target-based IOC actor above remains available for
netting opposing intents. Both routes keep financial decisions in native.

```python
from quantbt.alpha_portfolio import SharedNettingV1

def replay_owned_brackets(request):
    # Two GTC parents with command_id_base 1000 and 1100.
    plan = SharedNettingV1.from_orders(
        financial_request=request,
        command_owners=((1000, "breakout"), (1100, "grid")),
    )
    run = plan.simulate()
    return plan.identity, run.received_lots(19), run.receipts, run.physical
```

[Executable examples and independent expected counts](../tests/q12116/test_shared_owned_orders.py)
include the request builder `twins()`. Use native nanoseconds for cutoffs.
The caller must submit a causally generated tape. Keep the source clock,
calendar, plan digest and inputs. An accepted tape cannot prove that the
strategy used only information available at its decision.

* Bind **every** scheduled command ID, including amendments and cancellations.
  Each bracket uses its generated command base, each maintenance mandate its
  command ID. All children inherit the parent's owner through its reserved
  order range. Policy ID, task ID and order ID have separate meanings.
  For opening NET positions use one of these bindings per book.
  Use `opening_owners=((account, instrument, "alpha"), ...)` for a sole
  owner. For shared inventory use signed integer
  `opening_splits=((0, 0, "a", 6), (0, 0, "b", 4))`. All shares must
  have the same sign and sum to the physical opening position of 10 lots.
  Same-direction entries can share a book. Each bracket can only close
  quantity actually acquired through that parent. If another order closes
  those lots first, the bracket's right to them ends and lots opened later
  are not touched. The account keeps one net position, so with two brackets
  on one side a right ends only once the position is smaller than it.
* On the modeled futures order route with risk enabled, a reduce-only
  close must also cover a change in the physical average entry. Its cash
  bound includes subsets of already working additions on the same account,
  instrument and position side, in the completion order used for risk.
  The engine takes the largest debit per currency and keeps the split-fee
  bound separate from settlement rounding. It never posts a hypothetical
  fill or transfers a peer's reserve. An addition that arrives after the
  close must fund any increase it causes, or it is refused and the close
  keeps its reserve. An accepted stop can still be cancelled by self-trade
  prevention when it arrives or when a quote arrives.
  For example, six long lots with total entry value 616 and an outstanding
  buy of two at 120 have a possible average entry of 107. With a lowest
  sell price of 1 and a minimum fee of 1 per fill, a four-lot stop needs
  up to 428 in that settlement currency. This example assumes unit contract
  size and one-lot fills. The reservation grants no extra right to close.
* By default reserve manual reduce-only rights against the owner's opening share.
  Count the largest requested total across revisions once per order.
  Sum separate orders even if a cancellation is scheduled. A projected
  entry or future cancellation cannot pre-fund another reduction. Keep
  reversals on single-owner books.
* For a scheduled replay, pass `reduction_policy="received_fills_v1"`
  to `SharedNettingV1.from_orders` to include new same-direction fills.
  The reconciliation guard checks receipts strictly before each command's
  economic time. For example, a fill received at t9 can authorize a t10
  reduction. It cannot authorize t9 itself. An amendment from two lots
  to five needs three additional confirmed lots. Cancellation never
  refunds that authorization in this version. This mode requires lot
  quantities. Only received ordinary entries supply new manual rights.
  Protect both the bracket parent and its children from reuse. Keep a
  reserve equal to the sum of pooled mandate caps on that physical
  account, instrument and side for each reducing owner. Never release it
  on the assumption that a future forced fill will be small. A dedicated
  mandate cannot share its side with a dynamic manual reduction.
  For a [BAR1M hedge tape](../tests/q12116/test_received_rights_composition.py)
  bind the scheduled orders and use explicit strategy feedback followed
  by `plan.reconcile`. A fill received at seal +25 cannot grant a
  command at +25. A command at +26 still needs risk admission.
  Invalid histories raise `OutcomeInvalid` before an allocation
  is returned. Live order admission still belongs to the execution system.
  See the [receipt and STP tests](../tests/q12116/test_owner_receipt_rights.py).
* To reuse canceled or expired lots, select `received_release_v1`.
  An IOC can carry the cancellation in the final fill itself. Select
  `received_release_v2` to also release the unused reservation after a
  smaller amendment fills completely. For example, after reserving five
  lots and reducing the total to four, the fifth lot becomes reusable
  strictly after receipt of the final fill. An accepted amendment down to
  the already filled quantity also ends the order. A pending request or
  rejected cancel never releases rights. Recreate the plan when changing
  policy, since the policy is part of its identity.
  See [receipt boundaries](../tests/q12116/test_p0_terminal_revision.py)
  and [IOC depth](../tests/q12116/test_p0_ioc_depth_refund.py).
* For collective mandatory reductions, place the mandate command ID in
  `pooled_maintenance=(50,)` instead of `command_owners`. Reserve the
  sum of mandate caps alongside each manual owner's limit. The joint
  policy rejects overlapping bracket rights except on the native BAR1M
  maintenance agenda that retires affected protection before the IOC.
  A cancellation alone consumes no inventory. After partial liquidation
  check surviving positions and remaining protection separately.
  On the ordinary scheduled joint stress route, a working order or
  pending change on the same account, instrument and position side
  blocks that maintenance check. Use the effective cancellation clock.
  A check skipped at t5 cannot reuse a t10 quote after cancellation at
  t6. Supply a later explicit check and fresh executable depth if your
  model requires a retry. See the [timing cases](../tests/q12116/test_seeded_pool_race.py).
  The [three-owner example](../tests/q12116/test_shared_capital_pressure.py)
  checks the separate gross NET profile. An amendment specifies total
  quantity including prior fills. Reducing five to four after three fills
  leaves one working lot. A rejected increase keeps the prior remainder
  and priority. In this profile, equality with maintenance leaves zero
  shortfall. A forced IOC may leave a deficit when depth is limited.
  Inspect the actual remaining lots and maintenance shortfall after each
  attempt before assuming that the account has recovered.
  BAR1M protection retirement follows its own agenda.
  A pooled fill has
  `owner=None` and an immutable `portions` breakdown. Actual exposure
  immediately before that fill supplies weights in sorted alpha order.
  Cumulative signed quotas truncate toward zero. Split physical realized
  counts and each fee by the assigned lots. Read the parent totals or
  sum its portions once. Repeated small fills can concentrate rounding
  on one owner. This rule guarantees conservation, not execution priority.
  See the [manual, shared liquidation and hedge examples](../tests/q12116/test_shared_reduction_authority.py).
* Use the request's explicit hedge side bindings. A buy can close a Short.
  Keep the [OKX position mode](https://www.okx.com/docs-v5/en/) and
  [Binance hedge order parameters](https://developers.binance.com/docs/derivatives/usds-margined-futures/trade/rest-api/New-Order)
  separate when adapting a venue. Internal reduce-only intent does not
  imply that the Binance hedge wire request accepts that flag.
* `received_lots(t)` is the signed client view keyed by
  `(account, instrument, position_side, owner)`. A fill at t6 received at
  t9 first appears at t9. Receipts include order, root, reason, actual
  fill price, working quantity, clocks and signed costs. Apply the receipt
  cutoff to any funding readback too. Full audit and risk outputs belong
  to post-run analysis. Corrections expose the effective funding vintage.
* Retain native counts by currency. In the two-wallet example the correct
  NAV is `1001 + 2 × 19997 = 40995`. Use physical portfolio risk for
  admission and liquidation. Its offsets can change when another order
  arrives. Per-alpha isolated margin or NAV cannot be inferred from it.
  `physical_realized_count` is the change to the physical average-cost
  book attributed to the closing order. It can differ from standalone
  alpha PnL. Adding it again to marked trade PnL would duplicate cash.
* Save the complete plan identity in caller state before execution.
  Restore against the matching native checkpoint and verify the resulting
  full audit with `plan.reconcile(result, expected_plan_identity=saved)`.
  A digest rebuilt after relabeling orders cannot establish prior ownership.
  A plan using only original orders with available-wallet cash settlement
  is required. External postings, product bundles and unbound fill
  corrections need their own accounting contract. The tested profiles are
  linear positions, separate hedge books, two FX-valued settlement wallets,
  venue linear admission and a joint scenario pool. Each uses the native
  capability checks of its own request. No venue queue parity is implied.

For BAR1M shared orders, `payment.fixing_at` is the economic fixing
time. `payment.economic_at` is the modeled posting seal and
`payment.received_at` is the native publication frontier. The latter may
be later than the payment source receipt when another side or a correction
shares that seal. Allocate lots using the native fixing visit. For example,
an entry of ten, a fixing and a liquidation of four can post at one close.
The first fixing still covers ten, the next covers six. A correction to
the first bill keeps the first fixing. The completed allocation contains
the effective revision only. Use the retained native funding episodes for
historical revisions. Reject missing or inconsistent visit evidence.
See the [shared funding regressions](../tests/q12116/test_owned_bar_funding.py).
