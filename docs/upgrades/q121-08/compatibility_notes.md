# Q121-08 Compatibility And Certification Limits

The [candidate public contract](public-order-contract.md),
[matrix](order_combination_matrix.json) and [journal](work-journal.md) control
claims. Local source conformance is not installed/remote/public qualification.

## Explicit New Contract

`event_driven(accounting_backend="native_currency_v1", backend="rust")` accepts
a typed financial request and order bundle. Its order TIF, accepted-total amend,
native currency budgets and received-fact callbacks are opt-in. An old module
without the matching order/effective-rule schemas rejects; it cannot ignore the
request or silently run a different Python account/clock.

The private candidate artifacts retain source version0.4.3 for this local lane;
they are NOT the published0.4.3 capability or a new release. The approved future
pair remains1.2.1/0.4.4, activated and distributed only at the later release gate.
API0.4/coreABI0.5 stay unchanged; new request sub-schemas are versioned separately.

One financial account, one arena/index owner and one causal clock serve the new
run. The existing feedback wrapper hosts either legacy FullSession or financial
CarrySession, never parallel books. Arbitrary user Python callbacks remain Python;
static order input is one native batch. No new WFO evaluator or optimizer is added.

## Existing Routes

Calls without the new accounting opt-in retain their versioned bar contracts.
Legacy leaves amendments do not become accepted-total amendments. Legacy IOC
terminal/remainder conventions differ from the new partial lifecycle; actual
quantity, money and FIRST/FULL activation are tested separately. FOK still means
the whole original accepted demand, including when reduce-only clips capacity.

Existing R1/sparse reactive and Rust intrabar intent/session routes have actual
same-contract regression coverage. They do not automatically accept arbitrary
new financial-request/fee/TIF combinations. Source schema guards and explicit
unsupported combinations remain necessary. No venue-exact account, hedge-mode,
isolated collateral or full liquidation machinery is inferred by this phase.

## Times And Facts

Submitted/accepted demand is not a fill. Cancel pending does not release demand
or resources early. A client knows committed order/account effects only at the
declared receipt, and overtaking acknowledgements can have unavailable quantity
fields. Received inventory is not guaranteed current venue inventory.

A newly generated modeled execution uses the exchange-known execution frontier,
not an older observation's source timestamp. Delayed definition activation
similarly cancels at actual activation, while keeping original definition clocks
as provenance. Authoritative recorded executions/corrections retain their actual
supplied economic time; they are not retimed as modeled matches.

The fixed synthetic opportunity tape binds one source fact to a liquidity ID.
Changed identity rejects; exact retries are no-op even at a later microstep and
cannot restore a replaced budget. This is not09's observed book replenishment
or hidden queue calibration. Eligible-opportunity age is not a calibrated L2 age.

## Fees, Constraints And Reporting

Quote-notional and total quote debit budgets differ. Base/third-currency fees
remain in their native currencies; rebates do not finance accepted size.
Reservations conservatively bound possible split-fill fees AND spot-buy principal
rounding. The bound takes the larger of the maker and taker fee for every order,
including post-only, so a post-only order can be refused while its cash covers the
maker fee alone. Only the OKX working-credit and pooled depth routes reserve a
standing GTC order at the maker fee. Actual per-fill money equations remain unchanged. A later unfunded fee
increase can cancel an accepted remainder; acceptance is not future-fill assurance.

Fee tiers count only committed modeled order flow in their declared account/
native quote currency. No rolling venue volume, FX aggregation or correction
volume policy is invented. Direct market-fact/recorded-correction combinations
with the tier model require separate reconciliation and reject explicitly.

Definition updates use explicit cancel-all, stable identities and immutable
canonical price/quantity encoding. Tradable tick multiple can change; economic
quantum rebasing and runtime revalidation policies remain unsupported. Alias
updates do not duplicate holdings. Client callbacks do not receive an implicit
future rule feed; actual order feedback is distinct from final rule-history audit.

Score/compact omit final audit detail with explicit availability, not zero
activity. Full-report output here is a financial/order summary, not a fabricated
daily-return/trade report from terminal NAV. Shared chart rendering remains15/16.
Final audit binds definitions, IDs, quantity units, fees and receipt clocks.

## Performance Boundary

Current matched public cost is measured separately from correctness. Source03's
known generic/static cost NOT_MET remains assigned to13; this phase does not
claim universal Rust speedups. The new financial owner also has bounded cumulative
received-report snapshots and clock-metadata preflights whose costs merit later
profiling. No audit omission, changed economics or different strategy is used to
make a faster result. Requested versus materialized artifacts must be reported
when interpreting the current cost fixture.
