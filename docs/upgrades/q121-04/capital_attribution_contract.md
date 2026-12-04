# Q121-04 Capital And Attribution Contract

Status: `QUALIFIED_FINANCIAL_FOUNDATION`. No APF, return-service, shared-package
or release capability is certified here. Executed controls are bound separately
in the [phase report](phase-report.md) and [coverage matrix](acceptance_coverage_matrix.json).
Unbound numerical examples remain expected contracts, not measured results.

## Authority And Scope

Q121-04-W05 owns deposits, withdrawals, explicit transfers/capital allocations,
opening-state/basis facts and account-to-attribution reconciliation. W01/W02/W04/W06
provide the same Rust account postings, qualified valuation, replay and canonical
outputs as the [exposure contract](actual_projected_exposure_contract.md). No
second Python cash ledger, external NAV surrogate or reporting-only PnL adjustment
may create account economics.

This contract binds guide Chapters 7/8/17/27.3, 30.2-30.4, 31.2 and 37-43, with
26.3/26.10 supplying the registered API flow/attribution meanings. All 37 assigned
requirements and their later owners are in the
[coverage matrix](acceptance_coverage_matrix.json). Q121-13 owns the qualified
canonical return/unit-NAV service; Q121-14 consumes it for APF contribution and
comparison. Required Q121-04 capital facts cannot be deferred to those services.

Physical scope identifies the account, venue/subaccount, collateral pool,
settlement currency and netting rules. A fund can aggregate several physical
accounts for reporting without making their cash/margin mutually spendable.
A virtual sleeve/book is an attribution scope, not another independently funded
copy of physical capital.

The current adapter exports physical-account facts only. It accepts no sleeve
ownership map and invents no allocated sleeve NAV. The attribution rules below
define the downstream handoff when ownership is supplied; they are not a claim
that an allocation engine, flow-normalized return API or shared-package facade
has been implemented in Q121-04.

## Capital Event Record

Every capital event must carry the following semantic fields, bound to actual
typed implementation fields before route acceptance:

- Operation/flow/source IDs and revisions, causation/correlation and linked
  transfer/allocation IDs; original/corrected vintage and idempotency identity.
- Physical source/destination and reporting scope IDs; capital source and
  attribution-book/intent/order/task/package/fill lineage where available.
- Operation kind, native asset/currency, signed actual quantity, units and
  source/destination availability state. Requested and actual amounts are distinct.
- Economic/effective, available/received and settlement times, ordering/frontier,
  definition/profile versions, and any fees as separate native-currency postings.
- Qualified pre/post-flow valuation references, reporting currency/FX source
  revisions, flow classification for each scope, missing/stale status and watermark.

Amounts crossing a reporting boundary are valued once using the same event
valuation convention as account equity. An unavailable price/FX or unknown flow
history is explicit; no peg, zero flow or deposit inferred from an equity jump.
Fees and FX changes in existing holdings are investment economics, not investor
contributions. Currency conversion is a real operation, not a reporting-FX side
effect.

## Classification By Boundary

Positive F means capital enters the scope; negative F means it leaves.

| Event | Physical account treatment | Fund/sleeve performance treatment |
|---|---|---|
| Investor deposit/withdrawal | Actual asset posting at availability/finality | External to each crossed measurement boundary; not alpha PnL. |
| Transfer between included physical accounts | Source, in-transit claim and destination linked; count value once | Internal at aggregate fund; external to an individual account where boundary is crossed. |
| PM allocation/recall to a virtual sleeve | Attribution/capital ownership changes, not duplicate custody cash | External to sleeve capital path; internal at fund scope. |
| Borrow/repay principal | Asset and debt both change in native currency | Financing, not an external contribution or profit. |
| Interest/funding/yield/fee | Recognize actual income/expense once | Investment economics, not external investor flow. |
| Already-marked claim payment | Claim decreases, owned asset increases | No second income; availability may change. |
| Receipt conversion/rebase | Product-specific economic transformation | Not automatically a deposit or extra cash reward. |
| Mark/FX change without fills | Revalue actual inventory/debt/claims/positions | Investment PnL can be nonzero with no trading (ADJ-01). |

A virtual allocation without custody movement is not also a physical transfer.
When both occur, linked records distinguish the two effects without duplicating
capital. Transfer request/lock/in-transit/credit facts are Q121-04 posting inputs;
Q121-05 qualifies their calendars, partial/failure/finality lifecycle. Q121-04
must already prohibit spending the same transfer in both partitions.

