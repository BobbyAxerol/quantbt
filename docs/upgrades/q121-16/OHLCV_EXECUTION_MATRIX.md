# Current OHLCV execution and reporting matrix

## Native paid futures expiry correction /148

The recorded V6 native profile retains paid linear futures claim authority for authorized corrections after compatible detached handoffs.
[Report](NATIVE_PAID_EXPIRY_CORRECTION_REPORT.md) and [result](native_paid_expiry_correction_result.json).

## Native futures expiry correction /147

The recorded V6 native profile retains the terminal cumulative order and correction journals for open futures expiry claims that can receive late authorized revisions.
[Report](NATIVE_EXPIRY_CORRECTION_REPORT.md) and [result](native_expiry_correction_result.json).

## Native futures expiry boundaries /146

The recorded V6 native profile can hand off state before a delayed expiry booking and preserve original client knowledge after the booking.
[Report](NATIVE_EXPIRY_BOUNDARY_REPORT.md) and [result](native_expiry_boundary_result.json).

## Native live futures lifecycle /145

The recorded V6 native profile preserves the declared product fixing and live order book through a detached futures expiry and settlement.
[Report](NATIVE_LIVE_PRODUCT_REPORT.md) and [result](native_live_product_result.json).

## Native historical funding /144

The recorded V6 profile can measure funding at a historical economic timestamp before receipt. The sealed history keeps original inventory and corrections while the matcher retains its original clock.
[Report](NATIVE_HISTORICAL_FUNDING_REPORT.md) and [result](native_historical_funding_result.json).

## Native funding handoff /143

The tested recorded V6 profile keeps entitlement ownership, native payment revisions, actual funding receipts and separately timed foreign FX through a detached owner cutoff.
[Report](NATIVE_FUNDING_HANDOFF_REPORT.md) and [result](native_funding_handoff_result.json).

## Native predeclared atomic corrections /142

The audited V6 recorded stream retains one atomic correction dispatch with all physical owners and the linked future claim authorizations. The tested futures route preserves funding and FX costs.
[Report](NATIVE_PREDECLARED_ATOMIC_CORRECTIONS_REPORT.md) and [result](native_predeclared_atomic_corrections_result.json).

## Native predeclared report lineage /141

The audited V6 recorded stream preserves individual predeclared cumulative and incremental reports as well as single corrections and restatements through the covered detached and cold boundaries.
[Report](NATIVE_PREDECLARED_REPORT_LINEAGE_REPORT.md) and [result](native_predeclared_report_lineage_result.json).

## Native predeclared market and recorded inputs /140

The tested V6 modeled quote and original incremental recorded-fill schedules preserve exchange dispatch and client receipt clocks through detached owner changes under both margin laws.
[Report](NATIVE_PREDECLARED_MARKET_REPORTS_REPORT.md) and [result](native_predeclared_market_reports_result.json).

## Native predeclared submission handoff /139

The modeled and recorded V6 routes cover the tested predeclared client-command schedules, including place, amend, cancel and authored modeled answers.
[Report](NATIVE_PREDECLARED_SUBMISSIONS_REPORT.md) and [result](native_predeclared_submissions_result.json).

## Native pending arrival handoff /138

The existing modeled and recorded Rust V6 routes now cover the tested pre-arrival submitted states. The modeled controls preserve scarce quote priority and GTD expiry.
[Report](NATIVE_PENDING_ARRIVAL_HANDOFF_REPORT.md) and [result](native_pending_arrival_handoff_result.json).

## Modeled placement handoff /137

The opt-in modeled Rust V6 route now carries a dispatched native placement with a pending declared response. IOC partial, atomic FOK, withdrawn quote and explicit rejection have isolated and cross-margin controls.
[Report](MODELED_PLACEMENT_HANDOFF_REPORT.md) and [result](modeled_placement_handoff_result.json).

## Modeled working order handoff /136

The opt-in modeled Rust V6 route carries working orders on the ordinary opportunity matcher, with sealed balances, reserves and received reports.
[Report](MODELED_WORKING_HANDOFF_REPORT.md) and [result](modeled_working_handoff_result.json).

## Modeled terminal receipt handoff /135

The modeled Rust V6 physical-action profile adds sealed terminal receipt-only owner handoff. Owned working orders still use their original full-state checkpoints.
[Report](MODELED_TERMINAL_HANDOFF_REPORT.md) and [result](modeled_terminal_handoff_result.json).

## Modeled action FX conversion /134

Event-driven Rust V6 modeled linear physical actions can settle foreign cash through a native spot book. Receipt-aware outcomes use actual conversion cash and retain observed fee and funding basis.
[Report](MODELED_ACTION_FX_CONVERSION_REPORT.md) and [result](modeled_action_fx_conversion_result.json).

## Modeled physical action receipts /133

Event-driven Rust V6 modeled linear physical actions have receipt-aware, owner-scoped outcome metrics. The FX basis uses original native clocks, and completion also requires settlement of foreign balances.
[Report](MODELED_PHYSICAL_ACTION_RECEIPTS_REPORT.md) and [result](modeled_physical_action_receipts_result.json).

## Modeled amendment acknowledgements /132

Event-driven Rust V6 modeled orders qualify explicit placement, cancel and amend response clocks. The amendment uses the named requested revision and the committed fills and reserve at effect.
[Report](MODELED_AMEND_BUSINESS_ACK_REPORT.md) and [result](modeled_amend_business_ack_result.json).

## Native maintenance business acknowledgements /131

Event-driven Rust V6 modeled maintenance IOC qualifies a bounded declared place response on an owned linear position. Effect uses the current native risk and receipt follows the declared client clock.
[Report](MAINTENANCE_BUSINESS_ACK_REPORT.md) and [result](maintenance_business_ack_result.json).

## Modeled business response stream frontier /130

Event-driven Rust V6 modeled static orders qualify declared delayed IOC, FOK and cancel responses with a bounded sealed root plan. Physical and client receipt clocks retain separate frontiers in both funded margin profiles.
[Report](BUSINESS_RESPONSE_STREAM_FRONTIER_REPORT.md) and [result](business_response_stream_frontier_result.json).

## Imported direct expiry claim corrections /129

The event-driven Rust V6 recorded profile covers direct fill correction and modeled linear expiry together. Original payments stay booked and the exchange and client views retain their own balance and claim frontiers.
[Report](IMPORTED_DIRECT_CLAIM_CORRECTIONS_REPORT.md) and [result](imported_direct_claim_corrections_result.json).

## Imported direct position corrections /128

The event-driven Rust V6 recorded profile covers direct linear position corrections and pending correction effects across a sealed owner change. Reported PnL, fees and funding use the original native journal and actual receive clocks.
[Report](IMPORTED_DIRECT_CORRECTIONS_REPORT.md) and [result](imported_direct_corrections_result.json).

## Imported direct position receipts /127

The event-driven Rust V6 recorded profile covers delayed position-fill feedback across a sealed owner change, including the pending opening and exit controls. The source is the original audited financial operation, position posting and receive clock. The OHLC/OLHC columns still describe declared simulated paths.
[Report](IMPORTED_POSITION_RECEIPTS_REPORT.md) and [result](imported_position_receipts_result.json).

## Imported cumulative order handoff /126

The event-driven Rust V6 recorded profile qualifies sealed linear cumulative reduction, correction and received reports across a working-order cut. The two margin controls match continuous accounting. Core and native artifact hashes are joined in the result.
[Report](IMPORTED_CUMULATIVE_ORDER_HANDOFF_REPORT.md) and [result](imported_cumulative_order_handoff_result.json).

## Imported settlement dispatch order /125

The recorded V6 event route qualifies same-time correction then payment under isolated and pooled cross. The native clock governs the tie and the restored outcome keeps actual receipt timing. OHLC/OLHC remain declared simulation paths.
[Report](IMPORTED_SETTLEMENT_DISPATCH_ORDER_REPORT.md) and [result](imported_settlement_dispatch_order_result.json).

## Detached completed expiry correction /124

The recorded event route carries terminal order history and a settled linear expiry through an authorized historical correction. Both margin profiles compare signed claim balances and actual receipt timing. OHLC/OLHC path assumptions remain declared.
[Report](IMPORTED_COMPLETED_CORRECTION_REPORT.md) and [result](imported_completed_correction_result.json).

## Detached modeled fill correction /123

The recorded event route can restate a sealed pre-expiry fill after a
working-order detachment, using the same native account and claim rules.
Both margin profiles compare the cash, FX, fees, funding and action outcomes
against uninterrupted recorded execution. The evidence covers recorded
order facts and leaves OHLC/OLHC simulation assumptions as declared.
[Report](IMPORTED_MODELED_CORRECTION_REPORT.md) and [result](imported_modeled_correction_result.json).

## Imported working order handoff /122

Rust `recorded_orders` with V6 physical-account outcomes carries bounded
working reduce-only lot orders and their native reservations through
`financial_imported_working_orders_v1`. The isolated and pooled cross
controls compare actual callbacks and fills across detached owners. The
order inputs are recorded reports and the OHLC/OLHC paths stay declared.
[Report](IMPORTED_WORKING_ORDER_HANDOFF_REPORT.md) and [result](imported_working_order_handoff_result.json).

## Imported terminal order receipts /121

Rust `recorded_orders` with V6 physical-account outcomes supports detached
delivery of sealed terminal order reports through
`financial_imported_terminal_order_receipts_v1`. The controls retain delayed
fill and cancel knowledge, isolated and pooled cross, and mixed order,
funding or product feedback. See the /122 row for sealed working-order continuation.
[Report](IMPORTED_TERMINAL_ORDER_RECEIPTS_REPORT.md) and [result](imported_terminal_order_receipts_result.json).

## Imported funding and transfer receipts /120

Rust `recorded_orders` with V6 physical-account outcomes supports detached
delivery of audited booked funding and transfer receipts through
`financial_imported_cash_receipts_v1`. Controls include corrected funding,
fee-only funding, funding offset by its fee, transfer initiation, partial
settlement and return, and coexistence with product receipts across
detached owners and restore.
[Report](IMPORTED_CASH_RECEIPTS_REPORT.md) and [result](imported_cash_receipts_result.json).

## Imported pending product payment receipts /119

Rust `recorded_orders` with V6 physical-account outcomes supports detached
delivery of audited pending product payment receipts through
`financial_imported_product_receipts_v1`. Named controls cover fee-bearing
payments, delayed client knowledge, multi-hop continuation and restore.
[Report](IMPORTED_PRODUCT_RECEIPTS_REPORT.md) and [result](imported_product_receipts_result.json).

## Imported pending product claim settlement /118

Rust `recorded_orders` with V6 physical-account outcomes accepts an
audited detached successor for an unpaid closed linear expiry claim.
This uses `financial_imported_product_claims_v1`, original native FX and
actual payments and receipts under isolated and pooled cross.
[Report](IMPORTED_PRODUCT_CLAIM_SETTLEMENT_REPORT.md) and [result](imported_product_claim_settlement_result.json).

## Recorded correction with foreign claims and imported cash /117

Rust `recorded_orders` with V6 physical-account outcomes has literal
controls for two settlement-currency signs, recorded conversion prices,
isolated and pooled cross, and actual action receipts. A detached successor
uses sealed history after prior receipts complete and restores its own stream.
[Report](PRODUCT_CLAIM_CORRECTION_FX_REPORT.md) and [result](product_claim_correction_fx_result.json).

## Recorded product claim correction batches /116

The Rust recorded-orders route admits separate product authorizations
on members of one recorded correction batch. Native order quantities and
dependent claims commit together, while observed funding and actual
payments retain their original evidence. Client receipts still gate V6 closure.
[Report](PRODUCT_CLAIM_CORRECTION_BATCH_REPORT.md) and [result](product_claim_correction_batch_result.json).

## Recorded linear product expiry and order retirement /115

The Rust recorded-orders route accepts `expiry_retire_orders_v1` under
recorded gross linear risk. It publishes separate account and order receipts
for a single native expiry and release transaction. A verified historical
correction preserves the terminal remainder and revised outcome.
[Report](PRODUCT_ORDER_EXPIRY_RETIREMENT_REPORT.md) and [result](product_order_expiry_retirement_result.json).

## Recorded correction batches across orders /114

The Rust recorded-orders route admits a multi-order cumulative correction
event with separate quantity frontiers and client receipts. The native
journal commits cash and replaced reservations together. V6 results retain
separate physical-owner evidence in isolated and pooled cross.
[Report](RECORDED_CORRECTION_BATCH_REPORT.md) and [result](recorded_correction_batch_result.json).

## Single corrections to working spot reductions /113

The Rust recorded-orders route supports ordinary single corrections of a
working spot reduce-only sell. Base fees, debts, lot grid and competing
orders constrain the revised hold. The controls cover incremental,
cumulative and witnessed older cumulative corrections and their receipts.
[Report](RECORDED_SINGLE_SPOT_REDUCTION_REPORT.md) and [result](recorded_single_spot_reduction_result.json).

## Owned spot reduction correction groups /112

The Rust recorded-orders route supports grouped corrections on an
admitted working spot reduce-only sell. The revised reserve checks the
order's own hold, free settled base, liabilities and maker/taker fees.
The original group receipt and final actual fill are verified on restore.
[Report](RECORDED_SPOT_REDUCTION_GROUP_REPORT.md) and [result](recorded_spot_reduction_group_result.json).

## Recorded correction groups /111

The Rust recorded-orders route supports one typed cumulative correction
group with several actual monetary roots. The final order and reserve
commit together. A single receipt binds all member roots and preserves
the source clocks for the V6 outcome on isolated and pooled cross.
[Report](RECORDED_CORRECTION_GROUP_REPORT.md) and [result](recorded_correction_group_result.json).

## Recorded cumulative restatement /109

The Rust recorded-orders route supports an explicit historical quantity
restatement for one actual fill. It joins the remaining fill amounts,
the native account and the real received clock. The audited V6 profile
checks both isolated and pooled cross physical owners.
[Report](RECORDED_CUMULATIVE_RESTATEMENT_REPORT.md) and [result](recorded_cumulative_restatement_result.json).

## Recorded cumulative working correction /108

