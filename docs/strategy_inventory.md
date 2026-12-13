# Strategy inventory on a shared netting account

**Current installed qualification:** [report](upgrades/q121-16/SIX_EXECUTION_FINAL_REPORT.md)
joins the690member core91ab77ad/native9e29b7ef pair to actual Python/Rust/Nautilus
controls and cold original accounting. Prior installed/native pending notices
below are superseded within its explicit NETTING/profile scope. Independent
hedge/margin accounts and broader outcome authority are not inferred.

**Current Rust source:** [report](upgrades/q121-16/RUST_OWNED_SOURCE_REPORT.md)
adds the same owner-first NETTING contract inside FullSession for explicit
V4/V5. Actual native fills/costs/funding drive inventory; callback views and
target resolutions are detached native facts. Owner-only reduction cannot
borrow other inventory. Tiny quantities use scaled reconciliation, not a
global unit epsilon. Current core/installed acceptance remains separate.

[Quantity/close successor](upgrades/q121-16/QUANTITY_LEGACY_SOURCE_REPORT.md)
completes the named Python fractional-quantity source audit: declared lots close
exactly across physical/owner/journal state, zero-step symbols retain valid
small inventory, and stable entry basis prevents a flat-price false win. V4
open and explicit V5 close ingress share this book. Native/installed/final
composition and broader outcome authority remain pending.

The [Nautilus successor](upgrades/q121-16/OWNED_NAUTILUS_SOURCE_REPORT.md) also
uses this observer under explicit `NautilusCandleExecutionV1`. Native wallet/
currency witnesses and account-owner rounding adjustments reconcile actual
money without a second account. Rust/installed/final composition remain pending.
The separate Python fractional-quantity audit is still required; the Native
lot fix does not certify that path.

The source candidate adds explicit `OrderCommand(strategy_id="alpha-a", ...)`
to Python V4 chronological execution. It does not derive ownership from an
arbitrary metadata label. A command without a typed owner belongs to the
`__account__` bucket. Order IDs remain unique across the account.

The one account continues to own equity, fees, funding, margin and liquidation.
The inventory book allocates actual accepted fills to strategy lots. It never
executes an independent cash account or sums standalone equity curves.

## Netting and costs

- Reduce-only commands can reduce only their strategy's actual inventory;
  requested quantity is clamped to that inventory. They cannot consume another
  strategy's units. Closed-cycle cancellation includes strategy identity.
- An opposite non-reduce order on this NETTING account closes its owner's
  opposite inventory first, then other owners in stable insertion order, then
  opens any residual for the command owner. This is declared order-dependent
  netting, not simultaneous opposing positions at a hedging venue.
- Basis follows each owner's actual executed entry VWAP. Realized and
  unrealized PnL use its lots and instrument multiplier. Fees are charged once
  to the command strategy; funding uses the actual entitled inventory.
- Lifecycle edits cannot amend/replace/cancel another owner's order. Once
  ownership is enabled, cancel-all is restricted to the command owner, including
  the unassigned bucket. A parent/OCO relationship cannot cross owners.
- V4/V5 scope chronological OCO siblings by owner on Python and Rust.
  Different owners may reuse a group ID with independent orders. A rejected
  replacement preserves the working target, its aliases and its priority.
- Liquidation records non-fill terminal MTM and the account writeoff separately;
  it does not manufacture exit fills or realized trade outcomes.

For two entries1@100and1@110, closing the first owner's1@120 leaves the second
owner's1@110. Owner realized20plus unrealized10 equals account gross PnL30.
The physical account's average-cost realized15plus unrealized15 is a different
realization split with the same total. Do not compare or sum those realization
columns as if their cost-basis conventions were identical. Fees/funding are
separate posted costs. With multiplier2and fee.001, account NAV from1000is
1059.34; the supplied funding control instead ends1027.8.

## Opposing owners on the same symbol