## Physical Equity And Reconciliation

For one defined reporting scope, currency, valuation contract and interval:

```text
net_investment_pnl = closing_physical_equity - opening_physical_equity
                     - sum(external_flows_at_event_value)

closing_equity - opening_equity
  = sum(attributed_sleeve_financial_pnl)
    + unallocated_financial_pnl
    + sum(scope_external_flows)
```

The flow identity is a monetary reconciliation, not itself a percentage return
or TWR formula. Financial PnL components include consistent changes in realized/
unrealized value, carry/accrual, fees, interest, yield and FX. Settlement and basis
reset can move realized/unrealized categories without adding profit. Counters
already embedded in wallet or claims must not be added back to equity.

Keep two distinct tables: financial components that reconcile the ledger, and
economic-risk explanations such as theta, basis, gamma, spread/impact, legging
and opportunity cost. Explanations have models/residuals; they are not extra
cash credits/debits (T63). A reported reconciliation difference is visible with
units, magnitude and first divergent event. It cannot be relabeled as rounding
or attributed profit to force closure.

## Attribution And Opening State

Use the source chain `intent -> order/task/package -> execution/revision ->
virtual book/sleeve -> capital source`. One physical execution may be split by
an explicit deterministic allocation rule; assigned native quantities and fees
must sum back to that execution exactly under its rounding contract. Parent and
child lineage do not create two economic copies. Internal crossing/netting,
financing and shared-fee policies need their own version and source inputs;
allocated economic capital is not gross notional, margin or a guessed NAV weight.

Cost-basis convention and settlement-basis convention are separate identifiers.
A reversal realizes only the closing portion and opens residual signed quantity
at the declared new basis. Imported opening positions include quantity, basis,
owned/locked/reserved assets, principal/accrual, claims and valuation/FX references.
They are initial state, not fabricated first-period gains or synthetic fills.

Choose `START_FLAT_BY_DESIGN`, `RESTORE_CERTIFIED_SNAPSHOT` or `REPLAY_PREFIX`
explicitly. A snapshot is only certified by its actual supported state contract,
not by this document. Chunk/fold boundaries neither erase debt/claims nor repeat
opening capital. Restoring account balances alone does not certify continuation
of strategy, orders, metrics or later package state.

If execution-to-sleeve ownership or capital history is absent, return the physical
account result and an explicit `UNATTRIBUTED_RESIDUAL`/account-only attribution
status. Preserve partial known attribution and the unexplained remainder. Do not
divide aggregate PnL by guessed weights to invent sleeve NAV, and do not sum
independently simulated full-capital curves as a shared account.

Corrections retain the original decision/vintage and append source-authorized
reversals/replacements with execution, flow, attribution and dependent-event
references (ADJ-05). Independently sourced downstream financial facts retain
their own revisions; derived facts require an approved dependency treatment.
Both as-observed and restated reconciliations must identify their knowledge
cutoff. Return caches and charts cannot silently mix the two vintages.

## Performance Basis Handoff

ADJ-02 requires physical equity/capital/liquidity and flow-normalized performance
to remain separately named. Q121-04 exports account valuations at explicit request boundaries and classified flows
and capital lineage; Q121-13 must qualify an explicit versioned analytical
unit-NAV or flow-aware return contract. No analytical unit ledger changes custody,
buying power or recorded fills. Existing `ReportingContractV1` support for
`cashflows=none` is not silently widened by this contract.

For a positive eligible valuation path, the independent handoff oracle is:

```text
end-period flow:    r = (E_end - F_end) / E_start - 1
begin-period flow:  r = E_end / (E_start + F_begin) - 1
at each mid-flow:   V_after = V_before + F
exact period gross = product(pre_flow_value / previous_post_flow_value),
                     including the terminal valuation segment
```

An equivalent qualified unitization issues/redeems units at pre-flow unit NAV;
the capital flow itself does not change unit NAV. Exact TWR requires all needed
boundary valuations and timing. Modified Dietz is separately labeled approximate
with its weighted-flow denominator and validity checks; it is never silently
substituted for exact TWR. `PnL / lagged allocated economic capital` is a distinct
basis, not self-financing account TWR. Unknown flow history blocks exact-return
claims while leaving valid account facts available.