The native recorded-orders route updates actual fill quantity, fees and
working-order reserves for the admitted spot and linear reduction profiles.
A cumulative confirmation keeps its receipt clock. The V6 action profile
uses the received clock and its original monetary execution authority
under isolated and pooled cross.
[Report](RECORDED_CUMULATIVE_WORKING_CORRECTION_REPORT.md) and [result](recorded_cumulative_working_correction_result.json).

## Recorded cumulative confirmation /107

The native recorded-orders profile retains a zero-delta confirmation of
an already filled total. The explicit terminal correction path uses the
actual execution lineage and supports the admitted durable prefixes.
[Report](RECORDED_CUMULATIVE_CONFIRMATION_REPORT.md) and [result](recorded_cumulative_confirmation_result.json).

## Native immediate match ownership /106

Modeled IOC/FOK admission, execution and client receipt follow their
own causal events. The actual maintenance controls reconcile one
partial fill and the later hedge-side result under isolated and
pooled cross. The profiles retain their declared synthetic market path.
[Report](NATIVE_IMMEDIATE_MATCH_OWNERSHIP_REPORT.md) and [result](native_immediate_match_ownership_result.json).

## Native outcome scope cash boundary /105

For admitted native history profiles, the report at an inclusive import
frontier now uses cash before the timestamp. The successor opens with its
own committed cash and the outcome interval includes its eligible closes.
[Report](OUTCOME_SCOPE_CASH_BOUNDARY_REPORT.md) and [result](outcome_scope_cash_boundary_result.json).

## Shared signed outcome accounting /104

Python and Numba closed-trade and closed-action reporting preserve the
remainder of mixed signed outcomes, costs and recorded action adjustments.
The native audited fill-replay test checks both a full report and a
carry-in interval against native cash. The existing fill and scope
authority of each OHLCV profile continues to govern its available outcomes.
[Report](SIGNED_OUTCOME_ACCOUNTING_REPORT.md) and [result](signed_outcome_accounting_result.json).

## Native modeled opportunity eligibility /103

The native event-driven orders profile checks the remaining quote FOK
budget at its eligible price before committing a fill. Post-only admission
and matching use the exchange availability clock across the signed timestamp
range. An ordinary IOC can still fill the actual available partial lots.
[Report](NATIVE_MODELED_OPPORTUNITY_ELIGIBILITY_REPORT.md) and [result](native_modeled_opportunity_eligibility_result.json).

## Native modeled reserve price grid /102

The event-driven native orders audit profile uses the active trading grid
for modeled admission and cash reserves. IOC partials retain their actual
prices and fees under isolated and pooled cross. The declared direct risk
frame and the opt-in committed stream report expose their respective FX basis.
[Report](NATIVE_MODELED_PRICE_GRID_RESERVE_REPORT.md) and [result](native_modeled_price_grid_reserve_result.json).

## Imported native V6 funding discharge /101

The explicit recorded-orders audit profile preserves native checkpoint
identity and reads zero-booking funding dispatches in the predecessor's
clock. Account effects from monetary funding or a fee still use their native
client receipt. Both margin laws pass the named two-owner controls.
[Report](IMPORTED_V6_FUNDING_DISCHARGE_REPORT.md) and [result](imported_v6_funding_discharge_result.json).

## Native V6 rounded-zero funding completion /100

The explicit native recorded-orders audit profile requires an original
monetary exit receipt plus completion of the action's other obligations.
A rounded-zero funding payment supplies its native exchange dispatch as
discharge evidence. A monetary funding payment uses its actual client
receipt. The cases exercise isolated and pooled cross.
[Report](NATIVE_V6_FUNDING_COMPLETION_REPORT.md) and [result](native_v6_funding_completion_result.json).

## Imported native V6 transfer FX fees /99

The audited disjoint physical actions accept native transfer fees on
initiation, settlement and return. The actual fee posting belongs to the
sender. Historical FX and the shared receipt remain authoritative.
[Report](IMPORTED_V6_TRANSFER_FX_FEES_REPORT.md) and [result](imported_transfer_fx_fees_result.json).

## Imported native V6 transfer receipts /98

Audited native V6 supports fee-free transfer initiation, partial settlement
and return across disjoint physical action scopes. The successor supplies
the exact opening claim and original prefix. Both actions wait for the
shared client receipt, including when the native claim has already cleared.
[Report](IMPORTED_V6_TRANSFER_RECEIPTS_REPORT.md) and [result](imported_action_transfer_receipts_result.json).

## Imported native V6 FX fixing lineage /97

Imported native V6 fee and scoped cash reporting preserves the actual quote
event when the quote came from a sealed predecessor. The quote segment
identifies its native dispatch clock, including when one owner had no FX
update. Current fees use local observations once those become eligible.
[Report](IMPORTED_V6_FX_FIXING_LINEAGE_REPORT.md) and [result](imported_fx_fixing_lineage_result.json).

## Native V6 direct position exit receipts /96

The audited native recorded-orders profile includes direct position reductions
that have matching original position postings and delivered account receipts.
Flat inventory before receipt remains an open action for closed PnL and
win-rate reporting. The named controls cover isolated and pooled cross.
[Report](DIRECT_POSITION_ACTION_RECEIPT_REPORT.md) and [result](direct_position_action_receipt_result.json).

## Native depth definition epoch /95

Tick and price-band activation invalidates the affected native execution book until an explicit new epoch reset. Source prices are checked before admission, and restore compares the known reset to historical fill causes. Alias-only changes retain depth authority.
[Report](DEPTH_DEFINITION_EPOCH_REPORT.md) and [result](depth_definition_epoch_result.json).

## Native depth quote FOK residual /94

Native depth quote FOK requires genuine unspendable dust at all eligible prices. An affordable residual caused by depth or the lot cap prevents any fill, fee or depletion. Static historical checkpoints with a provably affordable residual are rejected.
[Report](DEPTH_QUOTE_FOK_RESIDUAL_REPORT.md) and [result](depth_quote_fok_residual_result.json).

## Native modeled immediate match frontier /93

Modeled native IOC and FOK resolve against the latest eligible opportunity at their arrival match. A withdrawn price releases the order and its reserve before later liquidity. Earlier leaked orders and late fills are rejected on restore. Isolated and pooled cross preserve their own funded hedge books.
[Report](MODELED_IMMEDIATE_MATCH_FRONTIER_REPORT.md) and [result](modeled_immediate_match_frontier_result.json).

## Native recorded filled-terminal frontier /92

Native recorded orders require proven economic priority for a new same-time fill after an order is filled. Restore rejects a previously booked uncertified tie after a bust. A known earlier fill and the authorized correction keep their actual accounting.
[Report](RECORDED_FILLED_TERMINAL_FRONTIER_REPORT.md) and [result](recorded_filled_terminal_frontier_result.json).

## Owned recorded amendment receipts /91

Recorded V6 outcomes accept owned linear reduce-only lot amendments. Native acceptance, actual money and independent client receipts determine completion after partial fills and fresh restore under isolated and pooled cross gross margin.
[Report](OWNED_RECORDED_AMENDMENT_RECEIPTS_REPORT.md) and [result](owned_recorded_amendment_receipts_result.json).

## Native recorded execution revision frontier /90

The audited native recorded-order route verifies a same-timestamp execution against its accepted revision before booking money or restoring committed history. Isolated and pooled cross cases cover delayed, native-ordered and previously booked reports.
[Report](RECORDED_REVISION_FRONTIER_REPORT.md) and [result](recorded_revision_frontier_result.json).

## Imported V6 invalidated FX continuity /88

An imported V6 stream carries an invalidated FX source with the quote absent. Isolated and pooled cross controls cover valid recovery and durable checkpoint restore. Reporting before recovery stays unavailable when it needs that quote.
[Report](IMPORTED_V6_INVALIDATED_FX_CONTINUITY_REPORT.md) and [result](imported_v6_invalidated_fx_continuity_result.json).

## Imported V6 risk policy continuity /87

The imported V6 stream checks the predecessor’s actual risk and collateral policy before admission. Both isolated and pooled cross controls preserve the sealed profile and read compatible historical checkpoints. General cross-owner risk policy changes remain open.
[Report](IMPORTED_V6_RISK_POLICY_CONTINUITY_REPORT.md) and [result](imported_v6_risk_policy_continuity_result.json).

## Imported V6 opening frontier /86

The imported V6 native stream checks the predecessor’s inclusive closing timestamp before a money event can enter or restore the successor. Both margin laws retain next-timestamp execution and compatible historical checkpoints. Same-time detached phasing remains open.
[Report](IMPORTED_V6_OPENING_FRONTIER_REPORT.md) and [result](imported_v6_opening_frontier_result.json).

## Imported V6 FX source continuity /85

An imported V6 book retains the committed FX source and revision rule from the sealed predecessor. Both margin laws cover atomic conflict rejection, valid later observations and durable restore. General outcome, restore and native FX remain open.
[Report](IMPORTED_V6_FX_SOURCE_CONTINUITY_REPORT.md) and [result](imported_v6_fx_source_continuity_result.json).

## Imported V6 opening mark continuity /84

A detached V6 opening frame uses the predecessor’s actual committed instrument marks. Isolated and pooled cross controls cover rejection, durable restore and later mark updates. General outcome and margin remain open.
[Report](IMPORTED_V6_MARK_OPENING_CONTINUITY_REPORT.md) and [result](imported_v6_mark_opening_continuity_result.json).

## Imported V6 opening FX continuity /83

The sealed predecessor determines the initial FX quote, clocks, revision and age for an imported V6 stream. Isolated and pooled cross controls also exercised subsequent FX observations and cold restore. General FX authority and outcome restore remain open.
[Report](IMPORTED_V6_FX_OPENING_CONTINUITY_REPORT.md) and [result](imported_v6_fx_opening_continuity_result.json).

## Native imported product trading boundary /82

A recorded V6 stream checks the sealed predecessor’s product cutoff
before opening, appending or publishing a restored checkpoint. The
tested distinct live instrument retains original funding and receipts.
[Report](IMPORTED_V6_PRODUCT_PREFLIGHT_REPORT.md) and [result](imported_v6_product_preflight_result.json).

## Native recorded fill restatement after expiry /81

The recorded V6 route commits an authorized late fill, its outstanding
linear-expiry claim and the released order hold in one native journal.
Original payments and funding remain intact. Only observed cash and
client receipts close actions across the restored generations.
[Report](RECORDED_LATE_PRODUCT_RESTATEMENT_REPORT.md) and [result](recorded_late_product_restatement_result.json).

## ICT V13 limit and TP market readback /80

Replacement BTCUSDT spot and USDT-M data reproduce V3 pre-entry TP at
actual ICT V13 levels. V4/V5 observed-order controls retain the entry
and close only on an eligible later touch. OHLC/OLHC remain declared
paths and can give opposite results on one candle.
[Report](ICT_V13_MARKET_REPLAY_REPORT.md) and [result](ict_v13_market_replay_result.json).

## Native imported V6 foreign debt and causal FX /79

Audited imported V6 debt retains native currency balances and interest
fixings at their original causal FX clocks through durable restore.
The paid receipt gates closed PnL and win rate.
[Report](IMPORTED_V6_FOREIGN_DEBT_RESTORE_REPORT.md) and [result](imported_v6_foreign_debt_restore_result.json).

## Native imported V6 debt and durable close receipts /78

The audited V6 route matches reporting-currency principal and interest
to their original postings across sealed owner import and durable
restore. The client payment receipt gates closed PnL and win rate.
[Report](IMPORTED_V6_DEBT_RESTORE_REPORT.md) and [result](imported_v6_debt_restore_result.json).

## Current contract and successor authority

The current local core wheel, sdist, rebuilt wheel and exact native wheel are
pinned in the [installed result](native_paid_expiry_correction_result.json). The
sources in the last column identify the measured execution or readback for
that profile. Each original artifact keeps its recorded scope.

