# Bracket And OCO Profiles

Contract source: [owner freeze](contract-freeze.md),
[guide13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13).
Runtime authority is the existing native financial/order session, not the old
structured-order compiler or the specialized OHLC intrabar kernel.

| Profile | Activation/knowledge | Cancellation | Limits |
|---|---|---|---|
| Generic incremental / client | Actual received entry lots | Siblings cancel after fill, through configured latency | Pending commitments persist; no simultaneous shared spot reservation |
| Generic terminal / client | Full fill or terminal partial entry received | Explicit fill- or trigger-OCO variant | Terminal child state is not original parent completion |
| Generic modeled native | Same quantities at exchange-local frontier | Explicit modeled local transitions | Not a venue-native payload or effective-date certificate |
| Effective-dated attached venue profile | Requires qualified venue revision, product/account eligibility and source fixture | Must follow that exact profile | NOT_CLAIMED in Q121-10 current candidate |

Virtual guards are not executable resting orders. Eligible protective lots
derive from actual entry execution and committed exit budgets. Triggered stop
quantity, committed stop/TP quantities and still-waiting protection are separate.
An OCO trigger is never recorded as a fill. Reduce-only admission remains with
the actual account; independent policy targets do not create isolated inventory.

For fill-OCO, a stop trigger does not retroactively cancel a working TP. If all
eligible lots are committed to TP, stop execution waits. This is a disclosed
model limitation, not continuously reserved stop protection. After partial TP,
residual protection may re-arm through explicit reconciliation/revision; pending
cancel amounts never become reusable early. A rejected cancel or amendment
does not pretend protection successfully moved.

The virtual-guard model is deliberately not normalized into optimistic attached
venue behavior. Historical OKX references in the immutable guide are a research
dependency, not verified current native mappings in this phase. Hidden reserve,
joint shared-protection reservations and venue-specific account eligibility are
not asserted by generic Rust execution.

Run-specific amounts, first divergent events and actual accounting checks belong
to the phase's source-bound receipts and canonical public traces. Downstream
package atomicity, full family integration and installed/render qualification
remain Q121-11/12/15/16 responsibilities, not unit-only completion here.

## BAR1M after a partial take-profit

Suppose a cash-spot bracket buys ten lots at 95, targets four lots
and sells one at 106. Three lots remain committed to the TP. The next
minute opens at 88, beyond the stop trigger at 92 and the sell limit
at 91. The first eligible recovery to 91 can sell at most six lots.
A stop fill requests cancellation of the remaining TP. When the native
account confirms cancellation, the bracket evaluates the uncommitted
inventory again at that cursor.

On the modeled one-tick path, if price now reaches 92 and at least
three lots of capacity remain, the new child sells three at 92.
If only one lot remains, two stay protected. If the path turns down
at 91 and never revisits the limit, all three stay protected. Neither
cancellation nor the creation of a child consumes market liquidity.

Replay historical inputs from before the stop when comparing revisions.
An older run could leave the released inventory without a new stop
until another decision event. Historical ledger entries remain as recorded.
