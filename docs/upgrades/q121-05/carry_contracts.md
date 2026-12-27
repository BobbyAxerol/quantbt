# Q121-05 Carry And Availability Contract V1

Status: local financial lifecycle qualified; W06 mixed carry/matching integration
remains explicitly pending. See the [actual phase report](phase-report.md).
No automatic/public profile promotion, version bump, CI or publication is authorized.

## Ownership And Actual Bindings

The existing `FinancialAccountV1` is the only balance/posting authority.
`account::carry::CarrySessionV1` adds bounded lifecycle metadata and cursors,
not another cash book. It uses the existing Q121-03 `CausalClock`, exact Q121-02
quantum primitives and Q121-04 financial transaction journal. No Python financial
loop, provider request, market fill fabrication or strategy rewrite is involved.

The existing typed `FinancialReplayRequest` has an optional immutable
`CarryBundle`. Python lowers it once; Rust owns the run. The native function
remains `_quantbt_native.run_financial_account_v1`. A wheel lacking that function
fails explicitly; no fallback to a bar engine is used.
Carry additionally requires native `FINANCIAL_CARRY_SCHEMA_VERSION == 1`, checked
before execution; an older financial-account-only wheel cannot ignore the bundle.

Public explicit binding:

```python
endpoint = QuantBTEndpoint.fill_replay(
    accounting_backend="native_currency_v1", report_level="audit"
)
result = endpoint.simulate(financial_request=request)
native = result.native
summary = endpoint.full_report()
```

`request` is a `quantbt.core.financial_replay.FinancialReplayRequest`, containing
all opening balances, native units, products, actual financial facts and carry
events. Its retention must match the endpoint. Mixing bar/strategy inputs or
factory account overrides is refused. This is financial replay, **not matching
or policy replay**, and its result is `NativeFinancialReplayResult`, not a
fabricated bar equity/return series. Performance metrics/plots require the later
qualified canonical return-panel service. Legacy numba_v1/rust_v2 remain unchanged.

## Identity And Clock

`CarryEvent` contains event ID, semantic source ID/sequence, economic/availability/
received time, causal references, microstep, revision, action and actual fee rows.
The caller compiles stable entity bindings; a ticker alias is not an event ID.
Exact duplicate events are ignored; conflicting bodies/revisions fail. Different
instruments at one timestamp remain distinct.

The qualified profile uses exchange-local financial facts, where supplied fills'
economic and availability times coincide. Client receive times are separate
metadata; this adapter is not a new strategy callback context. Late recorded
fills requiring a reconstructed earlier entitlement are refused by this profile,
not assigned current/future quantities. Funding entitlement is captured on actual
inventory at its declared boundary. Boundary-first and explicit causal/source
ordering come from Q121-03; an after-fill snapshot uses a later logical microstep
or a declared cause. Raw list insertion order is not an entitlement policy.
When a fixing is published late and names a cause at its economic timestamp
in the stream's dispatch history, its position history uses the proved
prefix through that cause. Stream restore retains the dispatch history and
the booked entitlement. A missing causal frontier rejects the fixing.
Uncaused historical fixings keep the boundary-first rule. A detached owner's
funding custody records retain the prior position history. A pending fixing
with a verified same-clock cause carries the lots and the original dispatch
anchor in its sealed handoff. A historical handoff missing the causal proof
refuses that fixing before it creates an entitlement.

Terms become effective when known in this initial borrow profile. Late revised
terms and forward-announcement activation are not silently backfilled. They
require a separately qualified profile/dependency policy. Estimated funding is
an observation only; final payment cannot appear before its own event frontier.

Financial operation IDs occupy values below `2^58` (source IDs below `2^62`);
carry event IDs are disjoint and
below `2^58`, with source IDs greater than zero. Generated posting fragments use
`2^62 + event_id * 16 + slot`, linked by correlation ID. This gives one identity
per financial fragment without treating one provider event as independent fills.
Capacity, timestamp density, source constraints and microsteps are bounded.
Completed carry nodes remain valid causal references for later financial facts;
they are not fabricated zero-value financial operations. An unknown/uncommitted
node still fails admission.

## Rates And Debt

Rate strings are decimal fractions, not percentages. Supported laws:

- `per_period`: `principal * rate * elapsed_ns / declared_period_ns`.
- `nominal_apr`: the same exact rational law with an explicit annual day-count
  denominator; it is not a universal APR/8760 convention.
- `effective_apy`: `(1 + APY) ** (elapsed_ns / declared_year_ns) - 1`, under the
  binary exponentiation and quantum booking policy. The kernel evaluates the
  equivalent `expm1(log1p(APY) * elapsed_ns / declared_year_ns)` to preserve
  small growth until booking. The exact ratio path reduces a full period
  to the declared rate and handles other rational powers within checked
  integer bounds. When the powers on each side of a quantum boundary fit
  in unsigned 128-bit integers, the kernel can compare their ratios using
  integer quotients and remainders even if cross multiplication overflows.
  Irrational growth is off-grid in `exact` mode. Rounded cases outside
  the checked proof range use the binary booking policy.
  Checkpointed interest keeps its posted value.

Rates, free quota, capacity, grace, freshness and an optional per-accrual-event
minimum are explicit. Positive eligible accrual may be raised to that minimum;
zero rate, zero eligible debt or zero elapsed time cannot create a minimum charge.
The minimum is **not** a claim of a venue's hourly/monthly charging convention.

Accrual rounds once per registered event. Ten0.004 amounts at cent quantum may
post zero; they cannot be replaced with one0.04 debit. Rate/principal changes
first accrue the completed old interval, then change terms/quantity. Capitalizing
recognized interest moves it to principal without a second expense. Reports do
not capitalize debt. Static and current exogenous capacities both bound new
modeled borrowing; shrinking capacity does not erase existing debt.
Supplied borrow/repay/interest-payment/capitalization facts also close the old
derived interval atomically before changing principal or interest. A failed fact
commits neither the staged expense nor its cursor. Direct `accrue_interest` on an
interval already owned by this derived profile is refused as ambiguous, rather
than charging it twice. A supplied recorded fact is not model borrow permission.

Repayment has a maximum budget, interest-first/principal-first order and an
explicit partial-payment policy. Only actual available currency is used.
Recall records an obligation/shortfall; it does not liquidate unrelated assets,
execute FX or infer collateral-sensitive borrowing. Tiered/nonlinear policies
outside the declared free-quota/flat-rate profile fail instead of being relabeled.

## Funding Entitlement And Corrections

Linear funding payment is `-actual_lots * quantity_quantum * multiplier *
reference_price * final_decimal_rate`, rounded in the settlement currency. The
entitlement stores actual lots and requested lots separately. A later fill,
predicted rate or final target cannot rewrite that snapshot.

`FundingEstimate` records an observation. `FundingPayment` consumes its entitlement
once, with an economic clock at or after the fixing. A regular fixing is tied
to the native account, instrument, physical side and timestamp. A distinct Net
snapshot at the same tick must cite a same-instrument position change to prove
its own cutoff. Exact retransmissions keep their existing identity. A second ID
for the same fixing is rejected. A sealed handoff retains original fixing clocks for
unpaid entitlements first and for paid entitlements within the audit budget.
Adding a fixing at or before the predecessor seal requires proof of prior
fixing clocks for the same account and instrument. A detached V6 owner
requires the bill's economic clock to fall within its physical lifetime.
Availability and client receipt clocks can follow the bill's economic clock.
`FundingCorrection` identifies the original payment and advances its revision.
Its economic clock must be at or after the original payment and within the
physical owner lifetime for a detached V6 owner. It appends only corrected-minus-old
cash at the new frontier. Original trace and source references remain.
The `carry.funding_payments` page shows the latest amount and revision
of each payment. Summing that page with prior versions would count the
original bill twice. When a correction coincides with a new fixing after
a reversal, attribute it to the earlier position. The later fixing uses
its own side, size and reference even if both positions are flat by payment.
[Reversal and restore example](../../../tests/q12116/test_funding_revision_at_next_fix.py)

Outcome readback uses the original native dispatch and the optional
`financial_funding_fixing_anchors_v1` evidence for late same-tick fixings.
Archives lacking the required order evidence report unavailable. The policy ID is
`retain_observed_entitlement_v1`: historical fill corrections do not silently
recompute the already-observed entitlement. Recomputing entitlements from restated
holdings requires a different approved policy. No strategy/RNG/matcher replay is
performed. Other externally derived carry facts need explicit authorized input;
unknown dependency revisions fail closed.

