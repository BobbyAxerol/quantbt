# Native Package Graph V1

Candidate contract, not release/venue promotion. Timestamps are UTC nanoseconds;
money counts use the bound currency quantum; lot counts use the symbol quantity
quantum. A package is not an additional wallet.

## Route And Ownership

`QuantBTEndpoint.event_driven(..., accounting_backend="native_currency_v1")`
receives `FinancialReplayRequest.order_bundle.package_bundle`. Python supplies
immutable `PackageExecutionBundle`, `PackagePlan`, trade/financial nodes and
optional firm quote/risk/mandate observations. One native ingress lowers the
whole request; `CarrySessionV1` schedules actions, and `FinancialAccountV1` alone
posts fills, fees, reservations, liabilities and transfers. No callback-side
matching, optimizer, hedge-ratio fitting or equity reconstruction is added.

## Resource Rights

The graph is a bounded DAG, with stable IDs and disjoint generated command/order
ranges. Dependencies consume actor-known terminal/applied outcomes. An edge
allocates an exact positive fraction of the ancestor's actual available-balance
delta in one account/currency, capped explicitly. Fractions across all consumers,
including recovery branches, cannot exceed one. Reservation release is part of
the net delta; gross fills and currency-converted valuations are not credit.
An allocation is fixed at first submission; retries use only its remainder.

Client nodes cannot see undelivered order/account reports. Native modeled nodes
use exchange-available facts. Fees paid in the received currency reduce usable
output. Quote-paid fees require an explicit fee-inclusive budget on resource
buys; unsupported budget combinations reject rather than spending opening cash.
Spot lot sizing uses a declared price bound and exact grid/fee arithmetic.

## Policies And Recovery

Sequential, concurrent/best-effort and hedge-after-primary preserve independently
committed fills. Retry is bounded; hedge/unwind branches must be declared nodes.
Packages that share a start clock compete for cash and depth in `package_id`
order; an earlier start clock goes first. The order of the `plans` tuple is
kept as supplied and is not a priority key.
Deadline cancels outstanding orders but is not a free close, repayment or sweep.
Explicit external cancellation may target a package child using a nonreserved
command ID; external placement/amendment cannot overwrite coordinator intent.

Hedge mandates provide factor/Jacobian, risk numeraire, target, tolerance and
lot exposure. Known and physical quantities stay separate. Pending cancel is
still committed until the applicable effective/receipt frontier. Floor sizing
never rounds up to oversell. Missing/stale Greeks remain unavailable, not zero.
Report display currency is not the risk numeraire.

## Source Revisions

Original execution/carry IDs, canonical effects and received report IDs retain
their existing idempotence/revision rules. Decisions already made are not
rewritten. The package folds delivered canonical deltas once; it does not infer
new funding/reward/borrow terms from a corrected fill. Separately supplied terms,
entitlements, corrections and payments remain explicit carry/product events.
When a resource revision invalidates an earlier allocation, further allocation
fails closed. Automatic historical dependency restatement is not advertised.

## Completion And Views

Original primary quantity, hedging/risk and financial lifecycle completion are
different fields. Resource-leg request ceilings become actual allocated demand;
they do not revise the original primary target. Atomic units preserve parent
remaining quantity. Outstanding reservations, locks, debt/interest, receivables,
payables and declared unswept currencies prevent lifecycle completion.
Account balance views repeated for several packages must not be summed as wallets.
Typed readonly buffers are canonical cold report/chart inputs; rendering and
installed/public-release qualification belong to later approved phases.