| Endpoint and profile | Matcher, cash owner and clock | Retention and outcome authority | Selection and measured evidence |
| --- | --- | --- | --- |
| `event_driven_chronological`, `ChronologicalOHLCV1` and `CloseIngressOHLCV1`, static linear perpetual | Python or qualified Rust session. Explicit V4 open or V5 close eligibility and declared OHLC/OLHC path. Existing session determines fills, funding and liquidation. | Audit supports committed net-position episodes. Score omits the fill roster. | The chronological factory defaults to Python and audit. Rust is explicit. [Installed execution](SIX_EXECUTION_FINAL_REPORT.md) |
| `native_event_lifecycle` and chronological strategy callback | Decisions use their declared input frontier. Rust source-window continuation retains local bar indices for execution and source timestamps for public fills and closeout. | Forced and continuing-capacity closeout have audit money, fill and restore evidence on both paths. Unretained facts leave outcomes unavailable. | Explicit chronological contract, verified window and closeout policy. [Source-window closeout](EXPLICIT_BAR_SOURCE_WINDOW_CLOSEOUT_REPORT.md), [current artifact controls](spot_liquid_owned_reduction_result.json) |
| `intrabar_bracket_chronological`, reference, Numba, Rust | Shared declared OHLC/OLHC market-entry path for the named profiles. Rust multi-TP uses actual entry size, native target quotas, residual and runner. | Named audit contracts provide automatic net episodes. Closed multi-TP actions require a retained ownership roster. Score, missing or truncated audit facts leave the population unavailable. | The chronological bracket factory defaults to Rust, audit and no terminal flatten. [Outcome accounting](OUTCOME_ACCOUNTING_COMPLETION_REPORT.md), [Rust multi-TP](INTRABAR_MULTI_TP_PUBLIC_REPORT.md) |
| `native_event_dca_grid`, explicit owned or cycle retirement profiles | Existing strategy/symbol netting owner. `cancel_pending_on_exit_v1` keeps the declared planned price. `actual_fill_vwap_v1` and `owned_actual_fill_v2` use the applicable actual-fill basis. Capacity and clock follow the chosen profile. | Audit keeps fills, fee, funding, owner lots and net episodes for the qualified controls. General async campaign/independent hedge authority stays OPEN. | Opt-in owned or cycle policy. [Installed execution](SIX_EXECUTION_FINAL_REPORT.md) |
| `portfolio`, `PortfolioConditionalV1` | Python or Rust chronological target owner. Close-observed targets use the next eligible V4 open or V5 close. Limits, TP/SL, fees and re-entry share the actual portfolio account. | Audit retains actual target resolutions and net episodes for the named profiles. | Explicit conditional long/short profile. [Portfolio audit](PORTFOLIO_CONDITIONAL_AUDIT_REPORT.md), [installed execution](SIX_EXECUTION_FINAL_REPORT.md) |
| `portfolio` ordinary allocation, `signal_notional`, legacy `pct_equity` | Existing distinct close-target/close-allocation owners and sizing rules. Ordinary portfolio target rebalance has no TP/limit matcher. | Retained allocation and account statistics follow the selected contract. No automatic closed trade or action roster is derived from equity. | Ordinary portfolio defaults to `native_portfolio`. [Original endpoint selection](#endpoint-and-model-selection) |
| `fill_replay` | Supplied fills, original currency/quantity definitions and declared funding phase drive accounting. | Audited V2 receipts can support net position episodes and scoped lifetime costs. | Explicit fill-replay input. [Executed outcomes](EXECUTED_OUTCOMES_REPORTING_REPORT.md) |
| Native-currency Rust event-driven orders, modeled and recorded | Native financial journal commits available cash, debt, fees, reserves and positions. Modeled quantity follows the declared opportunity/depth rules. Recorded prices bind the original accepted revision. | Audit retains original money and optional committed revised facts. Spot reduce-only accounts for debt, payable, actual available/funded base and the base fee, including on restore. | Existing orders endpoint with explicit backend/accounting profile. [Recorded order guard](RECORDED_ORDER_INTEGRITY_REPORT.md), [spot guard](SPOT_LIQUID_OWNED_REDUCTION_REPORT.md) |
| Native modeled V6 physical actions, static or durable stream | Rust audit commits linear fills and actual spot conversion under isolated or pooled cross margin. Exchange dispatch and client receipt remain separate clocks. | The scoped V6 plan reconciles per-owner cash, fees and funding. Cleared foreign balances and received fill receipts are required for completion. | Explicit modeled receipt capabilities and original FX observations. Ordinary working orders, pending dispatched placements and terminal receipts have scoped certificates. [Placement handoff](MODELED_PLACEMENT_HANDOFF_REPORT.md) Depth, queue and shared strategy/package composition remain OPEN. [Working handoff](MODELED_WORKING_HANDOFF_REPORT.md) [Handoff and cold restore](MODELED_TERMINAL_HANDOFF_REPORT.md) [Conversion and restore](MODELED_ACTION_FX_CONVERSION_REPORT.md) |
| Native recorded V6 physical actions, static or durable stream | Two independent physical books can use isolated or pooled cross gross. Stream root binds the audited predecessor and native receipt clock. Native admission and restore enforce imported product cutoffs. | Actual conversion and owned receipts determine verified scoped outcome, PnL, fees and win rate. Reporting-currency and tested foreign debt retain separate durable proofs. An authorized late recorded fill can restate a tested expiry claim after partial payment. General ownership, settlement and debt compositions remain OPEN. | Explicit V6 plan and original predecessor/FX evidence. [Native paid futures expiry correction /148](NATIVE_PAID_EXPIRY_CORRECTION_REPORT.md), [Native futures expiry correction /147](NATIVE_EXPIRY_CORRECTION_REPORT.md), [Native futures expiry boundaries /146](NATIVE_EXPIRY_BOUNDARY_REPORT.md), [Native live futures lifecycle /145](NATIVE_LIVE_PRODUCT_REPORT.md), [Native historical funding /144](NATIVE_HISTORICAL_FUNDING_REPORT.md), [Native funding handoff /143](NATIVE_FUNDING_HANDOFF_REPORT.md), [Native predeclared atomic corrections /142](NATIVE_PREDECLARED_ATOMIC_CORRECTIONS_REPORT.md), [Native predeclared report lineage /141](NATIVE_PREDECLARED_REPORT_LINEAGE_REPORT.md), [Durable import](IMPORTED_V6_ROOT_RESTORE_REPORT.md), [requirements](GENERAL_COMPLETION_REQUIREMENTS.md) |
| Static strategy margin comparison, `StrategyMarginPlanV1` | Same immutable input tape and matching policy. Each strategy has its own isolated account. The cross comparison uses a pooled NETTING account. | Actual per-fill, cash, fee, funding and closeout evidence on the named cases. Independent hedged positions in pooled collateral use the separate native gross profile. | Explicit `strategy_margin_plan`, with `mode='both'` as its default. [Comparison](STRATEGY_MARGIN_PAIR_REPORT.md), [native pooled gross](POOLED_CROSS_HEDGE_REPORT.md) |
| Nautilus owned stop | Explicit owned native quote/size profile using optional Nautilus. Candle vertices are modeled input. | Native fills, wallets and cancellation ACKs support the named controls. Arbitrary venue margin, partial capacity, async and FX remain OPEN. | Opt-in owned stop. [Source and limits](OWNED_NAUTILUS_SOURCE_REPORT.md), [installed execution](SIX_EXECUTION_FINAL_REPORT.md) |
| Frozen V2/V3 and static legacy DCA | Original next-close/next-open or whole-bar estimator. Same-bar TP can reuse pre-entry extrema. | Historical reproduction keeps original behavior and original recorded evidence. The older Rust case with missing boundary remains unverified. | Use an explicit V4/V5 migration for new chronological checks. [TP/limit audit](TP_LIMIT_MATCHER_AUDIT_REPORT.md), [migration](migration.md) |

### P0–P3 dispositions

| Gate | Reconciled saved authority | Remaining boundary |
| --- | --- | --- |
| P0 chronology, fee-inclusive entry and reducing exits | The declared paths have original opening/precedence controls, actual fill/fee/funding proofs, and current source-window closeout checks. [Chronology](EVENT_CHRONOLOGY_PUBLIC_RUST_REPORT.md), [current window](spot_liquid_owned_reduction_result.json) | Frozen legacy clocks and the old Rust missing-boundary case keep their evidence status. OHLC/OLHC are declared paths. |
| P1 actual-fill protection, partial TP and runner | Audit rows retain executed quantities, fees, actual sizing and eligible remainder for the named lifecycle controls. [Single/multi-TP](INTRABAR_MULTI_TP_PUBLIC_REPORT.md), [installed owned cycles](SIX_EXECUTION_FINAL_REPORT.md) | General native partial/async/hedge composition stays OPEN. |
| P2 venue, recorded lifecycle and account authority | Existing venue-attached, cancel/late-fill and Close-All controls retain their originals. Current accepted limits, spot funding and recorded restore have separate actual tests. [Attached](VENUE_ATTACHED_PUBLIC_REPORT.md), [lifecycle](RECORDED_LIFECYCLE_PUBLIC_REPORT.md), [spot funding](SPOT_LIQUID_OWNED_REDUCTION_REPORT.md) | General Binance/OKX venue calibration and arbitrary package/action joins are outside the named results. |
| P3 installed, scope and reporting | The current source/wheel/sdist joins and cold readback are in the machine result. Trade episodes and closed actions expose separate denominators, complete lifetime PnL and receipt-defined selection. [Native paid futures expiry correction /148 result](native_paid_expiry_correction_result.json), [Native futures expiry correction /147 result](native_expiry_correction_result.json), [Native futures expiry boundaries /146 result](native_expiry_boundary_result.json), [Native live futures lifecycle /145 result](native_live_product_result.json), [Native historical funding /144 result](native_historical_funding_result.json), [Native funding handoff result](native_funding_handoff_result.json), [Predeclared atomic corrections result](native_predeclared_atomic_corrections_result.json), [Predeclared report lineage result](native_predeclared_report_lineage_result.json), [Predeclared market and recorded inputs result](native_predeclared_market_reports_result.json), [Predeclared submissions result](native_predeclared_submissions_result.json), [Pending arrival result](native_pending_arrival_handoff_result.json), [Modeled placement result](modeled_placement_handoff_result.json), [Modeled working result](modeled_working_handoff_result.json), [Modeled FX result](modeled_action_fx_conversion_result.json), [recorded product result](imported_v6_product_preflight_result.json), [saved gate reconciliation](#p0p3-gate-reconciliation) | General outcome, restore and native execution stay OPEN. R05 remains numerically INCONCLUSIVE. CI and release await approval. |

### Closed outcome denominators

The closed-trade numerator counts winning net-position episodes. The
closed-action numerator counts winning completed owner lifetimes. Both divide
by their own closed population, including breakevens. PnL includes attributed
fees and funding. A pending order, open inventory or unsettled owner receipt
can keep an action open after an individual fill. Zero eligible closures leave
win rate undefined. The imported V6 full interval gives 1 win out of 2
completed actions. The 33–35 interval gives 0 wins out of 1 action and retains
that action's full earlier costs. [Outcome contract](../../outcome_accounting.md)

## Native imported V6 root and durable action restore /77

The audited recorded V6 stream binds its imported predecessor before
execution and preserves original FX and client receipts through durable
continuation under both isolated and pooled cross gross margin.
[Report](IMPORTED_V6_ROOT_RESTORE_REPORT.md) and [result](imported_v6_root_restore_result.json).

## Native spot liquid owned reduction and restore /76

Native spot reduce-only includes base principal, interest, payable and
positive base fees in its liquid inventory check. The audited restore
rejects prior books whose recorded reduction exceeded that capacity.
[Report](SPOT_LIQUID_OWNED_REDUCTION_REPORT.md) and [result](spot_liquid_owned_reduction_result.json).


## Native revised spot reduce-only funding and restore /75

Native corrections preserve the funding of linked spot reduce-only fills
using native balances and each order’s reserve in the revised book. Audited
restore checks the original and revised base postings before publication.
[Report](REVISED_SPOT_REDUCE_INTEGRITY_REPORT.md) and [result](revised_spot_reduce_integrity_result.json).


## Native recorded spot reduce-only funding and restore /74

Native recorded spot reduce-only execution requires actual base and its own
reservation at commit, including any positive base fee. Audited restore
checks the original base postings before publishing state.
[Report](RECORDED_SPOT_REDUCE_INTEGRITY_REPORT.md) and [result](recorded_spot_reduce_integrity_result.json).


## Native corrected fills and owned reduce-only integrity /73

Native position corrections validate all affected owned reduce-only fills at
their restated inventory before committing. The audited restore validates
the revised position postings before publishing state.
[Report](REVISED_REDUCE_ONLY_INTEGRITY_REPORT.md) and [result](revised_reduce_only_integrity_result.json).


## Native V6 imported-product trading boundaries /72

V6 imported action histories retain prior native product cutoffs and closed
positions across owner boundaries. The report rejects an expired instrument fill
and preserves calculation from a distinct live instrument.
[Report](IMPORTED_PRODUCT_LIFECYCLE_REPORT.md) and [result](imported_product_lifecycle_result.json).


## Native recorded financial checkpoint integrity /71

Audited recorded streams validate committed limit prices and original reduce-only
position postings before restore. Qualifying historical checkpoints maintain their
original accounting without new fills.
[Report](RECORDED_CHECKPOINT_INTEGRITY_REPORT.md) and [result](recorded_checkpoint_integrity_result.json).

## Native recorded order integrity

The recorded financial order row uses the accepted revision limit and actual
physical inventory at commit. Isolated and pooled cross controls cover both
price directions and delayed conflicting reports.
[Report](RECORDED_ORDER_INTEGRITY_REPORT.md) and [result](recorded_order_integrity_result.json).

## Native recorded partial and cancel authority

The recorded V6 partial-reduction row qualifies the actual cancel
arrival, receipt, monetary scope and fresh restore under both margin laws.
[Report](PHYSICAL_ACTION_PARTIAL_CANCEL_REPORT.md) and [result](physical_action_partial_cancel_result.json).

## Imported V6 receipts on the native recorded endpoint

The physical recorded-orders row now has named original-lifetime proof
across separate audited owners. Its completed metrics use the causal
receipt clocks and exact side and cash continuity.
[Report](PHYSICAL_ACTION_IMPORTED_RECEIPTS_REPORT.md) and [result](physical_action_imported_receipts_result.json).

## Native opposite physical inventory settlement

Recorded V6 independent same-instrument long and short positions qualify
contractual expiry, native payment and FX receipt across restore in both
margin laws.
[Report](PHYSICAL_ACTION_HEDGED_EXPIRY_REPORT.md) and [result](physical_action_hedged_expiry_result.json).

## Dedicated expiry in the native recorded endpoint

The V6 static recorded risk row includes its verified product-only request
with two independent account settlements and FX receipts.
[Report](PHYSICAL_ACTION_EXPIRY_ADMISSION_REPORT.md) and [result](physical_action_expiry_admission_result.json).

## Full expiry as a native physical exit

The opt-in recorded orders outcome row uses the actual account receipt for
a full linear settlement. Physical orders and accounting retain the same
execution and clocks. This change is to the native action population.
[Report](PHYSICAL_ACTION_EXPIRY_RECEIPTS_REPORT.md) and [result](physical_action_expiry_receipts_result.json).

## Funded product receipt continuation

The opt-in native recorded orders row now has fresh-process isolated and
pooled cross proofs for the named linear expiry, funding correction and
actual FX receipts. This does not alter a bar contract or method.
[Report](PHYSICAL_ACTION_PRODUCT_RESTORE_REPORT.md) and [result](physical_action_product_restore_result.json).

## Funded linear product under native recorded margin

The V6 audited event-driven recorded-orders profile composes working linear
correction, retained funding, paid expiry and actual independent conversion
receipts. It uses the native valuation eligibility boundary under isolated
and cross gross. The fixed-price historical control remains reproducible.
[Report](PHYSICAL_ACTION_PRODUCT_FUNDING_REPORT.md) and [result](physical_action_product_funding_result.json).

## Native physical FX receipt action profile

The native V6 audited recorded-order profile now covers the exercised
two-currency correction and actual conversion composition for disjoint
owners under isolated and cross. The original FX binding governs costs
and baseline cash. The current owner receipts govern action closure.
The exact restore includes the complete admitted input roster and
the clock for each new conversion.
[Report](PHYSICAL_ACTION_FX_RECEIPT_REPORT.md) and [result](physical_action_fx_receipt_result.json).

## Native durable corrected receipt actions

The opt-in V6 recorded-order audit stream uses the original before-root
plan and native causal receipt frontier. Its retained correction and
receipt-only continuations preserve disjoint physical PnL and fees across
fresh isolated and cross restores. General imported and multi-currency
package and execution combinations remain OPEN.
[Report](PHYSICAL_ACTION_DURABLE_REPORT.md) and [result](physical_action_durable_result.json).

## Native corrected recorded action receipts

Static native audit V6 accepts a recorded linear reduce-only correction
under the existing native correction capability. The action uses the same
financial ledger, effective fees and received physical-owner obligations.
Separate cross and isolated controls qualify an outstanding correction
receipt after the final exit and whole-lifetime/interval win rate.
[Report](PHYSICAL_ACTION_CORRECTION_REPORT.md) and [result](physical_action_correction_result.json).

## Native physical action interval

The V6 opt-in static recorded native audit control supports an inclusive
terminal-receipt interval whose end equals the actual source observation.
Cross and isolated share the original financial facts and preserve complete
lifetime cost attribution for each selected action. Earlier-end reconstruction
from a later result, shared-account and multi-currency intervals remain OPEN.
[Executed population and artifact evidence](PHYSICAL_ACTION_SCOPE_REPORT.md).

## Native recorded linear action receipt

The audit profile for `event_driven(input_mode="orders", backend="rust",
accounting_backend="native_currency_v1")` now has an opt-in V6 completion
contract for ordinary recorded linear reduce-only exits on disjoint physical
owners in one settlement currency. Matching and economic cash use the
original native journal. Client feedback dispatch supplies terminal times
and sequences. Physical obligations and unassigned pending work gate the
closed action population. Its source, wheel and sdist agree. General
multi-currency, package and shared-account completion remain OPEN.
[Contract and artifact evidence](PHYSICAL_ACTION_RECEIPT_REPORT.md).

## Recorded working corrections with native cross and isolated margin /57

[Report](RECORDED_WORKING_MARGIN_REPORT.md), [result](recorded_working_margin_result.json) and [admission](RECORDED_WORKING_MARGIN_ADMISSION.md).

| Endpoint/profile | Backend and authority | Retained facts | Selection |
| --- | --- | --- | --- |
| Audited event-driven recorded orders and financial stream | Rust native recorded reduction, actual economic and received clocks, distinct physical books with isolated or pooled gross margin | Original/revised money and fills, actual committed mark and FX margin, native receipt and restore work | `RecordedOrderRiskObservationPlanV1` with a gross `initial_risk`. |

## Native working linear corrections without an original hold /56

[Report](WORKING_LINEAR_NO_HOLD_CORRECTION_REPORT.md), [result](working_linear_no_hold_correction_result.json) and [admission](WORKING_LINEAR_NO_HOLD_CORRECTION_ADMISSION.md).

| Endpoint/profile | Backend and authority | Retention and outcome | Availability |
| --- | --- | --- | --- |
| Rust audited event-driven orders, recorded ordinary linear reduction | Current native financial preview sets zero or a funded new hold after correction. Insufficient spendability preserves original state. | Native original and revised fills, resource rows, distinct receipt clocks and durable suffix debits. | Optional capability `order_recorded_working_linear_no_hold_correction_v1`. |

## Imported native action history and FX /55

[Report](IMPORTED_ACTION_FX_HISTORY_REPORT.md), [result](imported_action_fx_history_result.json) and [admission](IMPORTED_ACTION_FX_HISTORY_ADMISSION.md).

| Endpoint/profile | Backend and authority | Retention and outcome | Availability |
| --- | --- | --- | --- |
| Native financial audit, fill-replay prefix and recorded orders suffix | Actual prior entry and imported native owner. Same-instrument working correction, retained funding entitlement, claim payment and FX conversion. | Native original/revised books and actual client acknowledgement. Closed action net +60 at 29. The open control at 28 has undefined win rate. | Explicit action plan, complete original history and observed FX binding for each segment. |

## Native working linear reduction corrections /54

[Report](WORKING_LINEAR_REDUCTION_CORRECTION_REPORT.md), [result](working_linear_reduction_correction_result.json) and [admission](WORKING_LINEAR_REDUCTION_CORRECTION_ADMISSION.md).

| Endpoint/profile | Execution contract | Accounting and retained facts | Selection |
| --- | --- | --- | --- |
| Rust event-driven orders, audited incremental recorded reports | Ordinary reduce-only linear order with an active hold. A correction and any new hold are installed atomically with the report. | Original and revised native audits, native fee and settlement counts, exact receipt clocks, and distinct inherited and newly booked fills after durable restore. | Explicit handshake capability `order_recorded_working_linear_reduction_correction_v1`. |

The recorded reports supply prices and quantities. General matching, margin,
funding/correction and closed-outcome authority stay OPEN.

**Funded hedge liquidation on identical input /52.**

| Endpoint/profile | Execution contract | Accounting and retained facts | Selection |
| --- | --- | --- | --- |
| Native event-driven financial stream, gross risk | Cross and isolated owners consume the same native short and long market, committed FX and foreign funding. Both execute a partial IOC at 50. Only cross later offsets the separate short at 60. | Native risk and cash journals preserve separate inventories. Independent fresh restores retain original receipts, and take one new cross fill and zero isolated fills. | Explicit maintenance eligibility, partial liquidity and gross margin law. See the [requirements register](GENERAL_COMPLETION_REQUIREMENTS.md#funded-hedge-liquidation-on-identical-input-52). |

**Explicit native OHLCV closeout in source windows /53, 28 November 2026 UTC.**
[Report](EXPLICIT_BAR_SOURCE_WINDOW_CLOSEOUT_REPORT.md), [result](explicit_bar_source_window_closeout_result.json) and [admission](EXPLICIT_BAR_SOURCE_WINDOW_CLOSEOUT_ADMISSION.md).
| Endpoint/profile | Backend and authority | Retention and outcome | Availability |
|---|---|---|---|
| Chronological Rust callback input stream, prepared source window | Native FullSession with explicit V1 forced or V2 continuing capacity liquidation. | Audit retains actual system orders at source times, local capacity calculations, fees and independent post-flat writeoff. Finalized source binds the original work and restore boundary. | Explicit V4 OHLC or V5 OLHC, retained fills and a prepared bar input policy. |

The scope is fresh-flat linear candle input. Native venue, imported
inventory and general accounting/settlement remain OPEN.

**Native package spot conversion outcomes /51, 28 November 2026 UTC.**
[Report](OWNED_SPOT_CONVERSION_REPORT.md), [result](owned_spot_conversion_result.json) and [admission](OWNED_SPOT_CONVERSION_ADMISSION.md).
| Endpoint/profile | Backend and authority | Retention and outcome | Availability |
|---|---|---|---|
| Native event-driven orders and financial stream | Rust commits original spot cash for each before-bound package. The package converts currency through its own actual orders. | Audit joins order, execution, signed cash, native fees and actor receipts. Package PnL closes only when its currency inventory and resources discharge. | Explicit `FinancialActionPlanV5` with reporting-currency fees and finalized audited stream. |

The FX package result uses the native cash actually converted. Missing
scope for foreign fee valuation, correction and general settlement remains OPEN.

**Owned native spot package outcomes /50, 28 November 2026 UTC.**
[Report](OWNED_SPOT_PACKAGE_ACTION_REPORT.md), [result](owned_spot_package_action_result.json) and [admission](OWNED_SPOT_PACKAGE_ACTION_ADMISSION.md).
| Endpoint/profile | Backend and authority | Retention and outcome | Availability |
|---|---|---|---|
| Native event-driven orders and financial stream | Rust spot matcher and one before-bound client sequential package per action with shared or disjoint native owners. | Audit retains order membership, cash postings, fees and receipts. Whole-action PnL closes after the package's own obligations discharge. | Explicit `FinancialActionPlanV4` on audited orders or a finalized stream with its original root plan. |

Native shared spot cash and package action reporting use this scope.
General native liquidity, corrections, imported inventory, FX and hedge
remain OPEN.

**Committed FX for native financial stream risk /49, 28 November 2026 UTC.**
[Report](COMMITTED_STREAM_RISK_REPORT.md), [result](committed_stream_risk_result.json) and [admission](COMMITTED_STREAM_RISK_ADMISSION.md).
| Endpoint/profile | Backend and authority | Retention and outcome | Availability |
|---|---|---|---|
| Native event-driven static orders, financial stream audit | Native committed V2 risk, foreign-settled linear position and delayed maintenance IOC. | Exact isolated and cross ledgers, clocks, active obligation, restored suffix and native diagnostic. | Require `financial_stream_committed_risk_report_v1` on the existing financial handshake. |

The capability covers the risk price basis. General native partial venue
liquidity, strategy callbacks and shared action settlement remain OPEN.

**Native chronological callback source windows /48, 28 November 2026 UTC.**
[Report](NATIVE_BAR_SOURCE_WINDOW_REPORT.md), [result](native_bar_source_window_result.json) and [admission](NATIVE_BAR_SOURCE_WINDOW_ADMISSION.md).
| Endpoint/profile | Backend and authority | Retention and outcome | Availability |
|---|---|---|---|
| Native V4/V5 chronological callback stream, fresh-flat source window | Existing Rust owned matcher with native local scope and absolute source callback time. Declared OHLC and OLHC. | Memory audit. Absolute-source fills, fees and positions, durable local work and finalized trade outcome. | Explicit `bar_input_policy` at construction plus existing start/end window and audit options. |

Later source data already in memory needs admission before execution.
Explicit closeout and broader action or margin composition stay OPEN.

**Native working spot quantity corrections /47, 28 November 2026 UTC.**
[Report](WORKING_RECORDED_QUANTITY_REPORT.md), [result](working_recorded_quantity_result.json) and [admission](WORKING_RECORDED_QUANTITY_ADMISSION.md).
| Endpoint/profile | Backend and authority | Retention and outcome | Availability |
|---|---|---|---|
| Native event-driven orders, ordinary recorded spot audit | Rust order owner applies an explicit incremental quantity revision and funds remaining lots at availability. | Original and revised audit, current reserve and delayed receipt. Fresh restore plus closed action checks net +17 and +5. | Require optional handshake capability `order_recorded_working_spot_quantity_correction_v1`. |

The scoped spot quantity controls extend /46. Working position-margin,
reduce-only and special-order quantity corrections remain OPEN.

**Recorded working-order spot correction /46, 28 November 2026 UTC.**
[Report](WORKING_RECORDED_CORRECTION_REPORT.md), [result](working_recorded_correction_result.json) and [admission](WORKING_RECORDED_CORRECTION_ADMISSION.md).
| Endpoint/profile | Backend and authority | Retention and outcome | Availability |
|---|---|---|---|
| Rust event-driven orders, audit recorded spot | Existing native order lifecycle, observed correction and private account preview. Same lots and unchanged exact live reserve. | Original and revised audit, actual client clocks and complete restore work. Closed action reconciles both fills and corrected fee. | Additive `order_recorded_working_spot_correction_v1` on the exact local wheel. |

Historical /46 coverage is limited to unchanged quantities.

**Native spot FX at actual execution /45, 28 November 2026 UTC.**
[Report](NATIVE_SPOT_FX_REPORT.md), [result](native_spot_fx_result.json) and [admission](NATIVE_SPOT_FX_ADMISSION.md).
| Endpoint/profile | Execution and cost authority | Retention and outcome | Availability |
|---|---|---|---|
| Rust event-driven orders, audit | Existing ordinary modeled spot and recorded spot. Exact original native order/report/operation links and exchange dispatch. | Native cash, per-fill and revised fee rows, timed FX, optional durable original request chain. Closed actions use whole-action completion. | Explicit `with_action_fx_basis`. |

General native FX collateral, partial/async and hedge execution remain OPEN.

**Native chronological stream trade outcomes /44, 28 November 2026 UTC.**
[Report](BAR_STREAM_OUTCOME_REPORT.md), [result](bar_stream_outcome_result.json) and [admission](BAR_STREAM_OUTCOME_ADMISSION.md).
| Endpoint/profile | Backend and modeled input | Retention and outcome | Availability |
|---|---|---|---|
| Rust V4/V5 chronological callback stream, audit memory | Owned native execution. Full start-zero prepared market with declared OHLC/OLHC and exact append receipts. | Original native fill, fee, funding and position rows. Fresh restore preserves the prefix, and finalized input binds closed trade episodes and win rate. | Explicit `capture_executed_outcomes` plus currency and retained fills. |

Historical /44 evidence covers start-zero windows. General action closure remains OPEN.

**Observed FX for native package outcomes /43, 28 November 2026 UTC.**
[Report](PACKAGE_ACTION_FX_REPORT.md), [result](package_action_fx_result.json) and [admission](PACKAGE_ACTION_FX_ADMISSION.md).
| Endpoint/profile | Backend and owner | Retention and outcome | Availability |
|---|---|---|---|
| Event-driven orders, audit | Rust native-currency execution. Before-bound V3 client sequential packages with disjoint physical accounts. | Original match, native fee, cash, FX dispatch, package membership and client-receipt evidence. Finalized stream keeps its original admission chain and reports zero new fills on a feedback-only restore. | Explicit `with_action_fx_basis` reporting view. |

General shared strategy ownership, native multi-currency margin and venue async remain OPEN.

**Native delayed maintenance reduction /42, 28 November 2026 UTC.**
[report](NATIVE_MAINTENANCE_LATENCY_REPORT.md), [result](native_maintenance_latency_result.json) and [admission](NATIVE_MAINTENANCE_LATENCY_ADMISSION.md).
| Endpoint/profile | Backend and timing | Retention and outcome | Availability |
|---|---|---|---|
| Event-driven orders, audit | Rust `native_currency_v1`, committed gross V2 risk, static linear reduce-only IOC, native request and delayed arrival | Original order reports and seven cash buckets. Prior pending order restores with exact caller state and incremental fill work. Open actions have zero closed count. | Explicit maintenance check and `order_maintenance_latency_v1` for configured nonzero latency. Same zero-latency contract. |

General native FX settlement, liquidation, hedge and external async remain OPEN.

**Observed action FX after financial restore /41.**
[Report](RESTORED_ACTION_FX_REPORT.md), [result](restored_action_fx_result.json).

| Surface | Authority | Qualified result |
|---|---|---|
| Explicit native audit fill replay and finalized financial stream | Original account membership, all before-admission requests, actual clock and retained original/revised books | Corrected foreign linear product, pending payable across restore, original and corrected funding, actual native spot conversion and closed-action net from cash. |

**Native immediate maintenance reduction /40.**
[Report](NATIVE_MAINTENANCE_IOC_REPORT.md), [result](native_maintenance_ioc_result.json).

| Surface | Authority | Qualified result |
|---|---|---|
| Native modeled event-driven orders with `order_maintenance_ioc_v1` | Explicit physical owner and bounded limit IOC, committed risk V2 and isolated/cross gross policy. | The eligible 60 fill reduces maintenance deficit. No later liquidity creates a fill after IOC expiry. Delayed marks and stale FX are evaluated at their causal availability. |

**Native linear split settlement reserve /39.**
[Report](NATIVE_SPLIT_SETTLEMENT_REPORT.md), [result](native_split_settlement_result.json).

| Surface | Authority | Qualified result |
|---|---|---|
| Modeled native event-driven orders closing linear inventory | Independent adverse cash and upper fee bounds. Partitions use the position basis and native settlement rounding. | Long and short fixed-lot controls cover separate fills with a rounded loss and a rounded-to-zero gain with fees. |

**Native linear close-order reservation /38.**
[Report](NATIVE_CLOSE_RESERVE_REPORT.md), [result](native_close_reserve_result.json).

| Surface | Authority | Qualified result |
|---|---|---|
| Native modeled event-driven orders, isolated and pooled gross risk | Effective limit/price band reserves the owned linear sell's potential settlement loss. Role-specific fees retain the independent upper bound. | Actual 60 fills and fees, two sequential partials, a rejected competing transfer, no eligible liquidity, and GTD expiry with reserve release. |

**Cross gross margin with separate native inventories /37, 28 November 2026 UTC.**
[Report](POOLED_CROSS_HEDGE_REPORT.md), [result](pooled_cross_hedge_result.json)
and [admission](POOLED_CROSS_HEDGE_ADMISSION.md). The opt-in pooled policy uses
the same native matcher and separate strategy books. The paired isolated and
cross tests use the same market. Cross retains +2 and −3 at the same price,
with gross exposure 500 and IM 250. Final net is −62/+88 and the bounded
durable outcome keeps the exact action membership and suffix fills.
The exact current artifacts and 17 native books pass scoped software checks.
Local scratch cleanup is complete. See the report for inherited custody status. General liquidation and broader
outcome/restore/partial/async/FX/hedge stay OPEN.

| Contract | Authority | Verified outcome |
|---|---|---|
| Event-driven native orders, cross gross and committed-price V2 | Explicit pool ID. Separate strategy account ledgers and gross position values. | Same market and cash setup as isolated counterpart. Two opposite fills are retained through fresh-process restore. Pooled initial margin and separate fees are observed. |

**Independent native margin risk scope /36, 28 November 2026 UTC.**
[Report](NATIVE_MARGIN_RISK_SCOPE_REPORT.md), [machine result](native_margin_risk_scope_result.json)
and [admission](NATIVE_MARGIN_RISK_SCOPE_ADMISSION.md). The live native gross
V2 candidate isolates the order commitment budget and risk transition for
each physical account. Eight orders of account A no longer block a funded
fill of account B. A's own limit and stale FX still reject. Source and both
installed core targets share one exact native artifact. Eight retained books,
six actual fills and 92 Rust risk tests qualify this scope. Local scratch cleanup is complete. See the report for inherited custody status. The wider requirements, including independent hedge
inventory with pooled collateral, stay OPEN.

| Surface | Clock and native ownership | Qualified observation |
|---|---|---|
| Native orders, committed price V2 and gross margin | Cash/positions and eight-packet completion budget per independent physical owner | Account A retains its pending orders while B fills and pays its own fee. Stale collateral is rejected in its owning account. |

**Financial stream action ownership /35, 28 November 2026 UTC.**
[Report](STREAM_ACTION_OWNERSHIP_REPORT.md), [result](stream_action_ownership_result.json) and [admission](STREAM_ACTION_OWNERSHIP_ADMISSION.md).

| Surface | Ownership and clock | Qualified result |
|---|---|---|
| Static native event-driven audited action plan | Explicit physical-account scope. Native order ID, reservation ID and currency join to the order owner. | A profitable flat account closes with net +18 while the other account has a working limit and reserve 2. |
| Native financial stream with `outcome_plan` | Opt-in original root membership, durable checkpoint and explicit finalization. | Two separate financial owners keep correction and funding costs through append/restore. Two spot packages keep client receipt and physical settlement distinct. |

This preserves the existing separate streams and default endpoint behaviors.
Shared physical-account allocations, cross collateral with independent hedge
inventory and broad automatic outcome authority remain OPEN. Local scratch cleanup is complete. See the report for the inherited custody status.

**Current opt-in financial risk/protection candidate /34:**
[report](LIVE_ORDER_RISK_V2_REPORT.md), [result](live_order_risk_v2_result.json).
The following rows use the existing `event_driven(input_mode="orders",
backend="rust", accounting_backend="native_currency_v1")` financial route and
its existing opt-in stream owner. They do not change candle ordering or ordinary
portfolio target execution. Require the exact local pair and terminal custody.

| Contract/profile | Price, matching and authority | Qualified observations / boundary |
|---|---|---|
| `OrderRiskObservationPlanV2` | Committed mark/FX clocks, revisions and minimum source/policy ages; gross rules plus explicit obligations/horizons; ordinary/depth/package/algorithm models | Isolated physical accounts and pooled cross NETTING; no general hedge/margin liquidation or managed-product/scenario/recorded-fact conversion |
| `AlgorithmBracketV2` / `bracket_handoff_v2` | Own crossing entry cancelled through real lifecycle; protection waits for actor-known terminal state and includes late fills; unchanged STP | Static long spot and long/short linear TP/stop; client latency versus declared native ACK; no exit fill without liquidity; not a full parent-demand completion certificate |
| V2financial stream clean roots | Existing owner, original known root, whole checkpoint SHA and full1MiBcaller; native17cstable setup clock across4to20 | Fresh-process retained positions, pending fee reserve, rejected eligible residual, actual funding and suffix debit; root already includes the future tape; broader unseen input/outcome/strategy lifetimes OPEN |
| Original parallel bracket | Legacy identity and shared STP retained | Original TPSTPcounterexample stays open/cash19700/BASE3; no retrospective recertification |

31main financial roles per source/wheel/sdist and all7cash buckets are checked.
95actual native returns include2retained counterexamples; two failed restores
have no terminal book. Current-independent money oracle checks204retained fill
links, native fees, spot legs, linear realized PnL, funding and debt/interest.
Root prototype17bV2checkpoints are not rewritten into17c. Native local commands
are immediate by contract; native async requires explicit business-response
clocks. Resting limits require qualified prints, not later snapshots. Pending
orders/reserved fees and marked equity do not establish action completion.
Python V4/V5static linear certificates, frozen legacy, opt-in Nautilus owned stop,
ordinary close-target portfolio and declared OHLC/OLHCremain unchanged. General
rows stay OPEN; no automatic closed-outcome source is inferred from equity.


**Durable callback restoration /33:** [report](BAR_CONTROLLER_RESTORE_REPORT.md) and
[result](bar_controller_restore_result.json). The existing opt-in full-source
start0 V4/V5 callback adapter now has a bounded fresh-owner QBTBC001 factory.
TP pending at export cannot use the pre-entry high after restore; partial limit,
funding, residual liquidation and already queued V5 exit have literal multi-process
controls. Actual native state and restored shared report buffers agree. This
qualifies those named compositions after terminal custody; it does not certify
all conditional-order/window/margin/async/FX/hedge combinations. No automatic
closed-outcome source is fabricated from equity or score. General rows stay
OPEN; old Rust missing evidence and Nautilus/declared-path limits remain.

**Callback controller candidate /32:** [report](BAR_CONTROLLER_CONTINUATION_REPORT.md)
and [result](bar_controller_continuation_result.json). Existing callback owner:
bounded full-source start0 V4/V5 append, retained pending orders/history and common
current-market reports; explicit input finalization. No complete Python durable
restore, nonzero stream window or automatic closed-outcome certificate. Fixed
outcome/ambiguity capture is refused before arming. Local746core/native16c;
source/installed/cold/terminal custody govern qualification. Ordinary29default
and older scoped certificates remain. Native live capacity progress now accepts
an unavailable optional outcome count; strict outcome sources still refuse it.

**Opt-in native candidate /31:** [binding report](BAR_STREAM_NATIVE_BINDING_REPORT.md).
FullReactiveSessionCore now exposes bounded prepared append, root-only QBTBS001,
independent caller/driver budgets and shared scalar checks with QBTSC003.
Qualification uses the exact745core/native16c local pair and its terminal
receipts. The high-level callback input/report adapter remains OPEN; no ordinary
endpoint default is promoted. Batch retains its existing V4/mask7/no-owned
admission; owned/V5/capacity controls use typed steps. The older30row below
records the engine-only checkpoint, not final binding availability.

**Current public pair:** [29 driver/artifacts](FINANCIAL_STREAM_DRIVER_REPORT.md).
[30 engine bar continuation](OHLC_INPUT_CONTINUATION_REPORT.md) adds the row below;
its new Rust API is not in installed native15 or any current Python endpoint.

| Surface/profile | Backend and input contract | Retention/authority/default/artifact |
|---|---|---|
| Owned prepared OHLC stream V1, engine API only | Existing FullSession; exact prefix/calendar/path/capacity append; declared OHLC/OLHC and configured ingress | Immutable input owner, committed state and configured order/fill audit; explicit input finalization grants no episode/action completion; QBTBS001 root-only restore; no Python default/artifact promotion;12named controls/22fills, see30report |

General outcome/restore and native margin/partial/async/FX/hedge stay OPEN.

**Historical package action checkpoint /27:** [report](PACKAGE_ACTION_AUTHORITY_REPORT.md)
and [result](package_action_authority_result.json) qualify739core/cf876e46 with
exact unchanged native14/daa0e0ca after27exit-custody. Opt-in action planV3
binds actual client sequential trade packages to disjoint physical accounts
before execution; closed actions require native cash/obligations and received
terminal package knowledge. Flat inventory or quantity completion alone cannot
close them.2580strict-pure/source/per installed target and seven real request
guards PASS; native1223unit receipts reused on515exact unchanged inputs.
16public attempts include15complete accepted returns/18physical accounts/
48fills and one0-owner wrong-facade refusal. Three distinct immutable-request
durable package lifetimes use6process instances/9actual fills:6inherited plus
3new suffix fills, never replayed. Total57new fill executions. Source/wheel/
sdist cold readers verify all new books plus prior26/25/24 and52+6+6+12action/
history/FXviews;2227original paths. All original missing Rust boundaries,
full-book/unit gaps and unknowns remain. General shared-owner outcomes,
append/durable restore and native margin/partial/async/FX/hedge stay OPEN.
Declared OHLC/OLHC, frozen legacy, ordinary close-target portfolio and opt-in
Nautilus scopes remain. Whole completion false; noCI/release/default/main
arb/orderbook/FFI phase.

Current reporting pair refuses missing/non-exact V3order metadata.72negative
original-book views/target and737exact production modules join the first financial
pair without replay. SourceV5withholds open package PnL until completion, keeping
cash/fees separate; all6old open views per reader are corrected.
All first artifacts and publication remain retained.

**Historical checkpoint — Event quantity amendment:** [report](EVENT_QUANTITY_AMENDMENT_REPORT.md)
and [result](event_quantity_amendment_result.json) qualify737core/d9df7f62 with
native14/daa0e0ca after26exit-custody. V4/V5 Python/Rust now floor requested
AMEND leaves at the actual target symbol before changing quantity/price/trigger;
invalid amendments reject4and preserve the old order. Limit, stop-market,
stop-limit, replacement aliases, symbol hints, continuous amounts, min1reducing
waiver and named single-pass callbacks are checked.2545strict-pure/source/per
installed target;992+166Rust/47product/6recorded/12safety PASS.78public attempts:
76accepted returns/96fills; original Python FAIL2fills/NAV1000.801 remains;
original Rust stops after3saved steps, missing its next committed payload,
outcome header and return; unknown0..1fills remain beyond the saved prefix.
Exact original requests now pass under the changed owner without replaying a
successful account. Current readers also verify38old25returns,39old24returns,
the earlier4step/3fill missing-header witness and52+6+6+12action/history/FXviews.
2164original paths; all historical gaps/unknowns/FAILs remain. FullSession
state nowQBTSC003/schemaV3and refuses older ABIs. General outcome/append/durable
restore and native margin/partial/async/FX/hedge stay OPEN. Declared OHLC/OLHC,
frozen legacy, ordinary close-target portfolio and opt-in Nautilus scopes remain.
Whole completion false; noCI/release/push/default/main arb/book/FFI phase.

**Historical checkpoint — Requested quantity boundary:** [report](REQUESTED_QUANTITY_BOUNDARY_REPORT.md)
and [result](requested_quantity_boundary_result.json) qualify736core/9311c81d with
native13/f101d2da after the required25exit-custody receipt. Actual under-lot target
and intrabar entry/TP defects are repaired with shared bounded-ULP requested-lot
rules; real20-unit targets retain dummy1/lot10.2527strict-pure/source/per target;
990+166Rust/47product/6recorded/12safety PASS.42public attempts include38accepted
returns/42account passes,2original numeric FAILs/2accounts/3fills and2pre-owner
fixture refusals. Accepted passes contain52fills (48returned,4additional real
Numba audit-pass fills). One completed observer FAIL is qualified by a cold-only
reader correction, without replay. Five additional direct-reference units/
10fills are retained separately. See [unit evidence erratum](REFERENCE_UNIT_EVIDENCE_ERRATUM.md):
older24labels include25reference unit computations/50fills whose original unit
packets are unavailable; original public evidence is preserved. Current readers
verify38new returns,39old returns plus one missing-header step witness and
52+6+6+12old action/history/FXviews;1647original paths. V5funding-only partial
closeout is qualified on both owners. FullSession now emitsQBTSC002/schemaV2
and refuses old ABI bytes before mutation. Frozen legacy reproduction,
close-target portfolio and opt-in Nautilus boundaries remain. General outcome,
append/durable restore and native async/FX/hedge execution remain OPEN; whole
completion false. NoCI/release/default promotion.

**Historical checkpoint — Continuing capacity closeout:** [report](CAPACITY_CLOSEOUT_REPORT.md)
and [result](capacity_closeout_result.json) qualify734core/e6e9d634 with
native12/ce45c940. Shared lot-capacity floor repaired; explicit V2static
Python/Rust V4/V5linear-perpetual partial mandatory reductions keep inventory,
funding and debt until actual flat settlement.2488pure/source/per target;
990+166Rust/47product/6recorded/12safety PASS.40calls/48physical accounts/120known
fills;39returns/47accounts/117fills. One native completed capture FAIL has
4typed steps/3fills and cold-verified money; its missing return/native outcome
header is not a closed-outcome PASS. Each reader checks the39returns, separate
failed-capture witness and52+6+6+12old action/history/FXviews;1443raw paths.
Require capacity-closeout-24/exit-custody.json. All missing/unknown/FAILs retained,
0financial replay. General outcome/restore/native async/FX/hedge and whole
completion remain required. NoCI/release/default promotion.

**Historical checkpoint — Observed action FX basis:** [report](OBSERVED_ACTION_FX_BASIS_REPORT.md)
and [result](observed_action_fx_basis_result.json) qualify725core/3133d699
with reused native11/ce66983b. Explicit bound original-request FX lens
uses actual dispatch fixings; default22guards/native cash/matching stay intact.
2383pure/source/per target;12COMPLETE native calls/18account records/3spot fills;
12newFX+6old guarded+6old joined+52old action views per cold reader,1149original
paths. Inherited missing/unknown/FAILs retained;0financial replay/native build.
Require observed-action-fx-basis-23/exit-custody.json. General outcome/restore/
native execution remain required; whole completion false. NoCI/release/default
promotion. Earlier heads are historical in their named scope.

**Historical checkpoint — Foreign action authority:** [report](FOREIGN_ACTION_AUTHORITY_REPORT.md)
and [result](foreign_action_authority_result.json) qualify720core/6d3b8f91
with unchanged native11/ce66983b. Offsetting external foreign capital no
longer proves action closure; signed/superseded foreign fees do not invent a
report-currency scalar0. Internal action transfers remain valid. Native cash/net
and current fee arithmetic unchanged.2339pure/source/per target;6actual accounts/
9physical account records/0fills,6new+6old joined+52old action views per cold
reader;1125original paths/all inherited missing/unknown/FAILs retained. Require
foreign-action-authority-22/exit-custody.json. Historical FX fixing, general
outcome/restore/native execution remain work; whole completion false.
NoCI/release/default promotion. Earlier heads are historical in their named scope.

**Historical checkpoint — Funded order history:** [report](FUNDED_ORDER_HISTORY_REPORT.md)
and [result](funded_order_history_result.json) qualify719core/ae57b584
with unchanged native11/ce66983b. Complete imported linear histories
retain observed funding, terminal order authority and committed fill corrections.
Native batch generation is distinct from operation count.2318pure/source/per
target;13actual attempts/12complete accounts/19known fills including one retained
refused fixture prefix. Native trade/action nets35/35 and6/5 with separate void
fee1. Six new joined/52old report views per cold reader;1113raw paths, all old
unknown/missing-raw/FAILs preserved. Require funded-order-history-21/exit-custody.json.
General outcome/restore/native execution remain required; whole completion false.
NoCI/release/default promotion. Earlier heads are historical in their named scope.

**Historical checkpoint — Native action funding costs:** [report](NATIVE_ACTION_FUNDING_COSTS_REPORT.md)
and [result](native_action_funding_costs_result.json) qualify715core/8c636c83
with unchanged native11/ce66983b. Paid funding/adjustments use native
current roots and actual posting/fee checks; imported action histories retain
costs. Foreign funding activity stays scalar-unavailable without FX basis even
when net zero.2298pure per source/target;52old report views/49saved accounts/
3joined histories per reader;49available and3missing-history guards unchanged.
Net/support/winrate/fees/completion unchanged;0new finance/native/build/replay.
1088raw originals and all old failures/unknowns kept. Require native-action-
funding-costs-20/exit-custody.json. Broader outcome/restore/native execution and
whole completion remain required;noCI/release/default promotion.
Earlier heads below are historical evidence, superseded only in named scope.

**Historical checkpoint — Actual financial clock:** [report](FINANCIAL_CLOCK_AUTHORITY_REPORT.md)
and [result](financial_clock_authority_result.json) qualify714core/ab25d7dc
with native11/ce66983b. Actual dispatch binds original recorded/raw
fill/correction roots to paid funding rights. Equal-availability opposite orders
are explicit; no timestamp guess. Busted native zero-slot report bug fixed:
cash994, fee1, funding−5, trades0/winrate null, action−6. Original invalid report
retained and repaired cold,0financial replay.2250pure per target;977+166Rust/
47product/6recorded/12safety;12public accounts/21fills/1088raw paths. General
outcome/restore/native margin/partial/async/FX/hedge remain required. Require
financial-clock-authority-19/exit-custody.json. Whole completion false; noCI/release.
All earlier heads below are historical evidence, superseded only in named scope.

## Historical core 737 and native 14 contract matrix

The historical core 737 and native 14 pair has its own scoped machine result.
Rows name retained original controls, unchanged numeric source joins and current
pure/installed gates; they do not represent a new replay of every old account.

| Endpoint/profile | Backend and retained authority | Default, outcome and current acceptance |
|---|---|---|
| Static chronological V4/V5 linear perpetual | Explicit Python/Rust; declared OHLC/OLHC, actual committed fills/costs; detail needs audit | Existing scoped certification; [closeout](RUST_FORCED_CLOSEOUT_REPORT.md), current unchanged numeric joins/pure gates |
| Chronological callback, owned protection/intrabar | Python decisions; declared path and backend capability; native/Numba kernels within their named envelopes | Existing named [conditional audit](PORTFOLIO_CONDITIONAL_AUDIT_REPORT.md) controls reused; arbitrary strategy or unsupported backend combinations do not inherit PASS |
| Conditional portfolio targets + owned TP/limit | `PortfolioConditionalV1`, existing chronological owner, audit | Explicit opt-in; named execution outcomes; independent strategy accounts and pooled NETTING cross remain static models |
| Ordinary portfolio allocation | Existing close-target owner/model | Close-target only; no implicit TP/limit venue matcher |
| Native-currency fill/order replay + funding/correction | Rust FinancialAccount/CarrySession, audit, original and committed revised facts + actual clock V2 | Existing endpoints; new funded-revision source V2 qualified for complete flat-origin linear single-currency lifetime; native facts never imply venue matching |
| Supplied/model product claim revisions | Same Rust owner; explicit V2/V3 contract and immutable observed payments | [Supplied totals](PENDING_CLAIM_REVISION_REPORT.md)/[modeled repricing](MODELED_SETTLEMENT_REPRICE_REPORT.md) qualified; broader automatic product trade outcome remains work |
| Nautilus owned stop | Optional actual venue engine in declared quote/size/liquidity envelope | Opt-in; general native margin/partial/async/FX/hedge remains work |
| Frozen V2/V3 and legacy DCA | Historical unordered candle estimator | Reproducible old results; migrate to declared V4/V5 contract for new chronological checks; no recertification by this lane |

P0–P3 retain the original saved gate/oracle joins below. Named native closeout,
immutable-request restore and supplied/model revision successor reports replace
their earlier narrow pending statements. Broad imported outcome, durable cross-
feature and native execution obligations stay OPEN. This checkpoint used the core 737/native 14 pair and 2,545 strict checks per target. Cold readers
reuse original public execution facts; the earlier “pure” labels have the
explicit reference-unit debit correction linked above. Earlier distribution
rows are historical artifacts. General capabilities remain required.

## Historical checkpoints and original gate descriptions


**Historical checkpoint — Modeled settlement/fill repricing:** [report](MODELED_SETTLEMENT_REPRICE_REPORT.md)
and [result](modeled_settlement_reprice_result.json) qualify712core/fbfa887c
with native10/c74f5b82. Explicit V3 authorization atomically
corrects fills and model claims at original fixings, preserving paid cash,
supplied totals, funding, native units and received clocks.2189pure per target;
970+166Rust/47product/6recorded/12session safety PASS.33public calls/three durable
pairs/41known new fills;34raw books plus one retained report/header-only capture
failure. That missing raw account is not replayed or relabeled PASS. 1064raw
original paths and every inherited failure/unknown remain. Require modeled-
settlement-reprice-18/exit-custody.json. V1 default settlement guard remains;
V3 supersedes the modeled claim gap only. General outcome/append/native execution
and whole requested completion remain required. NoCI/release/default promotion.

**Historical checkpoint — Supplied claim total revision:** [report](PENDING_CLAIM_REVISION_REPORT.md)
and [result](pending_claim_revision_result.json) qualify711core/d70bf155
with native09/2d680136. Versioned supplied claim totals support
partial/full payments and sign reversal without fake cash or fills.2158pure per
source/installed target;966+166Rust/36product/6recorded/12session safety PASS.
18public calls/three two-process continuations/27new fills; exact closed-action
nets3/−7/22/9.05/19. Source invalid-reader report repaired cold,0financial replay.
962original paths kept, including all prior failures/unknown debits.
Require pending-claim-revision-17/exit-custody.json. Automatic fill-dependent
settled claim restatement, general outcome/append/native execution remain required;
whole completion false. NoCI/release/default promotion. Earlier entries are historical.

**Historical checkpoint — Product fill revision:** [report](PRODUCT_FILL_REVISION_REPORT.md)
and [result](product_fill_revision_result.json) qualify710core/e7b2618b
with native08/defac09a. Raw correction of order-owned fills now
refuses before mutation; authorized report correction retains shared accounting.
Independent/pre-settlement product revisions and unchanged-kind post-settlement
fee revisions are qualified.2128pure per source/installed target;966+166Rust,
23product/6recorded/12session safety;23public attempts (15complete,3expected
guards,5retained failed fixture/preflight attempts),
three two-process continuations,33complete fills plus3refused-prefix fills.
Four further fills belong to a retained failed fixture; one early failed
callback prefix has unknown0..1fills and is never counted as zero.
887original paths cold/preserved. Require product-fill-revision-16/exit-custody.json.
Settled quantity/price claim revision, general outcome/append/native margin/
partial/async/FX/hedge remain required. Whole completion false. NoCI/release.
Earlier entries below are historical, superseded only in this named scope.

**Historical checkpoint — Imported action lifetime:** [report](IMPORTED_ACTION_HISTORY_REPORT.md)
and [result](imported_action_history_result.json) qualify `with_action_history`
on current708core83d543e5/sdiste89acb23 with unchanged native07b57ae612e.
2100pure/source and each installed target PASS;6new public requests/12physical
account states/12fills. Exact seven-bucket, inventory/basis, fee, capital and
currency history yields action nets10/0, fees6/0 and action winrate50% in the
named control.807original paths cold/preserved; no completed-account replay.
Without history imported costs remain unavailable; unresolved order/carry
state cannot disappear. Require imported-action-history-15/exit-custody.json.
General trade/product/correction/package/shared-owner/FX-capital/append restore
and native margin/partial/async/hedge remain required; whole completion false.
Keep declared OHLC/OLHC and existing legacy/portfolio/Nautilus scopes. NoCI/release.
Earlier snapshots below are historical and superseded only in this named scope.

**Historical checkpoint — Financial owner restore:** [report](FINANCIAL_OWNER_RESTORE_REPORT.md)
and [result](financial_owner_restore_result.json) qualify the explicit immutable-
request CarrySession/native financial continuation in native07b57ae612e alongside
unchanged707core.963+166 Rust/12session safety;2071pure exact prior reuse.
19accepted logical controls/28fills;41native instances include all failed
prefixes. Pending received callbacks, exact costs, original/revised histories,
302observation rows and qualified-print queue continuation are checked cold on
both installed targets. Stale liquidity preview authority after restore is fixed.
Quote-through alone leaves the passive order pending under its declared contract.
Require financial-owner-restore-14/exit-custody.json. General outcomes, product
correction/settlement composition, arbitrary append restore and native general
margin/partial/async/FX/hedge remain required. Whole completion false. NoCI/release.
Earlier snapshots below are historical; superseded only in this named scope.

**Historical checkpoint — Durable committed history:** [report](COMMITTED_HISTORY_RESTORE_REPORT.md)
and [result](committed_history_restore_result.json) qualify707corec2b6a780/
sdist52938650/native06f3d87819 in the named FullSession/driver scope, requiring
`committed-history-restore-13/exit-custody.json` before exit. The confirmed
restored-history loss/panic and capture/lot compatibility gaps are fixed.
953engine+166execution+12session safety PASS;2071pure nodes/source and per target
are exact unchanged-Python reuse, not fresh runs.13two-process controls/29fills,
28instances including two stopped zero-fill originals; all failures retained.
593original paths cold per target, no successful financial replay. New native
byte methods preserve paid costs, actual owner/conditional order state and
output caches. Ordinary matching/funding/cost bodies are unchanged. General
financial CarrySession/product/correction/action/FX/hedge restoration and wider
native execution remain required next implementation; whole completion false.
Keep declared OHLC/OLHC, frozen legacy and separate portfolio/Nautilus models.
Only reviewed13scratch/superseded12sites retire; preserve06dependency/archive.
NoCI/release/push/default promotion or unrelated arb/book/FFI work.

Earlier snapshots below are historical; this head supersedes only the matching
current FullSession/artifact/custody scope, never the remaining requirements.

**Historical checkpoint — Native actual closeout:** [report](RUST_FORCED_CLOSEOUT_REPORT.md)
and [result](rust_forced_closeout_result.json) qualify707corec2b6a780/
sdist52938650/native05b9ae55f9a. Source and both current installed targets pass
2071pure;941engine+166execution Rust tests pass. Fifty endpoint invocations
yield49complete returns/75accepted physical owners/146fills; one incomplete
original stays failed. Four independent actual Nautilus money accounts add10
fills. All409inherited paths and current complete/prefix packets read cold
per target, zero successful replay. V5funding input preemption is fixed with
committed native bar/count/completion authority. Explicit Python/Rust V4/V5
full-quantity linear-perpetual closeout now uses the same owner for static,
callback and conditional portfolio routes; isolated/cross comparisons remain
static physical-account models. Require the named terminal two-read host
custody/cleanup before exit. Earlier Python-only/native-pending statements are
superseded only in this scope. General imported/product/corrected-cost outcomes,
durable restore, arbitrary partial/async/FX/dual-sided hedge and whole requested
completion remain required. Keep legacy reproduction and modeled OHLC/OLHC;
noCI/release/arb/book/FFI/default promotion.


Current closeout rows below supersede historical native-margin pending rows
only for their named full-quantity linear-perpetual envelope.

| Endpoint/profile | Financial owner and retention | Outcome/action authority and default |
|---|---|---|
| Static orders V4/V5, explicit Python/Rust, `LiquidationCloseoutV1` | Existing shared account owner; native system fills/costs, complete memory audit | Actual committed journal/episodes; separate credit; opt-in; native05b+closeout descriptor, current native06 |
| Chronological strategy callback | Python decisions, existing Python/Rust financial owner; suppressed after liquidation | Same native/committed outcomes; no arbitrary callback restore/action certification |
| `portfolio` + `PortfolioConditionalV1` | Existing chronological target/order owner, limit entry and owned protection | Full actual account outcomes; opt-in; ordinary close-target model stays separate |
| `strategy_margin_plan`, mode both | Actual independent isolated accounts and one pooled NETTING cross account, serial common inputs | Outcomes per physical account, never averaged winrates; static tape only |
| Existing Nautilus owned-stop opt-in | Actual optional native venue engine and declared quote/capacity envelope | Existing native facts; four new quote/fee/cash oracles do not certify general margin/FX/async |

Current distributions and terminal custody are named in the report above.
No general closed-action/carry-in/restore authority is inferred from these rows.

**Working native trigger authority:** [report](NAUTILUS_TRIGGER_AUTHORITY_REPORT.md)
qualifies705core1f19c09c/sdist3c68df06/native04,2025pure and409original packets
cold per current target. Six actual native policy/empty-supply accounts pass
fill/money/outcome checks; repricing defect hypothesis not reproduced, false
ACK oracle corrected cold. Controller uses validated native working trigger.
General outcome/restore/native margin/async/FX/hedge remain required.

**Current cross-endpoint verification:** [report](CROSS_ENDPOINT_READBACK_REPORT.md)
joins current705core/native04 with1533fresh pure source/per target and403
original packet paths in the current union. Includes58reference/Numba/event
bar returns with literal fill/fee/funding/position/equity/net-closed checks;
290additional execution originals cover native/owned/conditional portfolio.
55current09originals and756pure are reused on exact dependencies, not rerun.
All old FAILs/limits remain; no general native margin/async/FX/hedge promotion.

**Current native owned-stop successor:** [report](NAUTILUS_LATCHED_STOPS_REPORT.md)
joins705core1d29195f/sdistf8bec5ab/native04,756pure/55originals cold per
target. Opt-in `persistent_native_market_v1` latches owned GTC stops, obtains
native cancel ACK, retires TP/entry and executes actual IOC children only at
fresh side capacity. Price recovery and empty crossings are qualified by
eight complete actual returns; unfilled horizon stays open. One original
failed pin prefix and all harness FAILs remain. Default V2 guards unchanged;
standalone/native async/general margin/FX/hedge and wider outcomes/restore OPEN.
Named terminal custody is required before adopting this scoped checkpoint.

**Current package/financial outcome composition:** [report](FUNDED_REVISION_REPORT.md)
qualifies native static revised episodes plus observed paid funding, on
705coree58d4e99/sdist6871231b/native04.729pure/46distinct originals cold per
target; two new native phase controls retain fees/cash/episode/action authority.
No OHLCV matcher or legacy/default change. General native margin/partial/async,
imported/product/FX/restore remainOPEN; require named terminal host custody.

**Current explicit action/partial-native installed successor:**
[report](GENERAL_INSTALLED_QUALIFICATION_REPORT.md):697-source core4782d5cd/
sdistef725956/native9e29b7ef,198pure per target,26earlier packets cold per
target and four new complete public controls/cold. Source-only artifact gaps
immediately below are superseded for these named contracts. General imported/
product/restore/async/margin and ordinary allocation remainOPEN. Owner accepts
V2/V3 frozen reproduction with V4/V5 new verification, and requires explicit
isolated/cross-margin simulations and comparison; current inventory is not
their certificate. No default migration or whole16.7/16.8promotion.

**Latest partial native liquidity source, unbuilt:**
[report](NAUTILUS_PARTIAL_EXECUTION_REPORT.md) and
[result](nautilus_partial_execution_result.json) verify explicit
`NautilusCandleExecutionV2`: immutable L2snapshot supply, no quote-pulse refill,
actual partial native fills/Money/capacity proof, corrected partial-stop
retirement and required-protection guards.130distinct pure nodes;16public
calls/14complete returns/13accepted cases/2guarded prefixes, all read cold with
zero execution. The original partial-stop execution FAIL remains. Persistent
stop recovery/empty-trigger cases refuse; general async/margin/independent
hedge accounts and new installed qualification remain OPEN. Older installed
pair below retains its earlier690-member source scope.

**Current installed successor:** [six-group report](SIX_EXECUTION_FINAL_REPORT.md)
and [result](six_execution_final_result.json): core91ab77ad/sdist8364b25e/
native9e29b7ef/ELF24494e1c.690source/1218pure/28native/162pure per current target;
72current pair public returns,290original packets cold. Python/Rust V4/V5,
typed adaptive/owned/DCA/conditional portfolio and explicit Nautilus vertex
profiles are qualified in that declared scope. Older pending source/transport/
artifact rows below are historical and superseded for these contracts.
Final two-read host custody and exact scratch retirement PASS; broader
outcome/performance clauses and frozen legacy histories are not promoted.

**Latest actual Rust source:** [report](RUST_OWNED_SOURCE_REPORT.md) qualifies
explicit V4/V5 FullSession ownership, adaptive TP/SL, partial scenario capacity,
units/notional/weight targets+limit and native closed-outcome V2 binding.
1218pure/27native tests,42invocations/28accepted originals or cold revision,
182packets cold. Nativef793c9b2/ELF354a06c0 is locally verified; current core/
sdist/whole installed composition are pending. Older Python-only/native-pending
rows below retain earlier artifact scopes, not current source capability.
All six groups remainOPEN for installed/final acceptance.

**Latest Python quantity/close source:** [report](QUANTITY_LEGACY_SOURCE_REPORT.md)
qualifies declared-lot and stable-basis repairs plus explicit V5 close ingress,
typed migration, owned DCA and conditional portfolio on the existing owner.
1196pure/45invocations/44complete returns/39accepted originals or cold oracle
revisions;142raw packets cold, all FAILs/generations retained. Source unbuilt.

| Explicit profile | Ingress and matcher | Current source authority / qualification |
|---|---|---|
| Python V4 `ChronologicalOHLCV1` | Commands at eligible open; remaining declared OHLC/OLHC path | Declared-lot physical/owner/episode normalization and stable basis; complete audit facts qualify named closed episodes. |
| Python V5 `CloseIngressOHLCV1` | Standing orders walk the path; new commands at eligible close after expiry/funding/risk/standing close orders | New orders cannot consume earlier extrema. Named audit episodes qualified; non-fill liquidation and score do not invent closed outcomes. Explicit Python/current Rust installed qualification follows the actual-closeout successor; native06 adds the separately qualified continuation contract. |
| Conditional portfolio with V4/V5 profile | Target observed at close; actual sizing next open / next close respectively | Units/notional/weights and offset limit share the same account/owner/protection. Metadata declares the selected effective phase. |
| Frozen V2/V3 / DCA legacy | Historical whole-bar assumptions | No silent numerical rewrite. Explicit timestamp-role migration selects a causal ordered model; old results remain historical. |

This table supersedes older pending Python quantity/close-source rows only.
It does not promote old distributions, optional-engine bars or all six groups.

**New Nautilus source:** [owned execution/accounting](OWNED_NAUTILUS_SOURCE_REPORT.md)
adds an explicit1.230.0 vertex/pulse profile, native owned TP/SL and actual
wallet/currency witnesses.1176pure/48public invocations/41accepted scoped
originals or cold projections; all failures/generations stay explicit. This is
unbuilt source, not installed proof or generic native-bar promotion.

**New Python source:** [owned adaptive/conditional portfolio](OWNED_ADAPTIVE_SOURCE_REPORT.md)
is verified separately; its distributions/installed/native gates remain pending.

**Latest named actual-fill successor: core3edfeec4/native496e22f3.**
[Current report](ADAPTIVE_DCA_FINAL_ACCEPTANCE_REPORT.md) and
[result](adaptive_dca_final_result.json) qualify explicit Python V4
`actual_fill_vwap_v1`: actual entry-fill VWAP/quantity updates, exit-to-flat
retirement and exclusive-symbol conflict refusal.1090source/431pure per exact
target,30 reused source/18 new installed returns and full current accounting/
outcome cold joins. Only42 of48 returns retain complete audit facts;6 score
returns keep closed outcomes unavailable.8changed/2added/658unchanged source
members, exact wheel/sdist/loaded-origin proofs. All older matrix entries keep
their named artifact/retention scope; no blanket historical matcher promotion.
The six broad workstreams remain OPEN; exit custody is separately indexed.

**Current named successor: corecb0f14b2/native496e22f3.**
[DCA/portfolio report](DCA_CYCLE_PORTFOLIO_REPORT.md) supersedes blanket static
DCA unavailability only for explicit Python V4 `cancel_pending_on_exit_v1`:
declared reference/quantities, actual base-fill activation, atomic exit-to-flat
group retirement and future-placement/refused-replacement protection.399pure/
7actual cells per target;1058source and42total accounts/72retained fills/168marks.
Its audit episodes use committed actual fills; score and portfolio target
outcomes remain unavailable. `beta_neutral_two_sided_v2` repairs one-pole
allocation while accepted constraints need separate exposure checks. Legacy
defaults and native/Nautilus group closure remain unsupported. General
[portfolio extension](../../portfolio_execution_upgrade.md) is design/OPEN,
not an already implemented target-plus-TP matcher. Final host custody required.

25 November 2026. Scope: owner-prioritized P0–P3/EXM and outcome/accounting
closure. The [latest successor](PORTFOLIO_CONDITIONAL_AUDIT_REPORT.md) qualifies
the named conditional/portfolio profiles on core8a2f0507/native496e22f3; the
[outcome successor](OUTCOME_ACCOUNTING_COMPLETION_REPORT.md) retains its own
committed-audit and reporting-authority scope. Rows below
separate a model's assumptions, actual retained proof and current artifact
qualification. No legacy pending paragraph overrides a later named receipt.
This is not whole-guide or arbitrage/book/FFI completion.

Latest [TP/limit audit](TP_LIMIT_MATCHER_AUDIT_REPORT.md): current V2/V3 can
reuse pre-entry extrema for a same-bar TP,including parent/OCO. Treat those
legacy routes as unsuitable for new intrabar-causality claims. The new warning
can refuse them before execution; reports expose modeled/observed boundaries.
Prior core581887a7/native496e22f3 qualified its named V4/caller/price/retention
controls. Its120original returns are read on current reducers; this is not a
numerical repair of V2/V3 or observed-history certification.

Current979source nodes/351pure nodes and14exact original request preparations
per current isolated target PASS. Current preflight-only source joins the two
originalef42targets'14financial cohorts by restored endpoint AST/662identical
members and unchanged actual request values; zero new financial calls.
135API calls include132complete original returns/206fills/528mark rows and
three pre-kernel refusals. Unused route inputs/clocks, unknown intrabar roles,
shadowed intent sources and unsupported vectorized allocation modes reject
before accounts. Complete high/low and conditional-column warnings precede
execution. All26historical gate groups/8,558retained references re-read unchanged;
their original scopes are not blanket-reissued on the new pair.

## Endpoint and model selection

All chronological paths are declared scenarios, never recovered tick history.
The current bar event model is last-risk/gross-cross/netting/full eligible
quantity; it is not an order-book fill model. No profile implies isolated margin,
observed queue/latency or volume capacity. Dataset clocks and funding phases must
match the selected contract. A close-derived signal filled at that same close
is an explicit close-execution assumption, not a next-open causal certificate.

| Public family/profile | Contract, owner/backend | Retention and outcome authority | Default/adoption and evidence |
|---|---|---|---|
| `pct_equity` | Legacy equity-rebalance engine; its declared close/shift convention | Legacy paths/state statistics; no inferred episode/action roster | Reproduction only; not replaced by a chronology claim |
| `signal_notional`, portfolio targets | Close target owners; no conditional matcher; scaled `unit` differs from literal supported `target_units`; carried risk uses simultaneous adverse extrema | Target automatic episode/action authority unavailable; vectorized sequential admission differs from portfolio rebalance | Five backend entry-range controls, reversal/cost/shared-capital/risk controls; pre-account misuse/range notices; vectorized non-longshort refuses |
| Grid/DCA legacy adapters | Close-entry unordered ladder; TP and post-entry liquidation can reuse pre-entry extrema | Original exact numeric diagnostics, no fill-based campaign authority | Confirmed unsafe chronology, including with same-bar TP disabled; pre-execution warning/report, use explicit ordered orders |
| `native_event_dca_grid`, omitted/`static_legacy` cycle policy | Maximum planned exit quantity; pending safety orders survive TP/SL | Flat-then-reopen produces one closed and one open episode; protection does not follow reopened inventory | Confirmed unprotected reopening; warning/report; choose a qualified explicit cycle policy |
| `native_event_dca_grid`, `cancel_pending_on_exit_v1` | Explicit Python V4; base-fill activation and flat-exit group retirement; planned-reference protection | Audit actual net episodes; score has no fabricated fill ledger | Earlier exact cycle pair and current pure/cold reuse retain scope; no actual-VWAP promise for this policy |
| `native_event_dca_grid`, `actual_fill_vwap_v1` | Explicit Python V4; actual entry-fill VWAP and protective quantity before next frontier; full eligible fills, exclusive symbol |42 current audit returns verify109fill facts;6score returns keep outcomes unavailable; actual costs separate from gross anchor | Explicit local opt-in on3edfeec4/496e22f3; native/Nautilus/general adaptive/partial liquidity and simultaneous strategy inventory remain OPEN |
| `orders`, `native_event_lifecycle`, reactive/event facade, V2 | Python/Rust event owners; next eligible close, unordered-OHLC legacy | Source8counterexamples confirm possible pre-entry-extrema TP; warning/refusal and explicit unordered notice; no inferred episode authority | Frozen reproduction; unsuitable for new intrabar-causality claims,not repaired by parent/OCO |
| Same families, V3 next-open | Same owners; open fill with legacy risk ordering | Static and supplied object/numeric/sparse caller reproduce unsafe sequence; per-fill NONE is not joint chronology proof | Frozen reproduction with new warning; migrate explicitly to V4/object. Numeric V4 remains unsupported |
| `event_driven_chronological`, static Python | Existing event facade and V4 owner, explicit opens and joint OHLC/OLHC | Audit default; committed fill/fee/funding source, every-mark reconciliation and shared automatic net episodes | Explicit local selection; current named conditional/clock controls and historical4fca outcome cohort retain distinct scopes |
| Same factory, callback Python | Same V4 account; decisions after received completed-bar observations | Same automatic audit facts; callback policy is caller owned | Source and both installed targets; no bar-open future H/L/C/V access |
| Same factory, static/callback Rust | Existing V4 native step/batch owner, capability gated | Audit/default net episode source; score does not manufacture omitted ledger | Explicit Rust only, no `auto` performance promotion; inherited scoped numeric joins, new496e artifact changes financial-audit namespace |
| V4 prepared/dense/scalar | Existing immutable preparation/window/scalar contracts | Dense and scalar retain different information; original requested history stays explicit | Existing prepared/score proofs; no numeric/IR equivalence inferred |
| `intrabar_bracket_reference`, legacy | Python oracle, `intrabar_bracket_v1` | Audit now records actual fill/fee/funding facts and automatic net episodes | Frozen matching/default policy; source and both installed terminal-close controls |
| `intrabar_bracket`, legacy | Compiled Numba regular/session | Audit uses declared count/audit passes; actual emitted facts support automatic net episodes | Frozen matching policy; source/current installed proof, no position-only inference |
| `intrabar_bracket_rust`, legacy | Existing Rust intrabar owner | Admitted audit facts support net episodes; multi-TP actions require native membership | Frozen legacy; default migration not silently applied |
| `intrabar_bracket_chronological`, reference/Numba | Same respective owners; chronological_path_v1, post_entry_fee_v1, explicit path; market entry only; canonical intent roles validated | Audit default, no implicit final flatten; actual fill/fee/funding facts and automatic shared net episodes | Current long/short/path/dual/gap and80pure named-open checks; earlier funding/margin/session cohorts retain original scope |
| Same factory, Rust single/multi-TP | Existing native intrabar owner; actual fill/Q0/target quotas/runner | Audit net episodes; synchronous MTP action roster only where admitted; no async completion guessed | Explicit Rust default for this new factory; both single-TP paths pass both installed targets; original multi-TP dependency proofs reused |
| `fill_replay` | Original supplied fills and accounting owner, declared funding phase | Audit FillReplay V2 episodes with exact source/costs | Recorded fills are not an OHLC matcher; no policy-replay fidelity inference |
| WFO evaluation/selected holdout | Original schedule and execution endpoint contract | Full versus sliced outcome scope checked; Mode5 retains retrospective role | Reuse original saved selections/27 request bindings; no optimizer or carried deployment recreated |
| Native-currency financial event/orders | Original event tape/account and actual native order owner, not ordinary OHLCV bar inference | Complete lifetime closure scope; explicit plain static history join; commit-revised linear fill/order episodes; predeclared whole-request async action |21 financial cases on source and both current targets; pending debt/order/claims stay open; general imported/funded/product/algorithm composition is not implied |
| Options/arbitrage/book/package facades | Own quote/event/product contracts | Their original exact qualified populations only | Outside OHLCV adoption; not relabeled as candle execution |

## P0–P3 gate reconciliation

The saved26 gate groups below retain their original request/output/artifact
scope from the preceding OHLCV checkpoint. Numeric event/intrabar owners are
unchanged by this financial-audit successor. The new bar audit observers and
financial outcome producers have the separate current controls in the latest
report; prior installed counts below are not new executions on the latest pair.

| Gate | Saved output/oracle authority | Current disposition and remaining test need |
|---|---|---|
| Opening maintenance/valid reducing exit | [Python](EVENT_CHRONOLOGY_PUBLIC_REPORT.md) and [Rust](EVENT_CHRONOLOGY_PUBLIC_RUST_REPORT.md): original eight counterexample geometries, 998.48/618.632/618.328; genuine insolvency still liquidates | Original numeric owners unchanged; eight new factory route/path cells pass per installed target. Legacy V3 not relabeled |
| First crossing, funding and no pre-parent extrema | INTRABAR_ORDERED_RISK_REPORT, EVENT_CHRONOLOGY_PUBLIC_RUST_REPORT | Declared-path contracts qualified; no unsupported arbitrary funding clock claim |
| Fee-inclusive entry/reversal admission | INTRABAR_ENTRY_MARGIN_NATIVE_REPORT: 61 original native executions/complete cold outputs | Reuse numeric evidence; do not repeat 61 accounts |
| Compiled scalar/session Numba | INTRABAR_NUMBA_CHRONOLOGY_REPORT: nopython, source/old native packet parity, prefix/retention | Same numeric dependencies; new wrapper smoke only, no new full clinical campaign |
| Actual-fill levels/partial/cancel/runner | FILL_BRACKET_LIFECYCLE_REPORT: seven accounts/26 fills; FILL_BRACKET_EXPIRY_REPORT: three retentions | Named controls done; expired retries/MAXIMUM_ACTIONS and protection deficits remain explicit observed behavior |
| Opening TP/stop, net action denominator | INTRABAR_ACTION_PUBLIC_REPORT: six original accounts, partial TP then stop net -60.776, open action win-rate null | Reuse original complete packets; new wrapper controls must preserve episode facts |
| Historical ambiguity | ORDER_AMBIGUITY_PUBLIC_CONTROLS_REPORT: 16 calls, 14 returns/two expected errors; first history/window/capture-off money parity | Named bridge done; unsupported capture routes reject, no history reconstructed from final fills |
| Immutable preparation/scalar/score | [Prepared](EVENT_CHRONOLOGY_PREPARED_REPORT.md), [scalar](EVENT_CHRONOLOGY_SCALAR_REPORT.md), [score boundary](EVENT_CHRONOLOGY_PUBLIC_SCORE_BOUNDARY_REPORT.md), [typed request](EVENT_CHRONOLOGY_REQUEST_FFI_REPORT.md) | Named saved request/output witnesses joined; absence of detail remains explicit; new selectors do not change preparation/cache/retention bodies |
| Multi-TP and future causality | [32 public accounts](INTRABAR_MULTI_TP_PUBLIC_REPORT.md), earlier prefix mutation, plus the 27 saved WFO requests below | Actual-entry quotas/runner and named mutation proof reused. New single-TP smoke is not substituted for this population or arbitrary strategy causality |
| Venue/recorded/Close-All | VENUE_ATTACHED_PUBLIC_REPORT and CLOSE_ALL_PUBLIC_REPORT | Named eight attached and 15 Close-All controls done; no universal venue equivalence |
| Recorded callback/cancel/retry | [Lifecycle](RECORDED_LIFECYCLE_PUBLIC_REPORT.md), [algorithm](RECORDED_ALGORITHM_PUBLIC_REPORT.md) | Original complete output/error witnesses joined; pending policy/debt is preserved even when money is flat |
| Selected WFO policy/holdout | INTRABAR_POLICY_HANDOFF_REPORT: 27 saved requests, two holdout accounts, identical audit/minimal money | Named reset-flat handoff done; continuous carried deployment is not supplied by this fixture |
| Official episode/action display/export | [FillReplay](EXECUTED_OUTCOMES_REPORTING_REPORT.md), [callback](EVENT_OUTCOMES_CALLBACK_REPORT.md), [scope](WFO_OUTCOME_SCOPE_REPORT.md), [older installed pair](INSTALLED_EXECUTION_REPORT.md) | Unchanged producers/reducers and original complete saved witnesses joined; new Rust factory net counts/PnL/win rates verified on both current targets |
| Historical artifacts/migration | [Observed FX](OBSERVED_ACTION_FX_BASIS_REPORT.md), [result](observed_action_fx_basis_result.json), exact current installed/cold/host receipts |725core/reused native11;2383pure per target,12actual FX books+6old guarded+6old joined+52old action views;12COMPLETE calls/3spot fills/1149original paths. Earlier pairs retain named scopes. |
| Matched performance and broader continuity | Original 16.7 R04/R05 and per-record dispositions | Not closed by these tiny conformance controls. R05 stays numerical INCONCLUSIVE; no universal runtime, continuous carried deployment or arbitrary causal strategy claim |

The 26 retained gate groups have two private join receipts:
`saved-gate-joins.json` and `additional-gate-joins.json` in the earlier
`ohlcv-execution-closure-01` lane. The current conditional lane's
`historical-gates-current-read.json` verifies their retained identities. They bind
the original complete saved outputs/oracles and terminals; they are not 26 new
financial studies. This supersedes only pending statements for the named
completed controls. Historical reports and their broader OPEN obligations stay.

## Which win rate is being reported

| Population | Calculation and required authority |
|---|---|
| Legacy period/state statistic | Existing estimator retained and labeled; a profitable bar is not evidence of a closed trade |
| Closed net-position episode | `closed_outcomes_v1.closed_trade`: wins / all closed episodes, including breakevens in the denominator; classify from recorded net PnL and the contract's breakeven tolerance |
| Closed campaign/action | `closed_outcomes_v1.closed_action`: wins / all completed authoritative action rosters; partial TP/runner, cancel/settlement/debt obligations cannot inflate completed support |
| Profit factor / expected payoff | Sum of positive net outcomes / absolute sum of negative net outcomes; total closed net / closed count. Zero denominators use null plus explicit status, not infinity or invented 0% |

For example, TP2@110 then stop8@90 after entry10@100 gives one losing action,
net -60.776 after fees, despite a profitable partial exit. No closed support
means undefined win rate. Open realized/unrealized amounts remain in account
reconciliation but outside the closed denominator. The source, shared reducer
and default-display boundary tests are inherited from the415-node checkpoint
and included in the current530-distinct-node qualification.

## Outcome boundaries that must stay honest

| Boundary | Existing supported authority and required behavior |
|---|---|
| Carry-in | Complete imported native linear funded/order/revision history V2 joins native cash/units/lots/basis/realization/frontiers and retains actual terminal order authority. Pending orders/future events/unpaid funding, opaque products, cross-owner corrections and incomplete lifetime remain unavailable. Explicit imported basis is not durable restore. |
| Correction | Committed revised facts prove fill/order lineage; actual clock V2 qualifies corrected paid funding for the named flat-origin linear contract. Supplied/model V2/V3 claims have separate qualified action/account contracts. Broad product/FX trade composition is not certified by aggregate cash. |
| Async completion | FinancialActionPlanV2 supplies disjoint physical-account action partitions. V3 adds native package membership for the disjoint profile. V4 direct spot and V5 spot conversion bind package orders and separate receipt frontiers on shared accounts. General shared-owner imported, corrected and margin action state remains OPEN. |
| Scope | `closed_outcomes(start_ns=...,end_ns=...)` selects native lifetime closures and complete costs at the original knowledge horizon. It is not earlier as-of evaluation or an earlier async obligation snapshot. Missing lifetime or unmatched scope-end open valuation stays unavailable. |
| Cost | Current native fees/funding once. Original foreign capital/fee/funding activity needs historical conversion authority even when offsetting or superseded to net0. Internal transfers within one action do not become external contributed capital. Native vectors/net remain exact; absent scalar FX basis stays unavailable. |

These boundaries are acceptance conditions, not newly approved scope reductions.
The outcome/accounting successor recorded530 distinct Python tests,899 engine/340 bridge units,
architecture and both installed targets PASS.126 public calls include58 bar and
68 financial calls; source bar readback checks90fills/140marks. All failed work
and native fixture constructor-count UNKNOWN remain. The separate terminal
custody receipt must also pass before this lane exits.
# 26 November owned adaptive/portfolio source successor

[Named report](OWNED_ADAPTIVE_SOURCE_REPORT.md): Python V4 now supports explicit
OwnedProtectionV2, exogenous partial capacity and PortfolioConditionalV1 targets
with owned TP/SL/limit execution.1146 affected pure/40 accepted new public source
accounts/full cold accounting PASS. Distributions/installed/native pending;
legacy, backend and cross-feature completion remain OPEN. Historical artifact
rows below keep their original exact scope and do not override this source slice.
# Isolated/cross source successor

[Strategy margin report](STRATEGY_MARGIN_PAIR_REPORT.md) adds the explicit
Python V4/V5 static linear-perpetual `StrategyMarginPlanV1`: separate actual
strategy accounts or one pooled cross NETTING account, common immutable
market/instrument pair, full audit retention.273pure/11complete comparisons/
34actual owners/42original packets cold qualify fees, buying power, gap rescue,
maintenance first crossing/residual, two-symbol contagion, opposite netting,
funding and all four V4/V5 x OHLC/OLHC conditional cases.704-member artifact
proof, native/partial/async/general FX/hedge/restore remain OPEN. Existing
allocation/close-target and frozen old V2/V3 results keep their contracts.
# Current installed margin comparison

[Installed report](STRATEGY_MARGIN_INSTALLED_REPORT.md) qualifies the named
isolated/cross Python V4/V5 static linear-perpetual contract on core0cba96d5/
sdist14d4771f/native04:704sources,273pure/43original packets cold per target,
two new actual three-account comparisons. Source-only artifact pending below
is historical. Ordinary portfolio allocation, native/partial/async/general
hedge/FX/restore and frozen V2/V3 numerical limits are not promoted.
# Current canonical-side artifact guard

[Report](CHRONOLOGICAL_SIDE_GUARD_REPORT.md) qualifies the shared static V4/V5
Python/Rust canonical-side preflight on core9b050c61/sdist26a24f2d/native04:
283pure/44original packets cold per target, four accepted public malformed-side
cases/zero financial owners, one retained earlier quantity refusal. Valid
margin evidence below is reused on exact unchanged financial dependencies.
Legacy V2/V3 reproduction and ordinary allocation/native-margin/partial/async/
general outcomes/restore retain their documented scope.
