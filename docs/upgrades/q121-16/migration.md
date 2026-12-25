# Q121 Candidate Migration And Capability Boundaries

Start with the [execution review fixes](EXECUTION_REVIEW_FIXES.md) for a table of runs to repeat.

## Spent identities across an imported prefix

Pair core and native wheels that both advertise `financial_imported_spent_identities_v1`. Operation and source IDs posted by any earlier owner in the prefix chain are refused in the successor. Give each new report its own IDs; keep the original source only for a linked correction with a later revision. A producer that restarted its numbering at a handoff must continue it instead.
[Rule](../../native_session_checkpoint.md#sealed-modeled-working-order-handoff).

## Recorded report links

V6 matches a recorded fill or correction to its order through the original fill operation. The report's own `source_event_id` may be any number. Reports that were refused only because that number differed from the operation ID now reconcile. A correction must keep the source event of the fill it corrects.

## Package priority at one start clock

Packages that start at the same clock are admitted in `package_id` order, whatever the order of the `plans` tuple. Runs whose tuple was already sorted by ID do not change. If the tuple order carried a priority, renumber the packages.
[Package graph](../q121-11/package_graph_spec.md#policies-and-recovery).

## Margin decisions at one currency unit

Margin is compared in the reporting currency. A shortage counts when it exceeds the smaller of these two amounts:

- half the smallest unit of the currencies the account holds, converted at the current rate;
- `1e-8 + 1e-12·x`, where `x` is the larger of margin and collateral.

Equality passes; one missing unit fails. A priced currency without a balance has no effect. Atomic packages, package borrows and package risk recovery use the same rule; previously rounding alone could refuse a funded package or unwind a funded position. The previous tolerance grew with the account (one part in 10^12), so it could accept a real shortage, and a separate exact check could cancel a close over the last bit of a float. Runs that sit within one unit of a margin limit can change in either direction. Repeat them.

Large accounts follow the same rule. When one unit could vanish in the doubles of an account, margin and collateral are computed again from the integer balances and the decimal prices, with about 32 digits. This covers the gross, tiered and scenario profiles, standalone and pooled. A number of up to 15 digits is read as the decimal you wrote; a longer one is used as stored.

Two cases still lose the unit before margin is judged:

- **An averaged entry price** such as 302/3 has no finite decimal. Its float is wrong by about `9e-16` of the position value.
- **The Binance, OKX and linear venue profiles** compute on doubles. Their rounding is `2^-51` of the balances, gross exposure and margin, added together. For one unit of 0.01 that starts to matter near 2·10^13, for 0.000001 near 2·10^9, and for 0.00000001 near 2·10^7.

If the margin gap is inside that rounding and the rounding exceeds half a unit, the order is refused with `order risk margin gap is below the resolution of the account values`. Orders that only reduce risk are still accepted. Add or remove a little cash, or use a larger currency unit. Previously such an order was accepted, even with one unit missing.

Counts have their own ceiling: one booked PnL above 2^53 units, or a contract worth more than an int64 of units at the top price, ends the run with `Overflow`.

## Additions after an accepted close

On the modeled futures order route with risk enabled, a placement or amendment that worsens the average entry under a working reduce-only close must also fund the close's larger debit. Both reservations commit together. If the cash is missing the addition is refused with `INSUFFICIENT_NATIVE_CURRENCY` and the close keeps its hold. Previously the addition was accepted and the close could be cancelled at its first fill. Cancelling the addition later does not lower the raised hold; the next fill or amendment of the close reprices it.

## Protection after an outside close

A bracket or trailing mandate on a futures instrument can close at most the lots its parent bought that the position still can contain. When another order, an expiry or a liquidation takes the net position below that right, the difference ends for good. Inventory opened later is not touched. A later correction that cancels the outside close does not bring the right back; protect that position with a new order. Runs in which an old exit closed a new position change.

The account keeps one net position. If two mandates on one side share it, an outside close ends their rights only once the position is smaller than a right, because the account does not record whose lots left. Spot balances include inventory without an owner, so this rule does not apply to spot.

The right is compared after every fill, so a close and a reopening in the same nanosecond count in the order they filled. A Client mandate cannot know that another order closed its lots. Its exits are refused with `PROTECTED_LOTS_CLOSED`, once for each target or stop of the same size, and the task ends with that reason when no other child is left. Previously this refusal was `REDUCE_ONLY_NO_INVENTORY`, or the exit closed the new position.

A packet from an older wheel does not record ended rights. If it was taken after both the outside close and the reopening, the restored mandate gets its full right back and can close the new position. Repeat such runs from an earlier cut.

Session packets with an ended right start with `QBTFR001`, `QBTFR002` or `QBTFR003` and carry one extra section. All other packets keep their layout. Older wheels refuse the new names.

## Self-trade prevention without an outside quote

An arriving limit or market order that crosses an older resting order of its account is cancelled with `STP_CANCEL_TAKER` even if the outside book is empty, stale or too far. Previously a GTC order rested across its own order, and an IOC order reported `NO_ELIGIBLE_IMMEDIATE_LIQUIDITY`. No self-trade was ever filled in either version. The separate synthetic STP bundle keeps its own rules, and with bar liquidity the check still needs an eligible bar. The route without a depth book checks when an opportunity arrives.

## Native paid futures expiry correction /148

Use the paired /148 wheels for automatic paid expiry claim correction. Keep the original recorded cumulative order profile across a correction-capable handoff and supply each revision with its original authorization.
[Report](NATIVE_PAID_EXPIRY_CORRECTION_REPORT.md) and [result](native_paid_expiry_correction_result.json).

## Native futures expiry correction /147

Pair the /147 core with the exact /146 native wheel for tested terminal cumulative futures correction with open expiry claims. Supply each revision and its original authorization through the existing recorded V6 stream.
[Report](NATIVE_EXPIRY_CORRECTION_REPORT.md) and [result](native_expiry_correction_result.json).

## Native futures expiry boundaries /146

Use paired /146 wheels to carry audited native expiry state. Attach the original before-bound inputs using the existing FX view. A state-only prefix keeps NAV unavailable. Carry the original settlement or expiry receipt through the corresponding cutoff.
[Report](NATIVE_EXPIRY_BOUNDARY_REPORT.md) and [result](native_expiry_boundary_result.json).

## Native live futures lifecycle /145

Use the paired /145 wheels for detached recorded linear futures. Supply only newly learned product events when a predecessor already registered the fixing, expiry or payment. For a newly learned expiry, preserve its original fixing identity.
[Report](NATIVE_LIVE_PRODUCT_REPORT.md) and [result](native_live_product_result.json).

## Native historical funding /144

Use the paired /144 native and core wheels for historical funding across a detached recorded owner. Keep the original economic, availability and receipt times. Continue old /143 funding packets with the /144 reader.
[Report](NATIVE_HISTORICAL_FUNDING_REPORT.md) and [result](native_historical_funding_result.json).

## Native funding handoff /143

Use paired /143 core and native wheels for detached recorded funding. Omit funding rows already registered and carried by the prefix. A newly learned correction can reference the original payment in the sealed funding state. Retain the original source identities and availability and receipt times.
[Report](NATIVE_FUNDING_HANDOFF_REPORT.md) and [result](native_funding_handoff_result.json).

## Native predeclared atomic corrections /142

Use paired /142 core and native wheels for registered atomic corrections across a recorded owner cutoff. Omit carried groups, batches and their already registered linked authorizations from the successor request. Keep the original recorded risk/profile and provide only new inputs.
[Report](NATIVE_PREDECLARED_ATOMIC_CORRECTIONS_REPORT.md) and [result](native_predeclared_atomic_corrections_result.json).

## Native predeclared report lineage /141

Use paired /141 core and native wheels for inherited individual recorded corrections and cumulative confirmations. Omit the reports already registered and carried by the imported prefix. The successor schedules them at their original availability even when the execution being corrected precedes the cutoff.
[Report](NATIVE_PREDECLARED_REPORT_LINEAGE_REPORT.md) and [result](native_predeclared_report_lineage_result.json).

## Native predeclared market and recorded inputs /140

Use the paired /140 core and native wheels for inherited modeled quotes and original incremental recorded fills. Export the audited prefix at its completed observed cutoff. Omit any quote or report already registered and carried by that prefix. New suffix inputs use their own source identities.
[Report](NATIVE_PREDECLARED_MARKET_REPORTS_REPORT.md) and [result](native_predeclared_market_reports_result.json).

## Native predeclared submission handoff /139

Use the paired /139 core and native wheels for already registered client submissions. Export the prefix at the completed observed cutoff and leave the already registered submissions out of the successor request. The prefix also carries the original modeled response plan. New suffix inputs use their own source identities.
[Report](NATIVE_PREDECLARED_SUBMISSIONS_REPORT.md) and [result](native_predeclared_submissions_result.json).

## Native pending arrival handoff /138

Use the /138 native wheel with the existing core for a sealed V6 pending scheduled order arrival. The modeled path uses the existing working-order handoff capability. Export at a completed observed cutoff. Keep the full-state checkpoint when the predecessor already owns other external submissions beyond the cutoff.
[Report](NATIVE_PENDING_ARRIVAL_HANDOFF_REPORT.md) and [result](native_pending_arrival_handoff_result.json).

## Modeled placement handoff /137

Use the /137 native wheel with the existing /136 core wheel and `financial_imported_modeled_working_orders_v1` for a modeled placement that has reached its native submit state and awaits a declared response. The sealed prefix carries the original command and response.
[Report](MODELED_PLACEMENT_HANDOFF_REPORT.md) and [result](modeled_placement_handoff_result.json).

## Modeled working order handoff /136

Add `financial_imported_modeled_working_orders_v1` to the original modeled V6 terminal-handoff capabilities. Bind the original FX request chain and export `action_prefix_for_import` at a completed cut. Supply exact opening cash, positions, mark/FX clocks, order policy and reservations to the successor. Append later opportunities with new event IDs, source-sequence pairs and liquidity IDs. The native prefix carries the pending amend or cancel.
[Report](MODELED_WORKING_HANDOFF_REPORT.md) and [result](modeled_working_handoff_result.json).

## Modeled terminal receipt handoff /135

Include `financial_imported_modeled_terminal_receipts_v1` and the modeled receipt capabilities when creating the original audited V6 stream. Finalize the cut, attach its original FX request chain with `with_action_fx_basis` and export `action_prefix_for_import`. Carry the exact cash, positions, FX/mark clocks and order profile into the receipt-only successor and pass the sealed prefix as `imported_action_prefix`.
[Report](MODELED_TERMINAL_HANDOFF_REPORT.md) and [result](modeled_terminal_handoff_result.json).

## Modeled action FX conversion /134

Use the qualified /134 core and /133 native wheel pair with the existing V6 modeled receipt capabilities. For this FX profile, include the original typed request sequence and attach its FX observations with `with_action_fx_basis`. Use native spot fills to settle the foreign balance, then finalize at the cutoff when the client receipts are available.
[Report](MODELED_ACTION_FX_CONVERSION_REPORT.md) and [result](modeled_action_fx_conversion_result.json).

## Modeled physical action receipts /133

Pass a V6 action plan and audited typed modeled request with `financial_modeled_action_receipts_v1`, `financial_actual_clock_v2` and `financial_action_receipt_frontier_v1`. Use paired artifacts. Finalize at the desired evaluation cutoff and continue from the original stream checkpoint.
[Report](MODELED_PHYSICAL_ACTION_RECEIPTS_REPORT.md) and [result](modeled_physical_action_receipts_result.json).

## Modeled amendment acknowledgements /132

Use paired wheels with `order_business_amend_responses_v1` and declare `amend_accepted` or `amend_rejected` with the requested revision and actual effect availability and receipt clocks. Keep the response plan sealed at the stream root. Local lifecycle and financial guards apply at effect.
[Report](MODELED_AMEND_BUSINESS_ACK_REPORT.md) and [result](modeled_amend_business_ack_result.json).

## Native maintenance business acknowledgements /131

Use paired wheels with `order_maintenance_business_response_v1` and bind each typed response to one native maintenance event, command, order and revision 0. Keep the referenced maintenance check and response in the immutable stream root. The native engine rechecks risk when the response takes effect.
[Report](MAINTENANCE_BUSINESS_ACK_REPORT.md) and [result](maintenance_business_ack_result.json).

## Modeled business response stream frontier /130

For delayed modeled business responses in a Rust V6 stream, install paired wheels with `financial_stream_business_frontier_v1` and declare the full bounded response plan at the root. Preserve the plan on append and restore. A finite one-shot request retains its response horizon rule.
[Report](BUSINESS_RESPONSE_STREAM_FRONTIER_REPORT.md) and [result](business_response_stream_frontier_result.json).

## Imported direct expiry claim corrections /129

For direct modeled expiry correction, declare the native product authorization and the original raw fill lineage. Use a paired wheel with `financial_imported_position_claim_corrections_v1` to carry a pending correction report across a sealed owner cut. Preserve the appended raw source clock and original claim/payment events.
[Report](IMPORTED_DIRECT_CLAIM_CORRECTIONS_REPORT.md) and [result](imported_direct_claim_corrections_result.json).

## Imported direct position corrections /128

Use `order_raw_correction_authority_v1` for a V6 direct linear correction. Across a sealed owner cut, use a paired native artifact with `financial_imported_position_corrections_v1`. Keep the original fill and replacement identifiers, an explicit source clock for newly appended corrections, and the predecessor correction journal for targets owned by an earlier segment.
[Report](IMPORTED_DIRECT_CORRECTIONS_REPORT.md) and [result](imported_direct_corrections_result.json).

## Imported direct position receipts /127

For a sealed V6 recorded owner with pending direct position-fill feedback, pair the core with a native wheel advertising `financial_imported_position_receipts_v1`. Preserve the actual opening book, original audit pages and request clock. The adapter negotiates the capability when the predecessor contains a pending position receipt.
[Report](IMPORTED_POSITION_RECEIPTS_REPORT.md) and [result](imported_position_receipts_result.json).

## Imported cumulative order handoff /126

Use a paired core and native wheel with `financial_imported_cumulative_order_history_v1` for sealed cumulative V6 linear reductions. Keep the recorded profile, opening holds and original receipt clocks. To retain history after all cumulative orders are terminal, include the capability in the original owner request handshake. If the predecessor still owns a pending raw opening-fill account receipt, use the full-state checkpoint.
[Report](IMPORTED_CUMULATIVE_ORDER_HANDOFF_REPORT.md) and [result](imported_cumulative_order_handoff_result.json).

## Imported settlement dispatch order /125

For recorded V6 imported linear expiry, keep a causal dependency, a later microstep, or the appropriate source sequence when explicit correction and payment share an availability timestamp. The boundary validates the native dispatch order before accepting the inputs. Keep the original receive times for reporting and use the current paired native wheel.
[Report](IMPORTED_SETTLEMENT_DISPATCH_ORDER_REPORT.md) and [result](imported_settlement_dispatch_order_result.json).

## Detached completed expiry correction /124

Use a paired core and native wheel advertising `financial_imported_completed_correction_v1`. Bind the actual predecessor with `with_action_fx_basis()` and carry its `action_prefix_for_import()`. Keep the original order profile, instruments and opening book. Supply the normal recorded revision and authorization event. The settled claim keeps a zero opening balance and the subsequent payment uses its revised sign.
[Report](IMPORTED_COMPLETED_CORRECTION_REPORT.md) and [result](imported_completed_correction_result.json).

## Detached modeled fill correction /123

Use a paired core and native wheel advertising
`financial_imported_correction_history_v1`. Bind the actual predecessor
input chain using `with_action_fx_basis()` and its sealed
`action_prefix_for_import()`. Keep the exact opening book, reservations,
order profile and instrument definitions. Provide the ordinary recorded
revision and its native `authorize_fill_restatement_v3` event. Advance
the original receipt clock and settle the signed remaining claim. The
adapter requires the native capability when the sealed prefix supplies it.
[Report](IMPORTED_MODELED_CORRECTION_REPORT.md) and [result](imported_modeled_correction_result.json).

## Imported working order handoff /122

Use a core and native pair advertising `financial_imported_working_orders_v1`
with `recorded_reports` and a V6 physical-account plan. Bind the predecessor's
original request chain using `with_action_fx_basis()` and pass its sealed
`action_prefix_for_import()` when opening or restoring the successor. Use
its exact terminal balances, position basis and `opening_reservations`,
including reservation IDs, owner, task and currency counts. Keep the order
profile and instrument definitions. Send only new commands and reports from
after the cut. Cancel, amend and expiry already scheduled in the sealed
snapshot continue on their original clocks. Use full-state restore for
working orders outside this profile.
[Report](IMPORTED_WORKING_ORDER_HANDOFF_REPORT.md) and [result](imported_working_order_handoff_result.json).

## Imported terminal order receipts /121

Use the paired `financial_imported_terminal_order_receipts_v1` capability
with `recorded_reports` and a V6 physical-account plan. Bind the exact
predecessor input chain with `with_action_fx_basis`, create
`action_prefix_for_import()`, and pass it at the contiguous opening or
restore. Keep the original native order instrument definitions. Archived
order IDs remain owned by the predecessor. Its published fill and cancel
reports are visible to the successor strategy on the original receive
clock. The /122 capability separately covers the named working-order profile.
[Report](IMPORTED_TERMINAL_ORDER_RECEIPTS_REPORT.md) and [result](imported_terminal_order_receipts_result.json).

## Imported funding and transfer receipts /120

Use a core and native pair advertising
`financial_imported_cash_receipts_v1`. Bind the predecessor's exact
original request chain with `with_action_fx_basis` and pass its sealed
`action_prefix_for_import()` when opening or restoring the successor. Open
at the predecessor's close with its exact actual balances and positions.
The original feedback drives client knowledge and gates outcome completion.
The /121 contract above covers pending receipts from fully terminal orders.
[Report](IMPORTED_CASH_RECEIPTS_REPORT.md) and [result](imported_cash_receipts_result.json).

## Imported pending product payment receipts /119

Use a pair advertising `financial_imported_product_receipts_v1`. Attach
the exact original request chain with `with_action_fx_basis` before sealing
`action_prefix_for_import()`. Open the new V6 stream at the predecessor's
closing time with the sealed actual balances and scope. The owner schedules
the original product payment feedback. The /120 contract above also
covers pending booked funding and transfer receipts.
[Report](IMPORTED_PRODUCT_RECEIPTS_REPORT.md) and [result](imported_product_receipts_result.json).

## Imported pending product claim settlement /118

Use a pair advertising `financial_imported_product_claims_v1`. Seal the
prior finalized V6 result with `action_prefix_for_import()` after its
receipts have been delivered. Carry its exact opening balance and position
vectors into the successor. Submit later `payment` events against the
original `claim_id` with a positive absolute native amount. Keep the prefix
for successor restore and use the original request chain for FX reporting.
[Report](IMPORTED_PRODUCT_CLAIM_SETTLEMENT_REPORT.md) and [result](imported_product_claim_settlement_result.json).

## Recorded correction with foreign claims and imported cash /117

The /116 core and native wheel already support these inputs. Bind the exact
original request or admitted request chain with `with_action_fx_basis`.
For detached continuation, wait for the prior product receipts, seal
`action_prefix_for_import()` and pass that prefix when opening or restoring
the successor. Use full-state durable restore when prior receipts are pending.
[Report](PRODUCT_CLAIM_CORRECTION_FX_REPORT.md) and [result](product_claim_correction_fx_result.json).

## Recorded product claim correction batches /116

Use `OrderExecutionRecordedCorrectionBatchV1` with one `ProductEvent`
of kind `authorize_fill_restatement_v3` for each dependent correction.
Name that event in the member operation's `causation_id` and preserve the
original group order on retries. The typed handshake derives
`order_recorded_product_claim_correction_batch_v1` when an authorization
names a batch member. The audit joins the shared correction event with the
individual authorization and claim-payment receipts.
[Report](PRODUCT_CLAIM_CORRECTION_BATCH_REPORT.md) and [result](product_claim_correction_batch_result.json).

## Recorded linear product expiry and order retirement /115

Use `ProductEvent.kind="expiry_retire_orders_v1"` with the ordinary
`(account, instrument, fixing, pending)` payload when the supplied expiry
also retires that physical owner's outstanding recorded orders. The typed
handshake requires `order_recorded_linear_product_expiry_retirement_v1`.
Authorized pre-expiry corrections retain the expired lifecycle. Keep
the original `expiry` event for historical and separately timed order
lifecycle replay.
[Report](PRODUCT_ORDER_EXPIRY_RETIREMENT_REPORT.md) and [result](product_order_expiry_retirement_result.json).

## Recorded correction batches across orders /114

Use `OrderExecutionRecordedCorrectionBatchV1` when the exchange source
publishes a single correction event spanning multiple cumulative orders.
Each `OrderExecutionRecordedCorrectionLegV1` carries that order's own
through-report witness and revised total. The typed handshake requires
`order_recorded_correction_batch_v1`. Preserve the source leg order on
retry. A shared account publishes its change on its first order receipt.
[Report](RECORDED_CORRECTION_BATCH_REPORT.md) and [result](recorded_correction_batch_result.json).

## Single corrections to working spot reductions /113

Use the existing recorded execution report for an incremental or cumulative
correction. An older cumulative quantity correction still requires
`OrderExecutionRecordedRestatementV2` with the witnessed downstream total.
Require `order_recorded_working_spot_reduction_correction_v1` in the typed
handshake when the run depends on working spot reduce-only reserve resizing.
An unfunded or off-grid remainder rejects the correction atomically.
[Report](RECORDED_SINGLE_SPOT_REDUCTION_REPORT.md) and [result](recorded_single_spot_reduction_result.json).

## Owned spot reduction correction groups /112

A working spot reduce-only sell uses the existing cumulative
`OrderExecutionRecordedCorrectionGroupV1` input. To require support
before starting a typed run, pin
`order_recorded_working_spot_reduction_group_v1` in its handshake.
The corrected book must fund the entire working remainder with the
declared fee and lot grid. A group that exceeds available owned base or
leaves an off-grid remainder is rejected before publishing effects.
[Report](RECORDED_SPOT_REDUCTION_GROUP_REPORT.md) and [result](recorded_spot_reduction_group_result.json).

## Recorded correction groups /111

For several cumulative corrections on one order, use
`quantbt.core.order_recorded.OrderExecutionRecordedCorrectionGroupV1` in
`OrderExecutionBundle.recorded_reports` with a native wheel advertising
`order_recorded_correction_group_v1`. Provide ordered
`OrderExecutionRecordedCorrectionMemberV1` records, the original
quantity-bearing frontier ID, the final total and the actual receipt
clocks. The aggregate receipt exposes the lot and fee effects. The
linked operations retain the member prices.
[Report](RECORDED_CORRECTION_GROUP_REPORT.md) and [result](recorded_correction_group_result.json).

## Recorded cumulative restatement /109

For an older cumulative amount correction, use
`quantbt.core.order_recorded.OrderExecutionRecordedRestatementV2` in
`OrderExecutionBundle.recorded_reports`, with a native wheel advertising
`order_recorded_cumulative_restatement_v2`. Provide the earlier report
identity and actual financial correction, `through_report_id` for the
latest committed quantity-bearing snapshot, and its revised total in
`through_quantity_lots`. Client confirmations retain their own receipt
clocks. Existing V1 inputs keep their schema and request identities.
[Report](RECORDED_CUMULATIVE_RESTATEMENT_REPORT.md) and [result](recorded_cumulative_restatement_result.json).

## Recorded cumulative working correction /108

Pair the current core with a native wheel advertising
`order_recorded_cumulative_working_correction_v1` for the recorded-orders
route. Send the original report ID, cumulative sequence, increasing report
revision, and authoritative financial correction. A later report carrying
the same positive cumulative total can supply a confirmation without a
financial operation. Older economic snapshots accept price and fee changes
when the original fill quantity and cumulative total both remain the same.
[Report](RECORDED_CUMULATIVE_WORKING_CORRECTION_REPORT.md) and [result](recorded_cumulative_working_correction_result.json).

## Recorded cumulative confirmation /107

Use a core and native wheel declaring
`order_recorded_cumulative_confirmation_v1` on the recorded-order route.
A terminal cumulative correction must name the prior actual report, keep
its source sequence and supply a typed financial correction. Reopen an
affected failed replay from a valid checkpoint before the report rejection.
Retain the original audit and restore a prefix containing a new confirmation
with the current wheel.
[Report](RECORDED_CUMULATIVE_CONFIRMATION_REPORT.md) and [result](recorded_cumulative_confirmation_result.json).

## Native immediate match ownership /106

Pair the current core with a native wheel declaring
`order_modeled_immediate_match_ownership_v1` for modeled opportunities.
Restore from before the affected match when a predecessor checkpoint
contains an IOC/FOK fill or cancellation attributed to a different
match event. Keep the original audit for comparison. Compatible
checkpoints preserve their inherited balances and fill work.
[Report](NATIVE_IMMEDIATE_MATCH_OWNERSHIP_REPORT.md) and [result](native_immediate_match_ownership_result.json).

## Outcome scope cash boundary /105

Regenerate affected reports from the original admitted native audit
segments. The core reconstructs starting Available strictly before the
inclusive report timestamp. The baseline can change even when the selected
closes and their lifetime PnL agree with the earlier report. The existing
requirement for positive observed starting Available applies to each
requested window.
[Report](OUTCOME_SCOPE_CASH_BOUNDARY_REPORT.md) and [result](outcome_scope_cash_boundary_result.json).

## Signed outcome accounting /104

Use the updated core to regenerate outcome reports for retained ledgers.
The correction can change net and mean PnL, signed cost subtotals
and win rates where a shared adjustment previously rounded an action to
breakeven. Use the same native wheel and original audit for the supported
audited fill-replay source. Upgrade eligibility for other outcome sources
continues to follow their published profile.
[Report](SIGNED_OUTCOME_ACCOUNTING_REPORT.md) and [result](signed_outcome_accounting_result.json).

## Native modeled opportunity eligibility /103

Use a current core and a native wheel declaring
`order_modeled_opportunity_eligibility_v1` for the modeled opportunity
route or its initially empty native stream. An old pending order can
continue on the new matcher. A historical static quote FOK with a provably
affordable remainder requires a checkpoint from before that match. Preserve
the original historical audit. Dynamic fee and definition histories still
require their own evidence for earlier execution decisions.
[Report](NATIVE_MODELED_OPPORTUNITY_ELIGIBILITY_REPORT.md) and [result](native_modeled_opportunity_eligibility_result.json).

## Native modeled reserve price grid /102

Use a native wheel declaring `order_modeled_price_grid_reserve_v1` for a
modeled order definition whose upper limit falls between tradable ticks. A
checkpoint before affected order admission can continue with the corrected
reserve. If a checkpoint contains a working modeled order with an off-grid
reserve price, resume from a checkpoint before that admission and replay the
original suffix for requalification. Keep the original historical audit.
[Report](NATIVE_MODELED_PRICE_GRID_RESERVE_REPORT.md) and [result](native_modeled_price_grid_reserve_result.json).

## Imported native V6 funding discharge /101

Restore affected V6 imports using the original sealed receipt prefix and
checkpoint. The updated core reads the original exchange dispatch from the
clock already carried by the matching predecessor FX source. The resulting
closed-action window can change. Newly exported receipt prefixes carry the
zero-booking dispatch evidence directly. An older detached prefix missing
both sources needs to be regenerated from the original native result before
its closed-action metrics are available.
[Report](IMPORTED_V6_FUNDING_DISCHARGE_REPORT.md) and [result](imported_v6_funding_discharge_result.json).

## Native V6 rounded-zero funding completion /100

Regenerate affected V6 closed-action reports on the updated core with the
existing native artifact. A zero-booking funding payment can move the
action's completion into a later reporting window. The reporting identity
binds the native discharge event. For this case the existing
`terminal_receipt_dispatch_sequence` field carries the ordered completion
sequence derived from that exchange dispatch. Checkpoints retain their
existing format. This core can still retain the earlier clock in an old
imported prefix. The /101 core reads the predecessor evidence during reporting.
[Report](NATIVE_V6_FUNDING_COMPLETION_REPORT.md) and [result](native_v6_funding_completion_result.json).

## Imported native V6 transfer FX fees /99

Use the updated core with the existing native V6 artifact. Supply explicit
native fee facts on transfer inputs and retain the original observed FX
prefix for non-reporting currencies. The sender pays the fees. The
checkpoint format and native receipt descriptor retain their formats.
[Report](IMPORTED_V6_TRANSFER_FX_FEES_REPORT.md) and [result](imported_transfer_fx_fees_result.json).

## Imported native V6 transfer receipts /98

Use the updated core with the current native V6 receipt artifact. Bind each
opening transfer claim to the sealed predecessor and include its remaining
receivable in the original sender's opening balance. For simultaneous
closures, read the original receipt ordinal from
`terminal_receipt_dispatch_sequence`. The completion sequence also
includes the action's declared reporting order. Checkpoint format is unchanged.
[Report](IMPORTED_V6_TRANSFER_RECEIPTS_REPORT.md) and [result](imported_action_transfer_receipts_result.json).

## Imported native V6 FX fixing lineage /97

Use the updated core with the existing native V6 artifact. An inherited
fixing can now include the original quote event, owner segment, source and
source sequence. Read a quote dispatch ordinal in the clock of its quote
segment. Keep the original sealed FX prefix when restoring a checkpoint or
regenerating a report. The added evidence changes applicable reporting
identities. Checkpoint bytes retain their original format.
[Report](IMPORTED_V6_FX_FIXING_LINEAGE_REPORT.md) and [result](imported_fx_fixing_lineage_result.json).

## Native V6 direct position exit receipts /96

Use the updated core with the existing native V6 receipt capability. The
reporting identity reflects the new direct-exit authority when present.
Native checkpoint bytes and the receipt descriptor keep their existing
formats. Retain the original native journal and receipt frontier when
reading a prior checkpoint.
[Report](DIRECT_POSITION_ACTION_RECEIPT_REPORT.md) and [result](direct_position_action_receipt_result.json).

## Native depth definition epoch /95

Use `order_depth_definition_epoch_v1` on the current native binary. After changing tick or price bands, send an explicit higher-epoch reset before using this depth for new executions. Rebuild rejected historical checkpoints from the earlier valid source state.
[Report](DEPTH_DEFINITION_EPOCH_REPORT.md) and [result](depth_definition_epoch_result.json).

## Native depth quote FOK residual /94

Use the current core and native binary advertising `order_depth_quote_fok_residual_v1`. Rebuild a rejected checkpoint from its prior valid inputs. Historical changing fee or definition schedules still need their own causal audit evidence.
[Report](DEPTH_QUOTE_FOK_RESIDUAL_REPORT.md) and [result](depth_quote_fok_residual_result.json).

## Native modeled immediate match frontier /93

Use the current core and native binary advertising `order_modeled_immediate_match_frontier_v1`. A prior checkpoint with an immediate order working beyond its arrival match or filled at a later timestamp requires rebuilding from an earlier valid checkpoint.
[Report](MODELED_IMMEDIATE_MATCH_FRONTIER_REPORT.md) and [result](modeled_immediate_match_frontier_result.json).

## Native recorded filled-terminal frontier /92

Use the current core and native binary advertising `order_recorded_filled_terminal_frontier_v1`. Keep original chronology for a fill received after completion. Previously booked ambiguous fills require authoritative source evidence before rebuilding a current ledger.
[Report](RECORDED_FILLED_TERMINAL_FRONTIER_REPORT.md) and [result](recorded_filled_terminal_frontier_result.json).

## Owned recorded amendment receipts /91

Retain the earlier reduce-only placement, the owned lot amendment, the accepted revision on each execution and its original client receipt. Use the current core with the native recorded revision capability. The outcome clock follows actual completion and receipt delivery.
[Report](OWNED_RECORDED_AMENDMENT_RECEIPTS_REPORT.md) and [result](owned_recorded_amendment_receipts_result.json).

## Native recorded execution revision frontier /90

Require `order_recorded_revision_frontier_v1` when using the recorded-order acceptance check. A checkpoint with money booked on an uncertified tie requires authoritative source chronology and a new replay before it can serve as a current account.
[Report](RECORDED_REVISION_FRONTIER_REPORT.md) and [result](recorded_revision_frontier_result.json).

## Imported V6 invalidated FX continuity /88

Use a wheel advertising `financial_imported_fx_invalidation_boundary_v1` for a detached V6 root with invalidated FX. Keep the committed opening quote absent and retain the original risk price coverage. Reintroduce the rate through the original causal source.
[Report](IMPORTED_V6_INVALIDATED_FX_CONTINUITY_REPORT.md) and [result](imported_v6_invalidated_fx_continuity_result.json).

## Imported V6 risk policy continuity /87

Keep the recorded risk policy and its quote coverage when detaching a V6 owner. Use the actual native mark and FX observations to update prices. An older checkpoint with a changed opening policy is rejected.
[Report](IMPORTED_V6_RISK_POLICY_CONTINUITY_REPORT.md) and [result](imported_v6_risk_policy_continuity_result.json).

## Imported V6 opening frontier /86

Use a native wheel advertising `financial_imported_opening_frontier_v1`. Successor money events follow the sealed preceding close. Compatible old checkpoints are verified against their original admitted tape and journal.
[Report](IMPORTED_V6_OPENING_FRONTIER_REPORT.md) and [result](imported_v6_opening_frontier_result.json).

## Imported V6 FX source continuity /85

Use the native capability `financial_imported_fx_source_boundary_v1` for an active source history. Resume source-bound checkpoints with the exact original predecessor. Reopen from original authorized inputs when an older packet lacks inherited source provenance.
[Report](IMPORTED_V6_FX_SOURCE_CONTINUITY_REPORT.md) and [result](imported_v6_fx_source_continuity_result.json).

## Imported V6 opening mark continuity /84

Attach the predecessor’s original request before sealing an imported V6 book. Carry exact initial FX and marks through the owner boundary. Provide later prices through their native observations.
[Report](IMPORTED_V6_MARK_OPENING_CONTINUITY_REPORT.md) and [result](imported_v6_mark_opening_continuity_result.json).

## Imported V6 opening FX continuity /83

Attach the predecessor’s original FX basis before sealing a multicurrency V6 import. Copy its terminal quote values, economic and availability stamps, revisions and maximum ages into the successor’s opening frame. Submit later rates as explicit observations. An inherited invalidation requires full-state restore.
[Report](IMPORTED_V6_FX_OPENING_CONTINUITY_REPORT.md) and [result](imported_v6_fx_opening_continuity_result.json).

## Native imported product trading boundary /82

Use the exact audited predecessor when opening or restoring an imported
V6 stream. The native module must advertise `financial_imported_product_boundary_v1`.
The original product cutoff applies across an intervening owner.
[Report](IMPORTED_V6_PRODUCT_PREFLIGHT_REPORT.md) and [result](imported_v6_product_preflight_result.json).

## Native recorded fill restatement after expiry /81

A late recorded fill needs its typed existing report correction and
a same-availability product restatement authorization. Preserve the
original funding and payments, then append actual compensation and receipt facts.
[Report](RECORDED_LATE_PRODUCT_RESTATEMENT_REPORT.md) and [result](recorded_late_product_restatement_result.json).

## ICT V13 limit and TP market readback /80

Replacement BTCUSDT spot and USDT-M data reproduce V3 pre-entry TP at
actual ICT V13 levels. V4/V5 observed-order controls retain the entry
and close only on an eligible later touch. OHLC/OLHC remain declared
paths and can give opposite results on one candle.
[Report](ICT_V13_MARKET_REPLAY_REPORT.md) and [result](ict_v13_market_replay_result.json).

## Native imported V6 foreign debt and causal FX /79

Use the original sealed prefix for imported debt. The current
V6 route qualifies tested native foreign principal and interest
with actual receipt clocks and the original financial definitions.
[Report](IMPORTED_V6_FOREIGN_DEBT_RESTORE_REPORT.md) and [result](imported_v6_foreign_debt_restore_result.json).

## Native imported V6 debt and durable close receipts /78

Use the original sealed prefix for imported debt. The current
V6 route qualifies raw reporting-currency principal and interest
with actual receipt clocks and the original financial definitions.
[Report](IMPORTED_V6_DEBT_RESTORE_REPORT.md) and [result](imported_v6_debt_restore_result.json).

## Native imported V6 root and durable action restore /77

Create the detached predecessor with `action_prefix_for_import()`
and pass the same `imported_action_prefix` when opening and
restoring the audited recorded V6 stream.
[Report](IMPORTED_V6_ROOT_RESTORE_REPORT.md) and [result](imported_v6_root_restore_result.json).

## Native spot liquid owned reduction and restore /76

Spot orders require `order_spot_liquid_owned_reduction_v1`.
Keep the original tape for audit when restore reports a reduction
that exceeded owned liquid base after debt and fees.
[Report](SPOT_LIQUID_OWNED_REDUCTION_REPORT.md) and [result](spot_liquid_owned_reduction_result.json).


## Native revised spot reduce-only funding and restore /75

Recorded spot and with-orders spot corrections require
`order_revised_spot_reduce_integrity_v1`. Retain the original tape and
correct any conflicting ownership or fee inputs before using a revised book.
[Report](REVISED_SPOT_REDUCE_INTEGRITY_REPORT.md) and [result](revised_spot_reduce_integrity_result.json).


## Native recorded spot reduce-only funding and restore /74

Recorded spot reports and recorded spot stream restore require
`order_recorded_spot_reduce_integrity_v1`. Preserve the original input
and supply funded base for the execution and its base-denominated fee.
[Report](RECORDED_SPOT_REDUCE_INTEGRITY_REPORT.md) and [result](recorded_spot_reduce_integrity_result.json).


## Native corrected fills and owned reduce-only integrity /73

Recorded order reports, recorded stream restore and raw correction
with orders require `order_revised_reduce_integrity_v1`. Preserve the
original tape and provide coherent ownership when corrections overlap exits.
[Report](REVISED_REDUCE_ONLY_INTEGRITY_REPORT.md) and [result](revised_reduce_only_integrity_result.json).


## Native V6 imported-product trading boundaries /72

Use the original profile in the trading owner or a full-state restore.
A later contract maturity requires its own instrument identity. V6 validates the
actual archived profile when joining audited owner results.
[Report](IMPORTED_PRODUCT_LIFECYCLE_REPORT.md) and [result](imported_product_lifecycle_result.json).


## Native recorded financial checkpoint integrity /71

The current recorded input stream requires the native capability
`order_recorded_checkpoint_integrity_v1`. Keep the original checkpoint and
its digest for audit. Restore accepts matching recorded financial evidence.
[Report](RECORDED_CHECKPOINT_INTEGRITY_REPORT.md) and [result](recorded_checkpoint_integrity_result.json).

## Load the recorded-order integrity capable native wheel

Current recorded financial orders require a native provider with
`order_recorded_limit_and_reduce_integrity_v1`. Preserve original input and
revision identities. Supply a consistent monetary tape for recorded
reduce-only reports. The partial journal exposes the exact stopped state
when a report conflicts with an accepted price or owned inventory.
[Report](RECORDED_ORDER_INTEGRITY_REPORT.md).

## Bind a recorded partial-exit cancellation

Use the existing static V6 recorded-gross route. Schedule the typed
`OrderExecutionCommand` with `action='cancel'` and the earlier reduce-only
placement's `order_id`. The native owner creates the exact cancellation
receipt after arrival. Keep the original stream request and plan when
restoring pending cancellation or its feedback.
[Report](PHYSICAL_ACTION_PARTIAL_CANCEL_REPORT.md).

## Join audited V6 physical imports

Bind the same V6 plan before each owner starts. Keep a complete prior actual
result and attach its FX source, where applicable, using the original request
or original stream request tuple. Run the static recorded successor with the
exact imported positions and cash. Attach prior results using
`current.with_action_history(prior)` and then attach the successor FX basis.
Open order or carry state requires the original durable stream.
[Report](PHYSICAL_ACTION_IMPORTED_RECEIPTS_REPORT.md).

## Restore opposite physical positions through contractual expiry

Use distinct native accounts with an explicit isolated or pooled gross
profile. Bind V6 to the original audited recorded stream and retain the
actual original requests and clocks for FX.
[Report](PHYSICAL_ACTION_HEDGED_EXPIRY_REPORT.md).

## Use the V6 static dedicated expiry contract

Supply the typed linear product and explicit expiry, the recorded gross
risk configuration with empty command/report rosters, and the original
physical V6 plan. Attach the actual FX basis for foreign settlement.
[Report](PHYSICAL_ACTION_EXPIRY_ADMISSION_REPORT.md).

## Include full linear expiry in the V6 closed-action population

Use the original recorded V6 result and its actual FX basis where needed.
The final product fixing, native close, claim and dispatched account receipt
carry Alpha's exit evidence even when Alpha submits no reducing order.
Native receipts that are pending still keep the action open.
[Full expiry report](PHYSICAL_ACTION_EXPIRY_RECEIPTS_REPORT.md).

## Restore a recorded funded product action

Use `NativeFinancialStreamSessionV2` with `execution_source='recorded_reports'`
and bind the same before-execution V6 plan at restore. Supply original
request prefixes to `with_action_fx_basis` after finalization. A later FX
fill admitted through `append` supplies its actual `FinancialInputClockV2`.
The tested cross and isolated cases are in the
[durable funded product report](PHYSICAL_ACTION_PRODUCT_RESTORE_REPORT.md).

## Native V6 recorded linear futures settlement

A recorded gross-risk request carrying an ordinary linear future product
bundle now requires `order_recorded_gross_linear_product_risk_v1` in its
native handshake. Current typed requests declare it automatically. Keep
actual fixing, expiry and payment events and the original FX clock. Use
the original FX attachment for multi-currency outcome reporting. Expired
unsettled positions report unavailable committed risk.
[Report](PHYSICAL_ACTION_PRODUCT_FUNDING_REPORT.md) and [result](physical_action_product_funding_result.json).

## Historical FX with native V6 receipts

For an audited multi-currency V6 action, attach
`result.with_action_fx_basis(original_request)` to a static replay, or
supply the exact original root and complete appended request tuple for a
finalized recorded stream. A newly appended raw FX conversion requires
`FinancialInputClockV2` in `financial_clocks`. Action timing uses actual
native client receipts. Effective foreign fees use original monetary-root
knowledge. An explicit interval uses the FX quote and Available cash
before its start.
[Report](PHYSICAL_ACTION_FX_RECEIPT_REPORT.md) and [result](physical_action_fx_receipt_result.json).

## Durable V6 action plan on the recorded stream

Supply `outcome_plan=FinancialActionPlanV6(...)` when creating
`NativeFinancialStreamSessionV2(..., execution_source="recorded_reports")`,
and use that same root request and action plan on restore. Both receipt
and actual-clock handshake capabilities remain required, along with the
native correction capability when an authorized revision is included.
Each append includes the complete prior authored roster and the new
horizon or suffix facts. Finalize an actual result before reading
closed-action metrics. The tested stream uses one settlement currency
and disjoint physical action accounts.
[Report](PHYSICAL_ACTION_DURABLE_REPORT.md) and [result](physical_action_durable_result.json).

## V6 recorded linear correction receipts

Keep the receipt/clock handshake and add
`order_recorded_working_linear_reduction_correction_v1` when a V6 input
includes authorized recorded corrections. The exact original order and
physical owner must be present. The current native book provides the
effective corrected PnL and fee, and V6 uses the last received obligation
for the action terminal boundary. Static same-currency scope applies.
[Report](PHYSICAL_ACTION_CORRECTION_REPORT.md) and [result](physical_action_correction_result.json).

## Explicit V6 action scope

A V6 native audit result supports
`result.closed_outcomes(start_ns=<integer>, end_ns=<actual result horizon>)`.
Read the independent `closed_action` population. Its terminal-receipt
selection includes both bounds and preserves full-lifetime PnL and fees.
Use an original result observed at the desired end for its independent
open and closed rosters. The interval's baseline is reconciled native
Available cash immediately before its start.
[Examples and scope limits](PHYSICAL_ACTION_SCOPE_REPORT.md).

## Opt in to native action completion at client receipt

For typed audited static ordinary recorded linear exits in one settlement
currency, use `FinancialActionPlanV6` as the endpoint's `outcome_plan`.
Preserve the existing required capabilities and include
`financial_actual_clock_v2` and `financial_action_receipt_frontier_v1` in the
`FinancialExecutionRequestV1` handshake. Declare disjoint physical accounts
with `FinancialActionScopeV1` and omit the package label. V6 uses the native
receipt and causal dispatch sequence for the terminal boundary, and the
selected horizon for observation and report availability. Historical V2
results retain their original completion semantics. The before-execution
V6 contract currently covers complete-lifetime results.
[Contract, tested inputs and timing](PHYSICAL_ACTION_RECEIPT_REPORT.md).

**Recorded working corrections with native cross and isolated margin /57, 28 November 2026 UTC.**
[Report](RECORDED_WORKING_MARGIN_REPORT.md), [result](recorded_working_margin_result.json) and [admission](RECORDED_WORKING_MARGIN_ADMISSION.md).
Use `RecordedOrderRiskObservationPlanV1` from `quantbt.core.order_risk_observations`
as `risk_observation_plan` on the ordinary recorded `OrderExecutionBundle`.
The named controls use `admission="model_proposal"`. Provide gross isolated profiles or
exact `CrossMarginRiskProfileV1` members in `initial_risk`. Final native
`risk_summary()` uses that policy with the committed frame. For durable
execution, create and restore with `execution_source="recorded_reports"`.
The typed request requires `order_recorded_gross_risk_v1`.

**Native working linear correction without an original hold /56, 28 November 2026 UTC.**
[Report](WORKING_LINEAR_NO_HOLD_CORRECTION_REPORT.md), [result](working_linear_no_hold_correction_result.json) and [admission](WORKING_LINEAR_NO_HOLD_CORRECTION_ADMISSION.md).
Require `order_recorded_working_linear_no_hold_correction_v1` in the
typed financial handshake. Bind corrections to the original incremental
report. An empty native resource list represents zero hold. The
corrected position determines whether a real new reserve is required.

**Imported native action history with actual FX /55, 28 November 2026 UTC.**
[Report](IMPORTED_ACTION_FX_HISTORY_REPORT.md), [result](imported_action_fx_history_result.json) and [admission](IMPORTED_ACTION_FX_HISTORY_ADMISSION.md).
Attach the exact original FX source to each prior result with
`with_action_fx_basis`. Pass those results in order to
`current.with_action_history(...)`. Attach the current original typed request
or its exact finalized stream request chain using `with_action_fx_basis`.
Keep exposed cash and pending receipt clocks separate from completed outcomes.

**Native working linear reduction corrections /54, 28 November 2026 UTC.**
[Report](WORKING_LINEAR_REDUCTION_CORRECTION_REPORT.md), [result](working_linear_reduction_correction_result.json) and [admission](WORKING_LINEAR_REDUCTION_CORRECTION_ADMISSION.md).
Require `order_recorded_working_linear_reduction_correction_v1` in the
financial transport handshake for the recorded Rust orders route. Supply
the original report and operation identity with the incremental correction,
and use `recorded_reports` for the stream and its restore. Read original
and revised financial audits together. Use native settlement counts for
price PnL, fees and the current hold. The named scope uses an active hold
and an ordinary reduce-only linear position without configured margin.

**Explicit native OHLCV closeout in source windows /53, 28 November 2026 UTC.**
[Report](EXPLICIT_BAR_SOURCE_WINDOW_CLOSEOUT_REPORT.md), [result](explicit_bar_source_window_closeout_result.json) and [admission](EXPLICIT_BAR_SOURCE_WINDOW_CLOSEOUT_ADMISSION.md).
In the existing native chronological callback owner, pass an explicit
`BarInputPolicyV1` at construction with `start_bar` and select the chosen
`LiquidationCloseoutV1` or `LiquidationCloseoutV2`. V2 requires actual
declared shared candle capacity and its retained fill ledger. Keep source
calendar and economic policy fixed through append or restore. Finalize
the input stream before requesting completed outcomes. Inspect
`window_start_bar` alongside the report-local liquidation index and the
absolute timestamps on system orders.

**Native package spot conversion outcomes /51, 28 November 2026 UTC.**
[Report](OWNED_SPOT_CONVERSION_REPORT.md), [result](owned_spot_conversion_result.json) and [admission](OWNED_SPOT_CONVERSION_ADMISSION.md).
Use `FinancialActionPlanV5` when a sequential native spot package
actually trades and discharges intermediate currencies. Declare its
original package ID and account before execution and across restore.
Start with reporting-currency cash and charge trading fees in that
currency. Read `closed_outcomes()["closed_action"]` and check that
`source.schema` is `quantbt.financial-action-source.v7`. A package
that draws another package’s currency lacks owned outcome authority.
The direct spot plan V4 continues to publish its source-v6 report.

**Owned native spot package outcomes /50, 28 November 2026 UTC.**
[Report](OWNED_SPOT_PACKAGE_ACTION_REPORT.md), [result](owned_spot_package_action_result.json) and [admission](OWNED_SPOT_PACKAGE_ACTION_ADMISSION.md).
Pass `FinancialActionPlanV4` as `outcome_plan` to the existing audited
Rust orders endpoint. Declare one `FinancialActionScopeV1` per actual
`package_id` and specify that package’s physical account in `accounts`.
Use the same immutable plan at stream admission and restore. Read
`result.closed_outcomes()["closed_action"]` and check
`source.schema == "quantbt.financial-action-source.v6"`. Open packages
expose no realized action net. Source v6 uses actual client receipt time
for its terminal boundary. V3 remains available for prior disjoint
reports. Shared reporting-currency cash and separate package ownership
are supported here. General FX, margin and imported action state remain OPEN.

**Committed FX for native financial stream risk /49, 28 November 2026 UTC.**
[Report](COMMITTED_STREAM_RISK_REPORT.md), [result](committed_stream_risk_result.json) and [admission](COMMITTED_STREAM_RISK_ADMISSION.md).
For a native audit stream with committed V2 order risk, require
`financial_stream_committed_risk_report_v1` in the financial transport
handshake. Keep the diagnostic template and its age limits through append
and restore. Update the report horizon as before and deliver new prices
through causal carry events. Use `native.risk_summary()` and verify
`actual_price_basis="committed_carry_prices_v2"`. Older providers refuse
the capability before construction.

**Native chronological callback source windows /48, 28 November 2026 UTC.**
[Report](NATIVE_BAR_SOURCE_WINDOW_REPORT.md), [result](native_bar_source_window_result.json) and [admission](NATIVE_BAR_SOURCE_WINDOW_ADMISSION.md).
For an audited V4/V5 stream in a fresh-flat source subwindow, pass
`bar_input_policy=BarInputPolicyV1(maximum_bars, maximum_market_cells)`
when constructing the existing `RustReactiveSessionAdapter` with its
prepared source, explicit `start_bar` and optional `end_bar`. Restore with
the exact same original constructor inputs and caller schema. Schedule
commands and interpret callback bars in absolute source coordinates.
The native input status reports committed work in window-local coordinates.
For completed trade reporting, retain the fill ledger, request executed
outcomes and finalize all admitted inputs.

**Native working spot quantity corrections /47, 28 November 2026 UTC.**
[Report](WORKING_RECORDED_QUANTITY_REPORT.md), [result](working_recorded_quantity_result.json) and [admission](WORKING_RECORDED_QUANTITY_ADMISSION.md).
To require working quantity corrections on ordinary incremental recorded
spot orders, add `order_recorded_working_spot_quantity_correction_v1` to
the existing financial transport handshake. Bind the correction to the
original report and financial operation. Use `recorded_reports` for durable
creation and restore. A corrected quantity can change available funds and
the live reserve at exchange availability. A new hold that lacks native
spendable funds fails atomically. Read the distinct received and revised
audit views for the original and amended result.

**Recorded working-order spot correction /46, 28 November 2026 UTC.**
[Report](WORKING_RECORDED_CORRECTION_REPORT.md), [result](working_recorded_correction_result.json) and [admission](WORKING_RECORDED_CORRECTION_ADMISSION.md).
For ordinary recorded spot fee/price corrections while the order is still
working, require `order_recorded_working_spot_correction_v1` in the existing
financial transport handshake. Use the original typed recorded correction
and matching order revision. Only same-quantity corrections with exact
current reservation continuity qualify. Use `recorded_reports` for both
creation and restore. Read original and revised audit separately.

**Native spot FX at actual execution /45, 28 November 2026 UTC.**
[Report](NATIVE_SPOT_FX_REPORT.md), [result](native_spot_fx_result.json) and [admission](NATIVE_SPOT_FX_ADMISSION.md).
Use `with_action_fx_basis` on the existing native audit orders result
with its exact original request. For a restored recorded stream choose
`execution_source="recorded_reports"` at construction and restore, then
supply the complete original request tuple after finalization. Read fees
at original native execution clocks. Missing or stale original FX still
makes that explicit view unavailable.

**Native chronological stream trade outcomes /44, 28 November 2026 UTC.**
[Report](BAR_STREAM_OUTCOME_REPORT.md), [result](bar_stream_outcome_result.json) and [admission](BAR_STREAM_OUTCOME_ADMISSION.md).
For closed-trade reporting on an owned native V4/V5 bar stream, construct
the existing Rust callback owner with `capture_executed_outcomes=True`
and the account currency. Begin inputs as before. Restore with the same
capture setting, currency and original root. Process all admitted bars,
finalize inputs, then use the normal memory-audit report. The emitted
position episodes use native execution facts. Action authority remains
explicit in its own contracts. See the local report for supported profiles.

**Observed FX for native package outcomes /43, 28 November 2026 UTC.**
[Report](PACKAGE_ACTION_FX_REPORT.md), [result](package_action_fx_result.json) and [admission](PACKAGE_ACTION_FX_ADMISSION.md).
Use `FinancialActionPlanV3` with the existing audited Rust orders endpoint
for disjoint sequential client packages. Call
`result.with_action_fx_basis(original_request)` on a static result. For a
finalized durable stream supply the exact ordered original request tuple.
Read closed-action PnL and win rate after settlement and terminal client
knowledge. Foreign cost roots need actual native dispatch evidence. Static
imported histories continue to require `FinancialActionPlanV2`.

**Native delayed maintenance reduction /42, 28 November 2026 UTC.**
[report](NATIVE_MAINTENANCE_LATENCY_REPORT.md), [result](native_maintenance_latency_result.json) and [admission](NATIVE_MAINTENANCE_LATENCY_ADMISSION.md).
For modeled delayed maintenance use the existing `maintenance_check`,
the audit orders route and committed gross V2 risk. Set the usual
`OrderExecutionProfile.submit_latency_ns` for the modeled delay and require
`order_maintenance_latency_v1` from the selected native provider.
Continue to read the original request and arrival reports. At arrival the
engine can reject the old maintenance authority with
`MAINTENANCE_MANDATE_CHANGED`. A valid IOC can end without a fill when no
current opportunity qualifies. Existing immediate checks use their original
capability. Use local artifacts and refer to the current custody receipt.

**Observed action FX after financial restore /41.**
Call `result.with_action_fx_basis((root_request, first_append, ...))` on the
finalized audited financial stream result. Pass the complete typed requests
in their admitted order, including the original root used for restore. The
same API accepts the original single typed request for ordinary audit replay.
The report derives observed FX costs from native operation and price clocks.
See the exact artifacts and controls in the [scope report](RESTORED_ACTION_FX_REPORT.md).

**Native immediate maintenance reduction /40.**
Use the exact local native/core pair in the [scope report](NATIVE_MAINTENANCE_IOC_REPORT.md).
Import `maintenance_check` from `quantbt.core.order_maintenance` and include
each explicitly authorized decision in the existing `CarryBundle`.
Use `OrderRiskObservationPlanV2`, native modeled incremental orders and
zero submit latency. Bind a physical linear position, a lot cap and a
limit price. A check can send an IOC only at its declared availability.
Older native artifacts reject the required capability before constructing
an owner. Preserve the original request and artifact for historical replay.

**Native linear split settlement reserve /39.**
Use the exact native artifact in the [scope report](NATIVE_SPLIT_SETTLEMENT_REPORT.md).
The existing requests use a cash bound that accounts for per-fill rounding
when a modeled order closes linear inventory. The changed available balance
can affect competing transfers and order admission. Use the recorded artifact
and original checkpoint chain to reproduce earlier pending orders.

**Native linear close-order reservation /38.**
Use the exact local native artifact in the [scope report](NATIVE_CLOSE_RESERVE_REPORT.md)
with the existing event-driven orders request. A modeled resting sell that
closes a linear long can hold more settlement currency until it fills,
cancels or expires. Pending native funds can affect transfer admission and
subsequent cash availability. Keep the original native artifact and checkpoint
chain when reproducing earlier results.

**Opt-in native cross gross margin /37.**
[Report](POOLED_CROSS_HEDGE_REPORT.md) and [result](pooled_cross_hedge_result.json).
Import `CrossMarginRiskProfileV1` from `quantbt.core.risk`. Assign the same
explicit pool ID to the intended physical account members in
`OrderExecutionBundle.initial_risk`. Use the existing
`OrderRiskObservationPlanV2`. Keep the ordinary gross template for the isolated
counterpart. Use the same orders, execution clocks and native funding when
comparing the two. Use the recorded exact local artifact for each replay and
the original root request and SHA to restore a checkpoint.

**Independent gross risk admission /36.**
Use the exact local native artifact in the [scope report](NATIVE_MARGIN_RISK_SCOPE_REPORT.md)
for the corrected working-order and stale FX checks. The existing opt-in
committed-price V2 request shape is unchanged. For exact reproduction of the
earlier orders and books, choose the earlier tested native artifact. A package
with independent accounts and one cross-margin owner still requires a separate
declared collateral and settlement contract.

**Financial stream action ownership /35, 28 November 2026 UTC.**
[Report](STREAM_ACTION_OWNERSHIP_REPORT.md), [result](stream_action_ownership_result.json) and [admission](STREAM_ACTION_OWNERSHIP_ADMISSION.md).
Opt in by passing the existing `outcome_plan` to
`NativeFinancialStreamSessionV2(root_request, outcome_plan=plan)`.
When restoring, pass the same original root request, plan, full checkpoint SHA
and caller codec. A plan cannot be attached using a later request or suffix.
After admitting the intended scope, use `result(finalize=True)`. Order and
financial obligations still determine whether an action is closed. Earlier
chunks have no available closed-action population.

The corrected reserve reporting reads existing audited native books. The
order-level reserve ownership witness changes the report identity when reserve
rows exist. Keep original reports when reproducing the old acceptance run.
Legacy OHLCV endpoints and ordinary portfolio close-target keep their existing
default contracts. CI and release are separate.

**34 live-risk/protection local candidate:** [report](LIVE_ORDER_RISK_V2_REPORT.md)
and [result](live_order_risk_v2_result.json) bind core3765a489/native17c0ea9c41b.
Keep ordinary defaults; opt in with `OrderRiskObservationPlanV2` and a declared
initial gross risk request for current mark/FX composition. Opt into protective
handoff with `AlgorithmBracketV2` from `quantbt.core.order_algorithms`; its fields
match the absolute bracket but its kind/identity are `bracket_handoff_v2`.
This V2is an algorithm contract version, distinct from frozen legacy OHLCV2/V3.
Old native wheels refuse the new capabilities before an owner; no fallback.

Create a new request/study identity when changing policy. The old parallel
bracket can have its TP cancelled by STPwhile an entry remains; its old result
is retained. Native local commands use local clocks. For venue delay on a native
policy, declare `OrderBusinessResponsePlan`; client policies retain profile
submit/cancel/amend latency plus report receipt. Exit liquidity must exist after
the required ACK, and partial entry/cancel races use cumulative actual fills.
Actual-fill/trailing/adaptive and general conditional profiles are not certified
by this absolute static handoff. Keep their explicit current boundaries.

Financial stream restore accepts only the known original root and whole trusted
checkpoint SHA, not a root preloaded with admitted suffix. Carry caller bytes
unchanged and inspect inherited/physical suffix counters. Native17cbinds V2setup
`as_of` to `started_at`, so extending the report horizon preserves immutable
source events. Prototype17bV2checkpoints keep their exact archived producer and
are not silently rewritten into17c. Earlier V1/ordinary/bar contracts retain
identities. Clean4to20roots qualify bounded horizon continuation only; broader
new input, imported ownership, general margin/hedge/FX/actions remain OPEN.
No CI/release/default promotion; require34terminal custody before adoption.


**33 durable callback candidate:** [report](BAR_CONTROLLER_RESTORE_REPORT.md) and
[result](bar_controller_restore_result.json) use753package inputs/750Python/
3resources with exact unchanged native16c. Existing fixed-tape/default calls keep
their contract. Opt in through `checkpoint_bar_inputs` and the fresh-owner
`restore_bar_inputs_checkpoint` factory on RustReactiveSessionAdapter. Supply
only the original known full-source start0 root, identical economics/retention,
caller schema and trusted original whole-packet SHA256; restore returns explicit
caller bytes. Do not preload appended inputs, resubmit queued orders or replay
the inherited prefix. QBTBS001 alone is not a Python-controller snapshot.
The graph is bounded and allowlisted; caller alpha serialization remains caller
owned. Nonzero windows, broader outcome/action/margin/async/FX/hedge composition
remain OPEN. Read terminal custody before adoption; no CI/release/default change.

**32 callback input candidate:** [report](BAR_CONTROLLER_CONTINUATION_REPORT.md)
uses746core with exact retained native16c. Existing fixed-tape calls keep their
contract. Opt in on a pristine full-source start0 callback owner with
`BarInputPolicyV1`, then append an exact-prefix `PreparedMarket` and its V4/V5
chronology with an expected generation. Retained paths/source maps and pending
orders continue in the same native account. Process all admitted bars before
common result reduction; input finalization does not close positions/actions.
Disable fixed-input automatic outcome/ambiguity capture for this surface.
Nonzero callback stream windows and complete durable Python/alpha restore remain
OPEN; native QBTBS001 bytes alone do not restore that controller. Live capacity
progress accepts a missing optional outcome prefix count while automatic outcome
facts still refuse it. Require32installed/cold and terminal cleanup custody;
no general margin/async/FX/hedge certification, default promotion, CI or release.

Native bar-input candidate31 uses [745core/native16c](BAR_STREAM_NATIVE_BINDING_REPORT.md)
through FullReactiveSessionCore. Configure before arming; use local native bar
coordinates inside the explicit prepared source window. Append keeps exact old
bits/calendar/path/capacity. QBTBS001 restores admitted inputs and driver state
from the known original root, with caller1MiB separate from driver4MiB. Both this
route and immutable QBTSC003 now refuse invalid scalar readouts before publication.
Wire fields remain compatible for valid packets; use retained historical artifacts
to reproduce the recorded invalid-packet failures. Inspection does not establish
root or action authority. High-level callback input/report extension and general
outcome/restore/margin/partial/async/FX/hedge remain OPEN. No default/release change.

Opt-in StreamV2 now uses the [743core/native15 pair](FINANCIAL_STREAM_DRIVER_REPORT.md)
after its29terminal custody receipt. Import `NativeFinancialStreamSessionV2`
from `quantbt.backends.financial_stream_adapter`. Supply an audited financial
request and explicit CarryBundle clock budget, including an empty bundle when
appropriate. Declare `execution_source` before construction; native liquidity
and recorded order reports cannot mix.

Use `append(full_request, expected_generation=..., financial_clocks=...)`;
new raw facts require `FinancialInputClockV2` from
`quantbt.core.financial_stream_before`. Preserve prior inputs and source IDs.
The generation comes from the owned stream state, not the request list order.
`result()` observes a completed chunk without finalizing observations;
`result(finalize=True)` explicitly prevents future input. Pending callbacks
continue through the existing received-only advance/submit interface.

Persist `checkpoint(caller_schema=..., caller_state=...)` bytes with their full
SHA256. `NativeFinancialStreamSessionV2.restore(root_request, packet,
expected_sha256=..., caller_schema=...)` returns the restored controller and
opaque caller bytes. The original known root suffices; do not declare future
suffix inputs in it. Root policy/source must match. Caller state is immutable
bytes<=1MiB, separate from4MiBdriver metadata. V2bindings retain actual native
admissions; they do not fabricate V1before-original or action membership.

Existing native14consumers retainQBTFC001and refuse this descriptor. Do not send
QBTFC002to old byte methods; keep historical artifacts for historical state.
General outcome/restore, OHLC/controller input continuation and native margin/
partial/async/FX/hedge remain OPEN. NoCI/release/default promotion.

Current26AMEND migration: use the exact core/native pair in [report](EVENT_QUANTITY_AMENDMENT_REPORT.md).
New quantity means remaining executable leaves on the actual target instrument.
Below-lot/minimum edits reject atomically; reducing minimum waiver is explicit.
Reprepare requests; FullSessionV3bytes cannot import older ABI states. Keep old
artifacts for exact history. General capabilities remain OPEN; noCI/release.

Current25requested-lot migration: install the exact paired core/native artifacts
from [report](REQUESTED_QUANTITY_BOUNDARY_REPORT.md). Reprepare all cached
chronological requests; do not reuse old native intrabar cores. Requested
quantities use a bounded-ULP floor; historical epsilon-based helpers/legacy
results remain reproducible in their old contract. Typed target dummy quantities
do not define the real target. New FullSession state isQBTSC002/schemaV2;
old checkpoint bytes require the exact old artifact and cannot resume in13.
General outcome/restore/native capabilities remain OPEN. NoCI/release.

The [capacity request example](capacity_closeout_example.py) prepares an explicit
V4static linear-perpetual request without executing finance. Existing users keep
their selected profile. For continuing modeled liquidation select
`LiquidationCloseoutV2` in `AccountConfig`, declare `CandleFillCapacityV1` on the
V4/V5chronology, and retain `audit`/`memory`. Native12is required for Rust; an old
binary refuses the new descriptor. Pending horizon inventory/debt is a valid
result and must not be relabeled flat/settled. The capacity budget belongs to
each physical isolated/cross account independently. See the report below for the
exact certified pair and retained capture failure; installing source alone does
not replace the shared native environment.

**Continuing capacity closeout / current:** [report](CAPACITY_CLOSEOUT_REPORT.md)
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

Current native V5 and actual closeout require the committed ingress witness,
in addition to the existing clock/owned/closeout descriptors. A matching0.4.4
version string does not qualify an older wheel. Use the exact local artifacts
and installed-origin manifest named above. Retired historical consumer sites
require fresh installation from preserved distributions before execution.
Frozen legacy results remain available for reproduction; selecting V4/V5 is a
new declared simulation, not recovery of the unknown historical tick path.

**Current working-trigger hardening:** [report](NAUTILUS_TRIGGER_AUTHORITY_REPORT.md)
joins705core1f19c09c/sdist3c68df06/native04,2025pure and409originals cold per
target. Existing opt-in owned stop profile uses the native working trigger;
activation events retain both `original_trigger` (effective at activation)
and `submitted_trigger`. Policy repricing already used cancel/replace; no
historical matching defect was established by these controls. Defaults and
Python V4/V5 static linear perpetual certification keep their existing scope.
General outcome/restore/native margin/async/FX/hedge remain OPEN; noCI/release.

**Current full execution readback:** [report](CROSS_ENDPOINT_READBACK_REPORT.md)
keeps705core1d29195f/sdistf8bec5ab/native04, with1533fresh pure per source/
target and403original packet paths in the current union. No default or
numerical legacy migration; native03originals keep their original scope.
Use explicit V4/V5 and the opt-in owned native stop policy below. General
native margin/async/FX/hedge/outcomes/restore remain OPEN; terminal required.

**Current native owned-stop opt-in:** [report](NAUTILUS_LATCHED_STOPS_REPORT.md)
joins705core1d29195f/sdistf8bec5ab/native04,756pure/55originals cold per
target. Select `NautilusCandleExecutionV2(...,
stop_market_activation='persistent_native_market_v1')` for generated owned
GTC stop-loss continuation with actual native cancel ACK and market IOC
children. Default `guard_unsupported_residual_v1` and historical prefixes stay
unchanged. Failed `persistent_native_trigger_v1` is unsupported. Pending
horizon remains open; standalone/general async/native margin/FX/hedge/restore
and whole16.7/16.8remain OPEN. No default migration; require named terminal.

**Current corrected/funded report migration:** [report](FUNDED_REVISION_REPORT.md)
joins705coree58d4e99/sdist6871231b/native04. On complete static linear native
audits, `closed_outcomes()` composes current revised episodes with observed
funding rights, including corrected quantity. This is a current accounting
lens, not an earlier knowledge-horizon strategy replay. Missing original
opening-operation/side membership remains unavailable. Native execution,
margin/defaults and historical V2/V3 reproduction are unchanged.729pure and
46original packets cold per target plus named terminal custody qualify scope;
order-phase/product/import/FX/restore and broader native margin remainOPEN.

**Current installed pair:** [report](SIX_EXECUTION_FINAL_REPORT.md) /
[result](six_execution_final_result.json), core91ab77ad/native9e29b7ef.
Explicit V4/V5 Python/Rust and typed conditional portfolio/adaptive/owner routes
are installed-qualified; prior transport-pending paragraphs are historical.
Use explicit timestamp-role migration for V2/V3; use actual-fill/owned DCA when
protection must follow actual VWAP. Static retirement retains planned-ladder TP.
Terminal custody and preserved general outcome/performance limits stay explicit.

**26November actual Rust source:** [report](RUST_OWNED_SOURCE_REPORT.md) adds
explicit Rust with the exact owned-execution descriptor. Use V4 for effective
open or `CloseIngressOHLCV1` for close after funding/standing orders.
`PortfolioConditionalV1` uses `backend='native_event', native_backend='rust'`.
Old native wheels without descriptors refuse; version0.4.4alone is insufficient.
Local nativef793c9b2/ELF354a06c0 is verified; core/installed acceptance follows.
Legacy migration requires an explicit timestamp role; stored V2/V3/static DCA
histories do not become chronological.

**26November quantity/close Python source:** [report](QUANTITY_LEGACY_SOURCE_REPORT.md)
introduces `CloseIngressOHLCV1` through the existing event facade. Standing
orders traverse declared OHLC/OLHC; new commands enter only after close funding/
risk and standing orders. Explicit Python is required until native transport
is qualified. V2/V3/V4 historical bundles/defaults are unchanged.

```python
from quantbt import QuantBTEndpoint, migrate_legacy_order_commands

migrated = migrate_legacy_order_commands(
    commands, close_index,
    source_contract="event_lifecycle_v2_next_bar_close",
    timestamp_role="observed_close",  # use effective_bar_label for effective orders
    opening_ns=tuple(opening_ns), path="OLHC",
)
endpoint = QuantBTEndpoint.event_driven_chronological(
    chronology=migrated.chronology, input_mode="orders", backend="python",
    use_funding=False, qty_step=.001, min_qty=.001,
)
```

V2 selects V5 close ingress; V3 selects V4 open ingress. Observations schedule
the next label; already effective labels are preserved. The helper retains
source commands/calendar and initial/outside dispositions. It does not infer
arbitrary legacy signals or migrate static DCA protection automatically. Choose
`DcaGridSpec(cycle_policy="owned_actual_fill_v2")` with explicit reference/
quantities for actual-owner VWAP protection. Conditional portfolio explicitly
accepts open/close profiles. Internal compiled score must receive the same
instrument/quantity keywords as audit; compiling commands alone loses the
lattice. Source controls are separate from pending current artifact/installed
and native/final acceptance.

**26November Nautilus source:** [owned execution](OWNED_NAUTILUS_SOURCE_REPORT.md)
requires explicit `NautilusCandleExecutionV1`, typed owners/protection,
Nautilus1.230.0, opening clocks/path, finite quote pulses and a financed price
ceiling. Native fees/lot/currency apply. Generic bar and old DCA policies do
not migrate automatically. Source controls are separate from pending current
wheel/sdist/installed qualification; Rust/legacy/final composition remain OPEN.

**26 November Python source:** [owned adaptive and conditional portfolio](OWNED_ADAPTIVE_SOURCE_REPORT.md)
adds explicit `OwnedProtectionV2`, `CandleFillCapacityV1`, and
`portfolio_execution=PortfolioConditionalV1(...)` with backend native_event/
native_backend python. Ordered migration uses complete OHLCV, declared opening
clocks and OHLC/OLHC path. Bar-close targets execute from next open, units are
sized from actual eligible equity/price; no implicit old close-result equivalence.
Partial capacity is a predeclared scenario. Earlier wheel/native qualifications
do not contain this source; installed/backend gates stay OPEN. Legacy historical
results keep their old model until an explicit migration is selected.

**DCA cycle and portfolio beta successor:** choose explicit Python V4 and
`DcaGridSpec(cycle_policy="cancel_pending_on_exit_v1")` for static cycle retirement.
Supply a predeclared reference and quantities; missing-price close fallback,
notional sizing, legacy clocks and Rust/Nautilus are refused for this policy.
Base-fill activation, exit-to-flat cancellation and future-group refusal do not
implement adaptive actual-VWAP TP or separate campaign inventory. Defaults stay
`static_legacy`. See [execution example](../../conditional_execution.md).

`native_portfolio` now reports `allocation_contract=beta_neutral_two_sided_v2`
for beta-neutral allocation. Non-equity one-pole beta demand previously retained
half its exposure; it now becomes flat, matching the existing equity kernel.
With both poles present, zero-beta legs are retained. Old recorded accounts
keep their original results; do not reuse them for these corrected branches.
Accepted exposure after lot/tradability/margin constraints needs its own check.
The [general portfolio design](../../portfolio_execution_upgrade.md) remains
OPEN beyond the named [continuation](DCA_CYCLE_PORTFOLIO_REPORT.md).

Latest [conditional/portfolio audit](PORTFOLIO_CONDITIONAL_AUDIT_REPORT.md)
qualifies core wheel/sdist-derived8a2f0507 with unchanged native496e22f3 for its
named local profiles. The older4fca/581887cohorts below retain their own original
scope. Shared facade inputs now reject when the selected route does not consume
them; pass None for unselected arguments. Unknown intrabar roles reject; use
`stop_value`, `take_profit_value` and `trailing_value`, and do not combine an
explicit intent with a shadowed signal/column source. Legacy V1 OrderIntent
does not implement V3/V4 clocks; migrate to lifecycle commands explicitly.
Current351pure/14exact-request preparations per isolated target join retained
ef42financial cohorts by exact preflight-only AST/662unchanged member proof;
these are not new financial runs on the replacement pair. Replay/funding
tapes, explicit intrabar funding schedules and basket/hedge inputs also enforce
route ownership. DCA sizing aliases emit the legacy ladder warning.

Portfolio targets are close executions without TP/SL/limit/stop matching.
`native_vectorized` portfolio accepts only longshort and uses sequential
symbol-order admission; other allocation transforms need `native_portfolio`.
Supply complete high/low ranges and choose sizing explicitly: `unit` is scaled
by allocation/first price, while supported `target_units` is literal units.
Read the [public execution guide](../../conditional_execution.md) before
comparing portfolios or upgrading DCA. Static safety orders can reopen inventory
after TP/SL even under V4; `ConditionalProtectionWarning` can refuse such a plan.
Legacy DCA's same-bar-exit flag does not certify ordered liquidation risk.

## Pair And Installation

Candidate core1.2.1 requires native0.4.4 on the existing supported Linux/glibc
x86_64 CPython3.11-3.13 marker. This local lane certifies only its actual
CPython3.12 wheel. Remote builds/consumers and public-index installation are
NOT_RUN, not implied by changing a version string. Do not retag or upload the
old0.4.3 artifacts under a new filename. Public installation remains native-first
after separately approved qualification and publication.

The core import remains `quantbt`; distribution metadata uses `quantbt-engine`,
not `quantbt`. The native distribution is `quantbt-native` and internal extension
`_quantbt_native`. User strategies need no new native import. No global setting
silently upgrades every existing account/endpoint into a native-currency run.

## Supported Contract Selection

The [TP/limit audit](TP_LIMIT_MATCHER_AUDIT_REPORT.md) confirms that the frozen
V2/V3 unordered event model can report a same-bar TP from extrema before a
limit entry. Core version changes alone do not replace a caller's hardcoded
V3. The new `UnorderedOHLCVWarning` supports refusal before account creation;
default reports expose `ohlcv_execution_assumptions_v1` and distinguish modeled
paths from observed order. These diagnostics do not repair V3's financial
sequence or alter its reproducibility contract.

For explicit orders or object callbacks select `event_driven_chronological`
with actual opening clocks and close-labeled data. `profile="audit"` owns
report_level/reactive_kernel_mode; omit those low-level overrides on this
facade. Numeric/sparse V4 remains unsupported and rejects; use the supported
object callback route explicitly. Existing bar/strategy timestamp labels,
session cutoffs and expiry boundaries need their own verified data contract.
Do not infer duration across gaps or reinterpret open-labeled data as closes.
V4 can legitimately change fills/PnL from V3; old reference outcomes remain
historical. Market-entry brackets do not supply limit-entry behavior.

For new OHLCV work use the explicit chronological constructors described in
[OHLCV execution](../../ohlcv_execution.md). `event_driven_chronological`
requires a typed opening-clock/path request; `intrabar_bracket_chronological`
requires OHLC/OLHC and defaults to audit with no terminal flatten. Both reuse
existing owners. Legacy V2/V3 and intrabar factories retain their old defaults;
package version alone does not select corrected chronology. Missing episode or
async-action authority stays unavailable. Current installed qualification is
scoped by the [matrix](OHLCV_EXECUTION_MATRIX.md), not a blanket artifact claim.

The [outcome/accounting successor](OUTCOME_ACCOUNTING_COMPLETION_REPORT.md)
qualifies core wheel/sdist-derived4fca78ba with native496e22f3 (actual ELF86ed2710)
on local CPython3.12. Audit Python chronological event and reference/Numba
brackets now use committed facts for automatic `closed_outcomes_v1`; score or
incomplete capture stays unavailable. The native optional capability
`financial_revised_audit_v1` adds separate revised metadata/page getters without
changing the original as-observed getters. Older native artifacts keep their
older correction boundary; the version label alone does not grant the capability.

`NativeFinancialReplayResult.closed_outcomes(start_ns=..., end_ns=...)` selects
closures from complete retained lifetime, at its original knowledge horizon.
`with_outcome_history(...)` explicitly joins supported plain static imported
segments after units/balances/basis/cost continuity checks. It is not durable
financial restoration or generic funded/order/corrected owner composition.
Declare `FinancialActionPlanV1` through `outcome_plan=` before financial execution
to request one whole-request campaign's actual async completion/cost reporting.
No plan means no invented action membership. See [usage](../../outcome_accounting.md)
for unavailable boundaries. To reproduce earlier reporting select its retained
exact artifact pair and contract explicitly; do not relabel old artifacts or
mix new correction-authority claims with an older native. No global default
router or public installation promotion accompanies this local adoption.

The candidate adds read-only APF `sample_coverage()` / `research_warnings()`
projections and `plot(view="coverage")`; existing plot routing stays unchanged.
Normalized panels add bounded `worst_periods` and `drawdown_reporting` fields,
so their serialized identities/cache payloads legitimately change. Original
returns, flow unitization, risk estimators and financial accounting do not.
Do not compare a new whole-panel identity with an old one as proof of changed
PnL. Missing/ambiguous duration clocks remain unavailable; independent segments
are not stitched. See [exact output/units](../../diagnostics/APF_REPORTING_VIEWS.md).

| Surface | Authority and evidence boundary |
|---|---|
| Existing bar targets, pct-equity and portfolio | Preserve their own sizing, clock, gross-cross/netting and backend policies; not silently migrated to native-currency economics |
| Explicit financial request | Rust `run_financial_account_v1`, native-currency balances/debt/claims, declared schema-versioned carry/product/risk/order/liquidity/algorithm/package components |
| Arbitrage/portfolio family facade | Uses actual supported typed family request; not independent-equity sums, universal atomicity or calibrated venue margin |
| Generic callback | Python strategy policy; the declared native financial/execution authority remains separate from callback-language ownership |
| Existing WFO/Mode4/Mode5 | Original schedule, sampler, selector, scientific metric IDs, account continuity and information-right contracts remain; the financial scorer is a separate explicit version |
| Native-currency financial WFO provider | Explicit `FinancialWfoProviderV1` builds actual requests with opening/closing/daily-grid and nominal economics identity; independent diagnostic accounts versus one carried deployment owner. Mode2 and diagnostics-first financial Mode5 reject; an ordinary financial request/envelope does not activate this route |
| APF | Read-only retained account evidence and exact external-flow boundary valuations; no default score, capital or allocation change |
| Canonical plots | Optional retained-fact projection, lazy Matplotlib, actual domain units/availability and additive keyword-only options; no execution replay |

See actual public examples in
[folder/frames APF](../q121-13/folder_and_frames_examples.py),
[APF contribution](../q121-14/public_example.py),
[completed endpoint exports](../q121-15/public_example.py) and installed
consumer receipts indexed by this phase. These are public synthetic qualification
controls, not private alpha economics or live venue profiles.

The [financial WFO contract](../q121-16-3/financial_wfo_contract.md),
[bounded route tests](../q121-16-3/BOUNDED_QUALIFICATION_REPORT.md) and
[current original public-report control](FINANCIAL_ORIGINAL_PUBLIC_WFO_REPORT.md)
have distinct evidence scopes. Missing/stale marks, FX or flow boundaries remain
invalid; terminal NAV is not a path. Finite nominal contract support does not
certify arbitrary carried-order policies or independent OOS economics.

## Handshake Distinctions

Actual financial transport checks callable native execution, independent component
schema versions and core/native product compatibility. The current exact native
candidate exports `q121_boundary_descriptor`; its declared capabilities include
`financial_envelope_v1` and `package_parent_control_v1`. The reader accepts the
supported financial-only `FinancialExecutionRequestV1`/strict mapping or the
explicit component-direct route, not arbitrary canonical execution requests.
Presence of the descriptor or the0.4.4 label does not grant an undeclared
capability, component combination or account model.

A missing descriptor still raises `SCHEMA_HANDSHAKE_REQUIRED` at the boundary
check; mismatched versions, missing required capabilities and unsupported
financial components retain their distinct pre-mutation rejections. Never
manufacture a descriptor in Python to make an older artifact appear compatible.
The [final applicability report](FINAL_APPLICABILITY_REPORT.md) binds this
correction to the current reader source, exact artifact and saved installed
handshake; it does not certify a universal execution-envelope interpreter.

## Atomic Package Parent Controls

Opt in with `quantbt.core.package_execution.PackageExecutionBundleV2` (schema 2)
and its required `parent_controls=PackageParentControlPlanV1(commands=(...))`.
The plan and immutable `PackageParentCommandV1` records are in
`quantbt.core.package_parent_control`. Existing `PackageExecutionBundle` V1
fields/serialized shape and requests without parent controls remain unchanged.
The core1.2.1/native0.4.4 candidate requires the explicit native capability
`package_parent_control_v1` as well as compatible component schemas; version
labels alone do not establish support. Missing capability rejects before account
allocation. Controls bind only to `sim_account_atomic`, `modeled_native_spread`
or `modeled_rfq`; unsupported ordinary package profiles reject.

- `action="cancel"` carries no `target_total_units` and stops only the unfilled
  remainder when effective; a request is not an effective cancellation.
- `action="replace_total"` supplies a positive `target_total_units`: TOTAL 8
  after 5 physically matched leaves 3, not 8 additional or 8 remaining. A TOTAL below
  actual matched units rejects rather than clipping or rolling back fills.
- Parent revision starts at 0; `new_revision` must equal `expected_revision + 1`.
  Stale revisions reject. Logical `command_id` retries require identical economic
  payload and preserve first effect/receipt clocks; transport `event_id` rows
  remain separate charged work, not a fresh budget.
- Declared `economic_at`, `available_at` and `received_at` are request-source
  clocks, not native effectiveness or acknowledgement. Effectiveness checks
  actual committed matches; client-locus planning uses delivered knowledge,
  waiting for its parent acknowledgement and outstanding attempt receipts.
- Replacement cannot revive a physically completed, canceled or terminal parent.
  Committed late feedback updates known matched units once, without resurrection
  or overwriting a newer disposition.
  Superseded queued attempts cannot commit money, consume quotes or clear a
  newer active token. Fills, fees and consumed quote/resource debits persist;
  amendments/retries do not reset attempts, steps, capacity or deadline.

This is parent quantity/cancellation control, not arbitrary graph, account,
price, margin or recovery-policy replacement. `sim_account_atomic` remains FOK;
modeled spread/RFQ quotes are not observed venue-native liquidity. The
[native checkpoint](ATOMIC_PARENT_NATIVE_REPORT.md) and
[source preparation](ATOMIC_PARENT_PUBLIC_PREPARATION_REPORT.md) have separate
bounded scopes. Actual public financial controls and affected final core/APF
artifact/installed proof are tracked under the
[installed admission](ATOMIC_PARENT_INSTALLED_QUALIFICATION_ADMISSION.md) and
[current acceptance scope](CURRENT_ACCEPTANCE_STATUS.md); do not infer them
from an earlier source checkpoint.
No auto-router, venue parity or default promotion follows.

## APF Fixed-Capital Model Risk

Full research JSON adds `analysis.allocator.capital_risk` with schema
`quantbt.apf_fixed_capital_risk.v1`; Markdown shows its status and, when `VALID`,
totals and signed components; otherwise it gives a reason. It is attached to the frozen
allocator fit, not every APF result or the reduced `public=True` disclosure.
Original dimensionless `analysis.allocator.risk`, covariance, weights, returns
and selection policy are unchanged; this view scales that existing model once.

Capital C is `APFMandate.initial_capital`, fixed opening model capital in the
matching declared risk/return currency, not current NAV or inferred account cash.
Variance and `variance_components` scale by C squared in currency squared;
volatility and `volatility_components` scale by C in currency per model interval.
`interval_ns` is the declared analysis frequency; `annualized=False`.
Component order is `allocator.fit.run_keys`; negative hedge contributions are
retained, not clipped. They are model contributions, not guaranteed hedge safety
or additive drawdown attribution.

Missing capital/interval or mismatched risk/return currencies produce
`UNAVAILABLE` with a reason, not implicit FX or zero risk. Nonpositive model
variance retains `UNDEFINED_ZERO_VARIANCE`: `volatility` and
`volatility_components` are undefined; variance components remain available.
`INVALID_NUMERIC_OVERFLOW` / `INVALID_NUMERIC_UNDERFLOW` leave monetary-risk
cells null, not Inf/NaN or fabricated zero. This is not realized PnL attribution,
VaR/ES, collateral, executable allocation or a confidence interval. The
[source report](ACCEPTANCE_RISK_METRIC_CLOSURE_REPORT.md) does not replace
source-matched core artifact and installed APF/report qualification.

## APF Research Choice Registration

The optional `APFResearchRegistration` from `quantbt.diagnostics.apf` freezes
the original recipe, mandate and baseline. Pass it as `research_registration`
to the existing `.apf` research route, or use CLI `--research-registration`.
No option means unchanged default JSON/cache/numerical behavior.

Declared post-outcome revisions receive `EXPLORATORY_POST_OUTCOME_REVISION`;
unknown access remains `CHRONOLOGY_UNVERIFIED`. Private JSON/Markdown retain
the registered/current choice comparison and materiality; reduced public JSON
does not expose private registration/baseline/prior-result details. This is
caller-supplied chronology, not authenticated preregistration, independent OOS,
full-procedure qualification or automatic deployment permission. See the
[contract and example](../../diagnostics/APF_RESEARCH_REGISTRATION.md).
Old artifacts do not acquire this new option merely because their version
labels match; final source/installed qualification must bind the new module.

## Current Declared Risk And Causality Scope

The optional `APFRiskComparisonV1` passed as `risk_comparison` to
`QuantBTDiagnostics.prepare_returns` or `.apf` qualifies archived pre-period
capital/gross-exposure observations. Missing/different sizing remains explicit
and can block unstandardized contribution. This does not rescale raw returns,
infer exchange leverage, or make equal gross ratios equal market risk. Omitting
the option preserves prior output/cache behavior. See the
[exact input/clock/unit contract](../../contracts/apf_risk_comparability.md).

Current causal qualification includes caller-owned received-closed-bar refits
and seeded native slicing with in-process pause/interleaving. This adds no new
built-in adaptive WFO schedule or durable financial checkpoint. Refit namespace
is caller metadata, not automatically a market-state event. Existing WFO mode,
sampler, Ridge and activation contracts remain unchanged.

The [current local handoff](FINAL_COVERAGE_AND_CI_READINESS.md) supersedes older
handoff summaries for current coverage only; original receipts remain historical.
R05 is still INCONCLUSIVE, and remaining mandatory coverage is not waived.

## Numerical Correction (Retained Reporting Repair)

In reporting-only exact TWR, positive finite unit NAVs can produce a quotient
that underflows float64 to zero. Previously this could report a null log return
or raise at full redemption. The candidate uses a log-difference fallback only
for that positive underflow branch. Ordinary quotient/log bits, raw accounting,
fills, fees, objective, Ridge, sampler and WFO methodology are unchanged. Negative
NAV remains a real loss; the correction does not clip bankruptcy or invent NAV.
Corev1 artifacts predate this repair; Corev3 and its sdist-built wheel certified
that earlier numerical source. Those receipts remain historical, not certificates
for later execution/report changes. The [final producer admission](FINAL_CORE_ARTIFACT_ADMISSION.md)
registers current-source wheel/sdist qualification without rewriting old receipts.

## Actual-fill DCA protection

Use `cycle_policy="actual_fill_vwap_v1"` with explicit Python V4, predeclared
entry reference/quantities and percentage TP/SL to track accepted entry-fill
VWAP and quantity. For1@100+1@99, protection is quantity2 and TP102.485 at3%,
with fees separately deducted. Refused safety fills do not enter the anchor;
flat exits retire pending safety orders. Audit retention supplies actual closed
outcomes; score does not invent omitted episode facts.

This option requires the [current qualified artifact pair](ADAPTIVE_DCA_FINAL_ACCEPTANCE_REPORT.md).
Older1.2.1 version labels alone do not prove support. External lifecycle/foreign
inventory conflicts refuse. Keep raw results before rendering; use a new
group identity for a later cycle. It is not general adaptive/partial-liquidity
execution, Rust/Nautilus support or per-strategy inventory segregation.
Legacy/V2/V3/static defaults retain their declared risks, and portfolio targets
still have no TP/limit matcher. No default router or release promotion occurs.

## Rollback And Limits

Before using a newly selected artifact, rerun its exact-pair imports and
contract-specific smoke. A rollback selects the previously approved full pair
and the matching data/profile/request contract; it does not rewrite accounting
facts or make Q121 requests compatible with an older reader. Keep original
failed receipts, source hashes and product-version mismatch rejection tests.
This local phase performs no deployment or automatic default promotion.

Do not claim isolated collateral, simultaneous hedge inventory, venue-exact
liquidation, hidden queue priority, observed RFQ access, inverse order matching,
arbitrary full-WFO recovery, fsync/OS-crash survival or economics beyond the
corresponding qualified tuple. Synthetic/observed/calibrated statuses remain
separate. Q121-15's27 inconclusive benchmark comparisons remain inconclusive.
# Strategy margin source migration

Select [StrategyMarginPlanV1](../../strategy_margin.md) explicitly on existing
`orders`/Python V4/V5 backtest/simulate to compare isolated and cross accounts.
Capital must sum to endpoint capital; choose `mode='both'` for both results.
Use the new explicit actual-fill liquidation policy for this model; omission
keeps historical zero-equity termination. Legacy V2/V3 remains reproducible;
new chronology verification uses explicit V4/V5. New704-source installed proof
is pending; broader native/general outcome/restore limits remain in the
[source report](STRATEGY_MARGIN_PAIR_REPORT.md). No default migration occurred.
# Current installed strategy margin

The [installed704-member pair](STRATEGY_MARGIN_INSTALLED_REPORT.md) now
qualifies the explicit `StrategyMarginPlanV1` route:core0cba96d5/sdist14d4771f/
native04,273pure and43original packets cold per target. Use `mode='both'` on
existing Python V4/V5 orders backtest/simulate. Historical697consumers may be
retired by the named host gate; reinstall their retained artifacts before any
rerun. No implicit default/legacy numerical migration or CI/release occurred.
# Canonical side on the current guarded pair

[Current704-member pair](CHRONOLOGICAL_SIDE_GUARD_REPORT.md):core9b050c61/
sdist26a24f2d/native04;283pure/44original packets cold per target. Pass canonical
`OrderSide.BUY`/`SELL` in V4/V5 commands; malformed values are refused before
accounts, including sign-bearing objects that could encode the wrong side.
Existing valid inputs and financial results are unchanged. Owner chooses
frozen V2/V3 reproduction and explicit V4/V5 new verification; this guard does
not rewrite legacy compiler/numerics. Prior0cba96d5consumer sites may be retired
by exact reviewed custody; reinstall retained artifacts before historical rerun.
# Native package closed-action source V3

Select `FinancialActionPlanV3` for one actual client sequential trade package per
disjoint physical action account. V2 package IDs remain labels. V3 validates
ownership before execution and requires native obligations and received terminal
reports for closure. Unsupported algorithm/hedge/recovery/package compositions
refuse; no endpoint default changes. Current739core pairs with exact native14.
See [API and evidence](PACKAGE_ACTION_AUTHORITY_REPORT.md). Named package process
continuation requires the same complete immutable request and an explicit caller
codec; general append/restore remains OPEN.

The final V3 report uses `quantbt.financial-action-source.v5`: net PnL is
unavailable for an open package until native completion. This replaces the
initial V4 display of open quote-cash spend as realized PnL; original V4 reports
are retained. Missing/non-exact order schema is unavailable. The reporting
policy is part of source/cache identity. Financial execution remains unchanged.
# Engine bar-input continuation /30

[QBTBS001](OHLC_INPUT_CONTINUATION_REPORT.md) is an engine-source opt-in contract
for exact prepared OHLC/calendar/capacity extensions and root-only restoration.
It does not replace QBTSC003 or QBTFC001/002. Installed native15/current Python
endpoints do not expose it; the qualified public pair remains29. Do not use input
finalization as an outcome/action completion signal. General outcome/restore and
native margin/partial/async/FX/hedge remain OPEN. No default/release promotion.