On chronological V4/V5, distinguish a **signed position target** from
a **fixed order size** before submitting an opposite instruction.
Suppose A owns +5, B owns zero and the account holds no other lots.

| B's instruction | Required sale with sufficient margin and depth | Final A | Final B |
|---|---:|---:|---:|
| Sell 8 lots | 8 | 0 | −3 |
| Explicit `PortfolioTargetV1(-8)` with reversal enabled | 13 | 0 | −8 |
| Target zero or reduce-only from B | 0 | +5 | 0 |

A target across zero can close **all opposing owners** first. The target
size is not a maximum order size. Use a fixed order to bound the submitted
quantity. Use an owner-scoped reduction to protect other owners' lots.
The target freezes in units at the first eligible price. Each retry uses
the current NET quantity when opposed and the owner's quantity otherwise.
Priority, expiry, margin, lot size, active closing policies and available
depth still apply. A sequence of conflicting targets is order-dependent.

For either sale, if only 2 lots execute, A retains 3, B owns zero and B
pays that fill's fee. A realizes the change from its own cost basis.
B's managed TP/SL cannot activate on this offset alone. Its first
newly owned lot supplies the basis. A completed offset leaves no new
protection. Check the [execution tests](../tests/q12116/test_opposing_owned_execution.py)
and [competing targets](../tests/q12116/test_owner_exit_add_contention.py).

For simultaneous long and short **virtual** allocations, use the
[netted intent actor](alpha_portfolio.md#allocate-virtual-targets-on-one-instrument).
An internal transfer at a declared reference changes sleeve PnL but
creates no physical fee or volume. Attribute funding to the lots at
fixing and use the effective revision at its receipt clock. A physical
liquidation posting is already reflected in the trade flows. Do not add
its realization to virtual mark PnL a second time.
[Signed fees and transfer checks](../tests/q12116/test_cross_owner_cashflows.py).

## Reading results and callbacks

Use the existing chronological event facade with explicit
`ChronologicalOHLCV1` and `backend="python"`. Command timestamps retain V4's
effective-bar label semantics; callbacks still become effective next bar.
Strategies inspect `context.strategy_positions[strategy_id][symbol]`.
The context contains a detached mapping, not the mutable engine inventory.

`result.metadata["strategy_inventory_v1"]` provides owner quantities/basis,
realized/unrealized PnL, fees/funding, termination adjustments and reconciled
total PnL. Audit adds per-fill netting allocations and per-bar owner marks.
Score keeps the same economics and final owner aggregates with no invented
detail ledger. `detail_start_fill` identifies late ownership activation after
an unassigned prefix; that prefix's actual basis/costs remain in its bucket.
Unsupported or overflowing ownership requests fail explicitly.

## Current qualification

The [source controls](upgrades/q121-16/STRATEGY_INVENTORY_PUBLIC_ADMISSION.md)
pass12actual public accounts and full cold readback,47focused pure controls,
1105affected pure tests and architecture. An optional-observer unit-fixture
failure is retained; the narrow missing-attribute guard changes no constructed
account behavior and causes no financial replay.

This source is **not yet in the earlier certified wheel/sdist**. Exact installed
qualification, native ownership support and its composition with general
adaptive protection/portfolio targets remain pending in the
[completion program](upgrades/q121-16/SIX_WORKSTREAM_COMPLETION_ADMISSION.md).
No default promotion or broad six-workstream PASS follows from these controls.
# Adaptive protection and portfolio source successor

`OwnedProtectionV2` now uses this book for actual owner VWAP/quantity, partial
protection and explicit inventory adoption/reversal. Callbacks receive detached
`strategy_positions` and `strategy_inventory` views. `PortfolioConditionalV1`
uses the same account/book at the execution frontier. See the
[source report](upgrades/q121-16/OWNED_ADAPTIVE_SOURCE_REPORT.md) for1146 pure/
40 new accepted public accounts and exact limits. The new source has no installed
or native certificate yet; per-owner completed-episode/action statistics are
not inferred from this lot/PnL observer.