Total return/CAGR/drawdown and simple/log exports must use one qualified
performance path and segment policy. Corrected returns and unadjusted physical
equity cannot be labeled one certified flow-adjusted report. No alpha score,
PortfolioScore, optimizer schedule or old metric carrier is changed here.

## Planned Numerical Witnesses

These require per-event native postings and pre/post-flow valuations, not just
final equity. All prices/FX are constant unless explicitly moved; fees are zero
unless stated. Return values are handoff oracles, not implemented APF receipts.

| Case | Expected facts and separately qualified performance |
|---|---|
| Deposit only: 100 -> deposit 100 -> 200 | Physical delta +100, external F +100, investment PnL 0; valid flow-normalized return 0. |
| End flow: 100 -> market gain to 110 -> deposit 50 -> 160 | Monetary PnL 10; end-flow return 10%, not raw-equity return 60%. |
| Begin flow: 100 -> deposit 50 -> market gain to 165 | Monetary PnL 15; begin-flow return 10%, not 15%. |
| Mid flow: 100 -> 110 -> deposit 50 -> 160 -> 176 | Monetary PnL 26; exact chained return 1.1 * 1.1 - 1 = 21%. |
| Mid withdrawal: 100 -> 110 -> withdraw 20 -> 90 -> 99 | F -20, monetary PnL 19; exact chained return 21%. |
| Borrow 40 BASE, FX 1, opening NAV 100 | Asset +40, debt +40, closing NAV 100, external capital F 0, investment PnL 0; principal is not alpha. |
| Internal transfer 30: A 100, B 0 | A 70 plus in-transit claim 30, then A 70/B 30; aggregate value 100, aggregate F 0/PnL 0; A/B boundary flows retain common linkage. |
| Fund allocates 30 from unallocated 100 to a sleeve | Physical equity 100; allocated capital 30/unallocated capital 70; fund external F 0, sleeve capital F +30; no new custody cash. |
| Shared opening equity 100, attributed gains +4 and -1 | Closing 103; attributed PnL 3, residual 0. Unknown attribution instead reports account PnL 3 plus residual 3, not two invented sleeve curves. |
| Linear reversal: wallet 1000, long 2 at basis 100, current mark 110; actual sell 3 at 110 | Before: UPL 20/equity 1020. Close 2 realizes 20, open short 1 at basis 110; after: wallet 1020/UPL 0/equity 1020, with no full-notional cash exchange or duplicate gain. |
| Marked reward claim 5 paid in the same asset | Claim -5, asset +5; PnL and external flow at payment 0 at constant mark. |
| No fill; owned 1 BASE, mark 100 -> 110 | PnL +10/F 0. Supplied interest/fees can instead reduce NAV without a fill. |
| Opening equity 100 -> 0, or 100 -> -20, no flows | Monetary loss -100 or -120 preserved; ordinary loss/drawdown can reach 100% or 120%; undefined log/CAGR has null plus reason, no epsilon clipping. |

Recapitalization after nonpositive equity starts an explicitly identified
performance segment. Financial failure, return validity and account lifecycle
status are distinct; no losing observation is dropped to improve diagnostics
(ADJ-07). Numerical/export status names must bind to actual versioned carriers
before API acceptance, without changing old WFO metric bounds silently.

## Evidence And Owners

Planned oracles cover T16/T63/T67, API-09/10/11/12/13/27, and their posting/exposure
dependencies. Each event compares native quantities, debt/claims, basis, fees,
equity, external flows, attribution plus residual and validity. Decimal/exact
quantities and identity/order/status checks are distinct from unit-specific
floating valuation tolerances; the implementation owner must pin numerical
policy and oracle artifacts before execution, not enlarge tolerances after failure.

Score/compact/audit retain equal financial computation and safety status.
Canonical financial tables can feed plots without another calculator; physical
equity, flows, PnL components, debt/claims and attribution residual are distinct
series. Missing/stale intervals and nonpositive values remain visible. Qualified
unit-NAV plotting waits for the Q121-13 adapter; rendering closes in Q121-15/16.

Q121-04 is responsible for actual capital postings, classifications, boundary
values and reconciliation now. Q121-05/06 add scheduled lifecycle/product laws;
Q121-07/08/11/12 qualify risk, order, package and family interactions. Q121-13/14
close canonical returns and APF consumers; Q121-15/16 close all-route/report/
installed-package evidence. No later owner is a blanket limitation on required
Q121-04 accounting, and no planned numerical example is a full-chain PASS.