## Distribution, Rebase And Share Value

Distribution uses actual eligible available units plus explicitly eligible locked/
reserved units. A reward may accrue to a different recipient account/currency;
the fixed per-unit reward conversion is declared, never inferred from FX. It
creates a receivable first. Payment replaces that claim with available assets;
it creates no second income. Partial unpaid claims survive terminal reporting.
Late derived yield without a qualified historical inventory snapshot is refused;
current holdings cannot substitute for the earlier entitlement. Combined income,
redemption and transfer claim owners protect the same receivable custody jointly.

Rebase changes native owned units. The qualified profile refuses native debt or
live reservations in that same rebasing asset without a matching transformation
policy. Locked redemption quantities are transformed together with custody when
`include_locked=True`. Rounding is per identified custody component, including
unallocated locked inventory; pending already-accepted output claims do not also
rebase. Original requested units, issuer capacity and quote terms are not silently
expanded. Rebase/cancel cannot strand an unrecorded locked remainder.
Direct unlock, locked-input conversion or inventory transformation cannot consume
custody already assigned to a live redemption. Its lifecycle must release it.

Share-rate yield keeps units fixed and changes receipt value relative to its
underlying. It is not a cash reward or quantity rebase. One-level positive ratios
are supported; cycles/nested ratios and zero-value recovery conventions require
another explicit profile. FX freshness is inherited from the underlying price;
a ratio update does not refresh a stale market mark. Debt, interest, existing
reward claims and actual linear hedge exposure remain in whole-account value.

## Redemption, Conversion And Transfers

Redemption request validates units/minimum/quote/capacity and locks owned input.
Accepting an actual partial consumes locked input into a single output-currency
receivable using declared ratio/quantum; it never counts both representations.
Payment reduces that claim and credits cash. Cancel returns only still-locked
input; already-accepted pending output remains a claim. Expired quotes, blocked
withdrawals, zero rounded output and insufficient capacity do not produce fills.
Fees are actual native-currency postings, not a quote-equivalent reward hack.

Transfers use the Q121-04 source-owned claim index. Request moves source available
cash to a receivable; destination receives nothing yet. Actual partial credit
moves value and linked capital flow to destination. Return/refund restores only
the remaining claim, never historical fees. Receiver-paid fees must be explicit
fee facts on that account. Same-currency1:1 transfer is a declared financial
model, not blockchain/bridge finality or exchange-native atomicity.

## Liquidity, Terminal State And Recovery

Available/reserved/locked cash, receivables and debt are separate. The native
liquidity table exposes due recall shortfall without subtracting reservations
twice. Receivables are not available cash or automatically converted funding.
Forecast scenarios are not actual funds. Positive NAV can coexist with a due
currency shortfall; there is no universal buying-power or forced-conversion rule.

`COMPLETE` refers to the financial tape, not a closed strategy. The separate
lifecycle status lists debt, claims, locks, positions, reservations and future
events. Truncation never forces repayment, free close or settlement. Score keeps
required counters and terminal obligations while omitting per-event audit rows.
Compact/audit follow the same financial logic.

Canonical cold-path fields are typed native buffers, not a second cashflow
calculation. `carry_trace` has width9: event ID, economic time, availability time,
account ID, currency ID, eligible count, booked count, requested count and
disposition. Unbound account/currency use `-1`. `carry_liquidity` has width10:
account, currency, available, reserved, locked, receivable, principal, interest,
recalled flag and due-currency shortfall. `carry_outstanding`, required counters
and lifecycle status remain available in score mode. No bar frequency is encoded
as an entitlement multiplier.

`CarrySessionV1::checkpoint()` is an opaque **in-process Rust financial/lifecycle
checkpoint**: it includes clock, pending input nodes, rate/entitlement/claim state
and the full financial authority, with a fresh preview owner. It does not certify
Python strategy serialization, process recovery or exact full-WFO continuation.
Structural failure poisons reuse and exposes the committed financial/telemetry
prefix. All postcommit facts remain; a dirty retry is not a new run.
The session exposes a read-only account view; a caller cannot reset or mutate the
financial authority independently of the clock and lifecycle metadata.
An unexpected dispatch panic poisons both the lifecycle owner and financial
authority, preserving the actual committed prefix and uncertain event identity.
A secondary liquidity-table error does not discard that committed account.

