# Q121-04 Financial Operation Contract

## Authority And Compatibility

`quantbt_engine::account::native_currency::FinancialAccountV1` is an explicit
native-currency contract inside the existing account substrate. It reuses the
existing pure linear `preview_position_delta` law. A run uses one selected
financial authority; it never adds this ledger's NAV to another engine's cash.
Legacy `LinearGrossCrossAccountV1`, FillReplay V2, target/event/portfolio/options
defaults and WFO methodology remain unchanged. General public-route lowering
and margin/product/lifecycle promotion remain their later phases.

Actual entry points:

- Python `quantbt.core.financial_replay.run_financial_replay` with a frozen
  `FinancialReplayRequest`; no new `QuantBTEndpoint` factory.
- Native `_quantbt_native.run_financial_account_v1`, one batch call; a missing
  implementation fails explicitly, never falls back to the old linear replay.
- Rust `run_financial_replay_v1` and the same account's preview/commit methods.

The Python module packs configuration and facts only. There is no Python
production financial loop, matcher, rate scheduler, strategy callback or metric
replay. Native exceptions retain typed partial buffers after committed work.

## Numerical And Source Contract

Accounts/currencies/instruments are prepared dense physical bindings. Input
amounts are signed integer counts of the supplied exact currency quantum;
price/quantity grids use Q121-02 primitives. IDs/counts reject booleans, negative
IDs, overflow and ambiguous float conversion. Operation/source IDs are unique
within a run, not provider-local IDs blindly reused across accounts/streams.

Spot/premium cash is computed with checked exact products and rounded **once on
the signed cash posting**. Products may be smaller than the18-decimal ingress
scale without being prematurely rounded. Floor/ceiling retain their declared
signed meaning; they are not a venue rule or a profitability guarantee.
Linear average-cost/PnL analytics retain the existing f64 law, then book through
an explicit binary-pricing-to-count rounding boundary. Analytical NAV tests use
abs1e-9 + rel1e-12 in the named reporting unit; counts/IDs/order never use epsilon.

Every operation carries operation/source/causation/correlation IDs, economic and
availability times, source revision and definition reference. Exact repeated
operations are idempotent. Reusing a source with a new operation/revision is not
another fill: it requires the explicit linked correction contract. Event order
is supplied and validated, not silently sorted by the adapter.

## Operations

Borrow posts asset and principal together. Interest accrual creates a liability;
capitalization transfers it to principal, and payment reduces cash and the
recognized liability without another expense. Receivable/payable accrual and
settlement are distinct operations. Locked/reserved assets remain owned but are
not spendable. Zero principal capacity disables modeled borrowing; negative cash
does not create an implicit loan.

Spot fills exchange actual base/quote amounts; they do not create derivative
UPL. Linear fills change actual lots/basis and realize only the closed portion;
gross derivative notional never debits wallet. Premium fills exchange signed
cash and a signed premium-valued position exactly once. Expiry, inverse/quanto,
periodic variation settlement and venue margin rules are not implemented by
these arithmetic facts and remain explicit later-domain dependencies.

Actual fees/rebates are supplied in their own currency and posted by one shared
fee kernel. It consumes at most the operation's actual credited amounts, then
the declared input resources; zero cash is not a credit. Input-side budgets must
include actual fees; output fees reduce actual received inventory. Fees are not
halved, recomputed at report time or replaced by quote-equivalent charges.

## Reservations And Transaction Boundaries

Reservations bind a physical account, ID, parent/package and per-currency
resources. Preview is read-only and produces only touched balance/position/
reservation/claim deltas; ordinary operations do not clone the whole account.
Commit rejects stale/foreign/reset previews. Partial fills retain only the
declared **funded** remainder and release unused resources once.

`ModelProposal` validates currency cash, bounded credit and reservations. It is
not a venue IM/MM/withdrawal authorization certificate. `RecordedFact` preserves
representable actual fills even when a modeled cash/reservation/credit check
disagrees, and exposes discrepancies. Structural/unit/identity errors remain
errors; the committed prefix is returned rather than fabricated or erased.

Precommit faults discard staged changes. Postcommit/output faults preserve
financial state and watermark, mark the account poisoned/incomplete and refuse
dirty reuse. Simulated financial atomicity does not imply matched-package or
settlement atomicity. These account tests do not certify future liquidity/task
state that does not yet exist in this authority.

## Transfers And Corrections

Settled capital events carry from/to physical scope and native amount. A pending
transfer debits source cash into a **source-owned in-transit receivable**; its
claim index records destination and remaining amount, but adds no second NAV
asset. Only the explicit credit moves that custody to destination cash and
records the inter-account capital flow. Partial credits/refunds keep the
remainder; generic income settlement cannot collect a protected transfer claim.
This is a declared source-owned, same-currency1:1 financial model, not an
implemented transfer-time/finality policy. Transfer fees on the operation are
source-paid; receiver-paid fees use an explicit fee event on that receiver.

Corrections retain all original as-observed operations and decision references.
The cold path restates **financial facts only**, including downstream basis,
then applies the net difference at correction availability. It never replays
matching or strategy decisions. The original resource/remainder controls stay
attached to their facts; depleted reservations do not erase later actual fills
or refund nonexistent money. A corrected zero fill is a bust, with any explicitly
retained fee and terminal resource release preserved. Unsupported source/scope/
revision changes fail closed. The mathematical restatement lens is not a new
historical actor-information vintage.

## Valuation And Outputs

NAV values native owned assets + receivables - principal - interest - payables,
plus only derivative value not already in cash. Economic NAV and collateral
haircuts are separate. Mark/FX availability and staleness are checked before
cache reuse; missing/stale means unavailable, not zero. Component cache keys
include actual state, market content/revision and risk profile; reset/foreign
owners cannot reuse another account's values.

Available balance, spendable amount and remaining borrow capacity are separate
native-currency queries. Withdrawable and available-margin queries explicitly
remain unavailable without their later qualified risk profile. No universal
`buying_power = NAV * leverage` is invented.

Score/compact/audit use the same financial path. Score retains no posting audit
rows or Python dictionaries; bounded native operation history needed for
idempotency/corrections is still counted work, not free storage. Typed immutable
SoA outputs join to the exact request/definition/quantum manifest by IDs.
`COMPLETE` means the requested financial tape was consumed, not that debt,
claims, positions or a strategy lifecycle are closed. Negative NAV is retained.
No full-WFO, arbitrary-Python or crash-durable continuation claim is made.
