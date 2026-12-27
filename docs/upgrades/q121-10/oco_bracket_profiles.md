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

### When the market is halted

A triggered exit is not sent while its own actor knows that the market is
halted. It is sent at the first reopened book that actor sees, and the wait uses
none of `maximum_actions`. A Client controller can still send orders that reach
the venue before it hears about the halt, from the market feed or from the
refusal of its own exit. After such a refusal it waits for a book that is newer
than the refusal. Bracket and trailing mandates cannot be
combined with the synthetic depth STP bundle, which admits ordinary lot orders
only; the engine refuses that configuration before the first event. Inverse
instruments likewise do not support protective algorithm orders: protective
policies stamp child orders with `OrderTimeInForceV1::Gtd`, which inverse
admission rejects, so `algorithm_guards.rs` refuses inverse protective mandates
before any entry mutation.

### When a stop has no free lots

On the [client bracket example](../../../tests/q12116/test_partial_tp_commitment_gap.py),
three of five entry lots fill and TP sells one of three. Fill-OCO keeps
the other two lots committed to TP. A stop signal at t21 requests
cancellation of the entry remainder. No stop child exists to cancel.
An executable price of 85 at t26 cannot sell those two lots through the
stop. The TP can still fill later at 111.

Under trigger-OCO the controller also requests TP cancellation at t21.
It takes two time units to cancel and two more to submit the stop after
the cancellation report. With feedback delay zero or one, the stop can
reach the t26 opportunity. With delay two or three, it needs later liquidity.
Inspect the child IDs and receipts before attributing an exit to a stop.

Canceling a child alone can cause the owning algorithm to issue another
child while its mandate remains active. The [funding and expiry example](../../../tests/q12116/test_funded_stop_release.py)
shows how to check this across a disconnect. A protective GTD stays fixed
on retries. A rejected expired retry leaves the position open.

### When a triggered TP remains unfilled

In the generic trigger-OCO profile, a TP can win the trigger and then
remain working without a fill. While that family owns the trigger and
all TP fills are zero, a stop crossing alone cannot preempt the working
TP. The position can remain exposed through the end of the replay.

The [controller](../../../rust/crates/quantbt-engine/src/orders/algorithms_v1/protection.rs)
can rearm protection for residual inventory once all existing stop children
are terminal and either a TP has filled at least one lot or every TP child
is terminal. Check the protection revision and the cancel receipts before
counting lots available to a new stop. Each bracket owns its own state.
In the CL688 two-bracket replay, a one-lot TP fill rearmed the first
bracket. The second bracket still held three lots with a working TP and
no stop exit. This example covers the generic simulator profile only.

### Parent changes and protective retries

With a partly filled entry, the remaining bid or ask can still be working
when a client stop reaches the matcher. If self-trade prevention cancels
the stop with `STP_CANCEL_TAKER` while the parent cancellation is outstanding,
the algorithm waits for terminal entry knowledge before retrying the stop.
It includes entry fills received during cancellation and deducts actual
exits and outstanding commitments. It cannot reuse a canceled trade
opportunity as a guaranteed fill. In the [worked examples](../../../tests/q12116/test_protection_after_parent_change.py),
10 entry lots and 4 TP lots leave 6 lots to sell. One more entry lot
before the cancel takes effect increases the remainder to 7. A new stop
still needs eligible liquidity.

`RecordedAlgorithmOrderBundleV2` with `ActualFillBracket` accepts original
fill facts. It rejects corrections to parent and child reports at ingress.
For historical revisions use the [ordinary recorded order contract](../q121-08/public-order-contract.md)
with explicit source reports for each reduction. This route validates the
recorded quantities. It does not generate an attached TP/SL pair from them.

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

### Rejections that repeat in active protection

QUANTITY_MINIMUM, NOTIONAL_MINIMUM, QUANTITY_MAXIMUM, PRICE_BAND,
UNBOUNDED_ORDER_PRICE and NO_TRADABLE_PRICE_IN_BAND depend only on the order
itself and the instrument definition. After one of these terminal rejections, the
actor suppresses the same leg and order style (including limit ticks) at every
size the rule refuses too: the same or a smaller size after a minimum, the same
or a larger size after a maximum, any size after the others. It checks the
received reports of all children in that role. Another size or quantized limit
can be submitted, and so can the same order once its actor knows a newer
instrument definition than the one that refused it. A Client that reads a
refusal after it already received the newer definition sends the order again.
A definition that repeats every rule of the one before it, fees included, is not
newer in this sense. One that changes any rule costs one more action if it
still refuses the exit, so leave room in `maximum_actions` when definitions
change often. The definition itself does not wake the task: the next price,
report or timer does.
A fresh quote alone does not reset this policy. A rejected profit target
does not consume the free lots earmarked for other exits. The OCO winner
and cancellation rules still apply.

If a triggered stop cannot place the residual and every child has
terminated, the task reports Incomplete with MINIMUM_CHILD_REMAINDER after a
minimum and REFUSED_CHILD_REMAINDER after the other rules. The task has ended
then; a later definition does not restart it.
While its actor knows of a market halt the task waits instead. If the market
never reopens it ends at the deadline with DEADLINE_INCOMPLETE.
A market exit needs an upper price band: with `upper_price_ticks=None` it is
refused with UNBOUNDED_ORDER_PRICE and the position stays open, although a limit
entry is accepted. Set the band before you use a market stop.
PROTECTED_LOTS_CLOSED is also final and is reported under its own name: another
order, an expiry or a liquidation already closed the lots of this mandate.

A Client controller that has not heard of a partial outside close can ask for
more lots than its mandate still owns. While another exit of the mandate is
resting, the venue refuses that order with `pending reduce-only completion
requires path-dependent sizing`; it does not shrink it. The refusal repeats as
described above and the remaining lots stay open. Use a Native mandate when
other orders can close the same lots.

Read the open lots and working quantity separately. The position remains
on the account until an actual exit. An entry or sibling still working
can change the free quantity.

Rejections that can clear, such as an expired child, missing funds or inventory
committed to another order, are retried until `maximum_actions`. With zero
latency these retries share one clock, and each takes about three microsteps.
The default `CarryBundle.max_microstep` of 64 covers a budget of 22 for one
bracket. A larger budget can end the run with the error
`generated order causal batch`. Raise `max_microstep` or lower
`maximum_actions` in that case.

For a bracket, `known_working_count` measures working entry demand.
A fully filled entry can have zero working demand while its exit is active.
Read `known_open_protection_lots` for open exposure and
`known_exit_committed_lots` for lots committed to exit children.
`known_virtual_protection_lots` tracks activation and can stay positive
after a stop is rejected. Inspect the exit order rows and their working
flags to check whether an exit is actually resting. Compare native state
at execution time and client knowledge at report receipt separately.