## Public Compatibility Scope

Existing target/portfolio/event/package callers share funding preparation.
`FundingEventRates` is a versioned settled-event input requiring exact timestamp
alignment on the legacy UTC00/08/16 schedule; it never forward-fills payments.
Unexpressible off-bar schedules use the explicit economic-event contract or fail.
Bare Series remain observations under the declared close-proxy interval model;
coarse rate sums are not a universal event-reference-price certificate. Missing
enabled bindings are errors; explicit zero and disabled funding remain distinct.

New mixed-currency debt/yield/redemption execution during arbitrary callback,
intrabar or package matching is not inferred from this adapter. Those actual
lowering/risk/product integrations remain Q121-06/07/08/11/12/15. They must reuse
these financial/carry laws and requalify their full packet; helper conformance
does not promote a different public execution route.

### AG81–89 · Boundaries for proposed and recorded account operations

Raw financial operations form an ordered journal. Swapping two same-time
postings can change the spendable balance. A late funding fixing with an
explicit anchor requires earlier economic fills for that position to have
reached the exchange by the anchor dispatch. At the same timestamp the
dispatch order matters. If the earlier fill was already booked outside this
prefix, the fixing fails and the partial result retains the fill.

After the engine has captured an entitlement, a newly reported trade
strictly predating the fixing on the same account, instrument and physical
side would require restating the entitlement. Reject that report before
changing the order or ledger. Preserve any payment already posted. Neither
checkpoint restore nor late client delivery changes this rule. A trade at
the fixing timestamp can still follow the fixing. Unanchored historical
fixings retain the boundary-first rule. Existing correction and duplicate
report policies still apply.

A modeled withdrawal from a replay account with open lots lacks a live
collateral release check and is rejected. An order session with only spot
bindings and no margin request retains its original wallet hold checks.
Explicit request fees in an order session can be charged even if the
principal is denied. A terminal risk frame cannot
authorize it. In a replay without an order session, transfer principal and
fees must pass one preview. An insufficient proposal creates no claim and
charges no fee. Recorded external facts retain their original treatment.
Risk collateral haircuts apply to positive custody separately from negative
available cash. An overdraft keeps its full value.

For immediate side-specific maintenance, one hedge trader can share gross
cross collateral with one or two donors under a single settlement currency,
unit collateral factor, quote liquidity and no delayed business responses.
A working reduce-only GTC holds only its accepted remaining lots. The IOC
can use residual inventory and depth after checking the pool again.
This does not qualify a delayed three-account IOC or two simultaneous
mandates at one risk frontier.

#### AG107 · Settlement of an immediate pooled hedge reduction

An unfunded projection of the entire unreserved maintenance IOC cannot
displace an earlier funded GTC covering the same Short or closing the same
Long. The manual order is still subject to its own checks. The IOC sees the
remaining quote after that fill and the engine rechecks the pool.

For an adverse or flat linear close on this single-quote profile with
nonnegative fees, the IOC attempts the largest exact lot multiple that fits
the trader's wallet, capped by its mandate, free lots and residual depth.
The native ledger previews realized loss and actual fees without consuming
the quote. A zero affordable quantity retains the existing refusal.
All risk checks still apply to the selected quantity. A partial liquidation
may leave a maintenance deficit. Donors never pay for the trader's fill.

For example, after the GTC, a trader with 62 in cash can realize 35 of loss
and pay a fee of 1 once. Even if two lots are offered, the IOC fills one
lot, leaving 26 in cash. The unfilled quantity expires. This sizing rule
does not extend to FOK, manual IOC, delayed sweeps, multiple depth levels,
rebate schedules or credit-backed liquidation.

Observation rows retain FX and mark witnesses only when both economic and
availability times are at or before sampling, including restored rows.
Execution evidence omits reports received after the request horizon.
An unpriceable terminal NAV remains null with UNKNOWN reconciliation.
