# Public Policy Examples

Q121-10 source candidate, not a published-package or venue certificate. The
installed native module must advertise `ORDER_ALGORITHMS_SCHEMA_VERSION=1`.
An older wheel fails explicitly; no hidden Python callback implementation is
substituted. Follow the phase report for the exact locally tested artifact.

## Ownership And Locus

Use the existing `QuantBTEndpoint.event_driven` financial-order route. Every
policy runs through the existing Rust `CarrySessionV1`, admission, liquidity,
fees, reservations and financial ledger. There is no policy-owned account.

`locus="client"` is a Rust controller consuming received client facts, not a
Python strategy translation. `locus="native"` is a generic modeled exchange-local
controller, **not** a claim that a venue offers this order type or payload.
Native commands are local after initial arrival; client commands incur the
declared submit/cancel/amend latencies. Arbitrary `on_order_event` user code
remains Python and receives only eligible facts through the unchanged strategy
route. Native parent loops do not require a Python callback per quote/reprice.

## Complete BBO Fixture

This executable synthetic fixture buys five BASE lots at the actual ask100,
not the requested limit as an invented fill. Times are integer nanoseconds;
price/quantity quantums and native-currency quantums are separately declared.

```python
from quantbt import QuantBTEndpoint
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialPrice, FinancialReplayRequest,
)
from quantbt.core.liquidity_execution import (
    LiquidityExecutionBundle, LiquidityExecutionEvent,
    LiquidityExecutionLevel, LiquidityExecutionProfile,
)
from quantbt.core.order_algorithms import (
    AlgorithmBbo, BboReference, ExecutionAlgorithmBundle, ExecutionAlgorithmTask,
)
from quantbt.core.order_execution import (
    OrderExecutionBundle, OrderExecutionCommand,
    OrderExecutionInstrument, OrderExecutionProfile,
)

reference = BboReference(same_side=False, level=1, offset_ticks=0,
    maximum_age_ns=1000, resolve="decision")
place = OrderExecutionCommand(command_id=100, order_id=100, task_id=77,
    revision_id=1, action="place", account=0, symbol=0, side=1,
    style="limit", price_ticks=100, tif="gtc", demand_unit="lots",
    demand_count=5, reduce_only=False, post_only=False)
task = ExecutionAlgorithmTask(policy_id=1, profile_revision=1, locus="client",
    starts_at=2, submit_at=2, deadline_at=90, maximum_actions=32,
    command_id_base=1000, template=place, policy=AlgorithmBbo(reference=reference))
book = LiquidityExecutionEvent(event_id=1, source_id=71, source_sequence=1,
    economic_at=1, available_at=1, received_at=1, symbol=0, epoch=1,
    sequence=1, kind="snapshot", levels=(
        LiquidityExecutionLevel(side=1, price_ticks=99, lots=10),
        LiquidityExecutionLevel(side=-1, price_ticks=100, lots=10)))
orders = OrderExecutionBundle(
    profile=OrderExecutionProfile(revision=1, maximum_orders=32,
        maximum_reports_per_order=64, maximum_commands_per_callback=8,
        submit_latency_ns=0, cancel_latency_ns=0, amend_latency_ns=0,
        feedback_latency_ns=0),
    instruments=(OrderExecutionInstrument(symbol=0, definition_revision=1,
        kind="spot", base=1, quote=0, price_quantum="1", quantity_quantum="1",
        minimum_lots=1, maximum_lots=1000, minimum_quote_notional_count=0,
        lower_price_ticks=1, upper_price_ticks=1000),),
    liquidity_bundle=LiquidityExecutionBundle(
        profile=LiquidityExecutionProfile(revision=1, model_id=1,
            fidelity="synthetic", maximum_age_ns=1000, maximum_levels=10),
        events=(book,)),
    algorithm_bundle=ExecutionAlgorithmBundle(tasks=(task,)))
price = lambda value: FinancialPrice(value, 0, 0, maximum_age_ns=1000)
request = FinancialReplayRequest(accounts=(0,),
    currencies=(FinancialCurrency("1"), FinancialCurrency("1")), operations=(),
    as_of=100, reporting_currency=0, fx=(price(1.0), price(100.0)),
    opening_balances=((0, 0, (20000, 0, 0, 0, 0, 0, 0)),),
    retention="audit", admission="model_proposal", order_bundle=orders)
endpoint = QuantBTEndpoint.event_driven(input_mode="orders", profile="audit",
    backend="rust", accounting_backend="native_currency_v1")
result = endpoint.simulate(financial_request=request)
assert result.nav == 20000
print(result.summary()["algorithms"])
```

Same-side buy references bid-k; sell references ask-k. Opposite-side reverses
those choices. k is a one-based distinct price level, not queue position.
Zero-size tombstones are not ranks; stale/invalid positive levels are not
skipped to reveal unqualified deeper levels. Missing/stale selected depth gives
an explicit incomplete policy reason. Offsets are signed encoding ticks;
buy limits round down and sell limits up to the effective tick multiple.
The actual fill role/price/fees still come from matching/admission.

## Replace The Policy Explicitly

These fragments replace `task.policy` using `dataclasses.replace`, then replace
the nested algorithm/order/request bundles. They do not mutate a live run.

```python
from dataclasses import replace
from quantbt.core.order_algorithms import (
    AlgorithmBracket, AlgorithmChase, AlgorithmSlicing, AlgorithmTrailing,
    ExecutionAlgorithmObservation, ProfitTarget, TrailingDistance,
)

chase = AlgorithmChase(reference=replace(reference, same_side=True),
    cadence_ns=5, max_attempts=4, max_distance_ticks=20)
iceberg = AlgorithmSlicing(child_count=2, minimum_child_count=1,
    cadence_ns=5, twap=False)  # Visible slicing, not a hidden-reserve queue.
twap = replace(iceberg, twap=True, random_seed=731)  # Randomization is opt-in.
bracket = AlgorithmBracket(activation="incremental", oco="fill", source="last",
    stop_ticks=95, take_profits=(
        ProfitTarget(trigger_ticks=110, limit_ticks=110, lots=2),
        ProfitTarget(trigger_ticks=120, limit_ticks=120, lots=3)))
trailing = AlgorithmTrailing(source="last",
    distance=TrailingDistance(kind="ticks", value=5))
tick = ExecutionAlgorithmObservation(event_id=3, source_id=72,
    source_sequence=1, economic_at=10, available_at=10, received_at=12,
    symbol=0, source="last", price_ticks=94)
selected_task = replace(task, policy=bracket)
selected_orders = replace(orders, algorithm_bundle=ExecutionAlgorithmBundle(
    tasks=(selected_task,), observations=(tick,)))
selected_request = replace(request, order_bundle=selected_orders)
```

Prices above are absolute encoding counts. `TrailingDistance(kind="ppm",
value=50000)` means5% of the favorable extreme, with distance rounded upward to
an encoding count. It is not5% of account equity. Stop/TP triggers require the
selected Last/Mark/Index observations; they never substitute a missing feed or
read candle extrema. Source clocks and book clocks retain their separate roles.
Triggering a stop-limit does not imply a fill through a gap.

### Which price starts a trailing stop?

On the native-currency algorithm route, the controller evaluates the
latest known observation of the selected source when it learns about
the entry fill. A price from before entry can still be current at that
point, also when it arrived before the task's `starts_at`. A newer Last replaces an older Last. A Mark update cannot replace
Last when the policy selects Last. Neither an execution price nor a candle
high supplies a missing observation.

For example, a long activates at 110 with a five-tick distance. Last is
125 at t4 and the entry fills at 100 at t6. If t5 updates only Mark, Last
is still 125 at activation. Last at 100 at t10 crosses the stop and an
eligible bid at t13 can fill it. If t5 instead updates Last to 100, the
same t10 price does not activate this policy. Provide the actual sequence
of selected prices through the fill. For a strategy that requires a fresh
post-fill observation, check this timing explicitly before adopting this
profile. See the [paired paths and restore checks](../../../tests/q12116/test_trailing_equal_extrema.py).

## Reference age and cancel latency

For BBO, chase and reference-priced slices, check both the book's
maximum age and `BboReference.maximum_age_ns`. Keep each source
observation's `economic_at`, `available_at` and `received_at`.
The native controller sees updates on availability. The client sees
them after receipt. Both evaluate the selected level from its original
observation time. A fresh second price cannot replace a stale first
price when the policy asks for level 1.

For example, at 7 ns with a policy limit of 3 ns, a bid observed at
4 and available at 6 has `source_known_at=6` and `quote_age_ns=3`
in a successful reference trace. It qualifies exactly at the limit.
Changing only the observation to 3 makes the price too old. Chase
stops with `REFERENCE_STALE_OR_UNAVAILABLE` and requests cancellation
of its live child. With two nanoseconds of client cancel latency,
a fill at 8 is still possible. Check the actual order reports and
remaining hold before reusing that capital.

A resolved limit keeps its price in transit. The effective book still
determines whether a post-only amendment crosses. If it is rejected,
the previous price and priority survive. See
[the public route tests](../../../tests/q12116/test_algorithm_depth_age.py).
Replay older runs from before the affected decision to recompute their
orders and ledger. Restoring later preserves already posted fills.

## Timing And Budget Rules

- Decision fixes the first reference at `starts_at`; Refresh resolves at
  `submit_at`. Arrival requires native locus and includes the initial declared
  submit delay once. Subsequent native child/reprice actions are local modeled
  actions, not repeated client round trips. No venue cadence is inferred.
- Chase cadence begins at actual initial release. TWAP remains anchored to the
  requested `submit_at` and skips missed slots without bursts; visible non-TWAP
  slicing measures cadence from actual release. Both retain one visible live
  child, including submit-pending and cancel-pending commitments.
- Chase never silently markets a remainder. Deadline/max attempts/distance
  stop with an honest remainder; terminal cancels retain actual latency.
- Bracket protection is a virtual conditional graph until a child is emitted.
  It follows actual eligible entry lots, not the original unfilled request.
  `incremental` activates on partial execution; `full_or_cancel` waits for full
  execution or terminal partial entry knowledge.
- Fill-OCO and trigger-OCO are distinct generic profiles. Split exits and a
  triggered stop share one actual-lot budget; there is no simultaneous shared
  spot stop/TP reservation. A fill-OCO stop can remain waiting behind working
  TP commitments. The report exposes this protection gap, not a fake fill.
- Random child size uses an explicit semantic seed and the bounded size policy.
  Independent runs reset mutable policy, order, financial and RNG state.
- Child quote budgets retain `quote_notional` or `quote_fee_inclusive` units;
  never read them as lot counts. Per-fill fee currencies and actual gross lots
  remain separate. Below-minimum amounts remain explicit unfilled demand.
- Task target is immutable in this v1 profile. Original target/revision remains
  the denominator through child cancel/amend/replacement. External child cancels
  are supported; external child place-ID collisions and external amendments of
  policy-owned children reject. Policy-owned chase amendments use real accepted
  revisions and keep the old order after rejection.
- Spot protection is long-only; short protection uses a position instrument,
  not a fictitious negative spot holding. Nonzero base-denominated spot fees
  require a net-acquired protection contract and are explicitly unsupported in
  this profile. Quote/third-currency fees still use the financial owner. This
  guard does not restrict ordinary BBO/chase/slicing fee contracts.

## Quote budgets and lot caps

On the modeled order route, track two limits for a quote-sized buy.
The child can spend its remaining quote and can execute at most
`maximum_lots - actual_fill_lots` additional gross lots. Repricing
the same order preserves both counters. Actual fills consume
notional in `quote_notional` mode and also consume debited quote
fees in `quote_fee_inclusive` mode. The wallet pays fees in either
case. Apply the fee minimum to each execution.

For example, set the child lot cap to two and the fee to one quote
unit per fill. After buying one lot at 100 and one at 101, the wallet
has paid 203. With target 405 the unfilled demand is 204 in notional
mode and 202 in fee-inclusive mode. A capped GTC child releases its
hold and reports the terminal remainder with `NO_TRADABLE_REMAINDER`.
A smaller amount that cannot buy a lot at today's price alone does
not exhaust the lot cap. FOK still rejects an affordable remainder
blocked by the cap.

Chase stops with the unspent amount. TWAP can reuse it for a new
child when its schedule and feedback allow. The client may still
issue a cancel before learning that the earlier child terminated.
Use the financial balances to determine spendable funds.

When upgrading, replay affected orders from before the first partial
fill. A checkpoint with a working quote order already at its cap or
an overfill under unchanged definitions is rejected. Older partial
reserves may reflect the former sizing rule even below the cap.

## Feedback ordering

The native policy sees reports at availability. The client policy acts
on receipt. A newer cumulative fill owns the quantity snapshot. A delayed
response can still settle the matching pending command. An accepted
amendment updates the revision and price. A rejection keeps the old terms.
Neither can undo the fill or reopen a completed child.

A fill carrying the pending amend command and its new revision confirms
the accepted limit in the native child state, even if the final fill arrives
first. The limit comes from the amendment. Execution may have improved on
that price. A partial fill leaves the response pending. A fill on the old
revision cannot confirm the new limit. An amendment ACK must identify the
issued command, order and revision even after completion. To reconstruct
affected historical child state, replay from before the overtaking fill.

For consecutive chase edits, distinguish the requested revision on the
business response from the accepted revision in the published snapshot.
If revision 3 is live and request 4 is rejected, the rejection reports
revision 3. A later fill at those terms still belongs to the command that
introduced revision 3. A placement ACK cannot settle an edit. Retrying
the same report is safe. Reversing a command decision with a new report
ID fails validation. A delayed external cancel response may describe an
earlier revision and cannot settle a different pending request.

An account cancel needs its own command ID outside the algorithm's
reserved range. If its target does not exist at submission, the
`UNKNOWN_ORDER` rejection stays in the command journal. A later child
with that order ID cannot inherit the rejection or its zero quantities.

When an account cancel succeeds on an amended chase before the client
receives the amend ACK, the cancel identifies the accepted revision.
The ACK cannot reopen the child. A rejected cancel can also reveal
the new revision, but cannot acknowledge the outstanding amend.
Use the effective cancellation time for reserve release. A competing
order can then spend those funds once, even if both the deadline
and the account owner requested cancellation.

For a cancel already in flight when the last lot trades, check the fill
quantity and terminal remainder. An idempotent cancel ACK with zero
remainder releases no additional funds. A cancel submitted against a
child that has already closed can instead receive ORDER_NOT_WORKING.

For example, a client chase amends a five-lot bid from 99 to 100.
The amendment takes effect at 7, one lot fills at 8 and the amendment
response arrives at 13. With deadline 12 and cancel latency 2, the
remaining four lots can still trade until cancellation takes effect
at 15. The client sends the cancel at 13. No action is backdated to 12.

TWAP always uses the original submission clock for its cadence. With
a five-lot target, three-lot slices and slots at 2, 8 and 14, suppose
one lot trades at 4. A client requests cancellation at 8. If the
remaining two lots trade at 9, the next slice may request only two
lots. The late cancellation of zero remaining lots cannot add budget.
If only one more lot trades at 9, a cancellation effective at 10 frees
the physical reserve then. A client receiving the ACK at 14 can request
three lots at 14. Another order may already have spent that cash.

For each slice, attribute fills to the accepted placement and its
revision, even during cancellation. Keep the cancellation response on
its own command ID. Replay an identical report without changing the
ledger. Use an explicit correction or reconciliation to revise the
filled quantity of a closed slice.

For TWAP, a rejected cancel after two fills of a three-lot child
leaves one lot working. Check the working quantity, the financial
reserve and the stop reason separately. A parent deadline or failed
cancel cannot release those funds. A late rejection resolves the
pending count even if the deadline already set the first stop reason.

## Read The Result

`result.native.order_execution.algorithms` exposes readonly typed buffers with
`array_schema`, masks and names. `result.summary()["algorithms"]` is a cold JSON-
safe view with original target, actual entry completion, actor-known counts,
working/pending/unreleased/terminal demand, protection quantities and limitations.

Actual entry-task completion is **not** protection flatness, spendable received
assets, hedge/package completion or full account lifecycle completion. A client
may still know zero fills when the cold financial owner already executed them.
Audit traces include references, trigger/evaluation times, revisions and actual
report IDs; details omitted by score/compact remain unavailable, not empty audit
certificates. Trace truncation has an explicit dropped count/status.

The fixture's BASE valuation100 is deliberately fixed for reporting; quotes are
not automatically valuation/FX updates. Supply eligible financial valuation
events for a changing mark. No Sharpe/win-rate/account-return panel is invented
from terminal NAV, and no partial account is forced flat at the horizon.

## Late changes to a slice

A correction or reconciliation in the native slicing controller must reference
the original placement, revision and accepted size. A cancel command cannot
authorize a change to a fill. A newer snapshot cannot reopen a closed child.
A delayed older snapshot cannot replace the latest execution state.

For example, take a target of six lots. The first child fills one and closes.
The next child fills one and still works three. Revising the first fill to
three puts seven lots at risk. The controller stops releasing slices and
requests cancellation of the three working lots once. Both actual fills
remain in the total. A cancel request alone does not release the hold.

This controller check is separate from importing recorded executions.
RecordedAlgorithmOrderBundleV2 accepts ActualFillBracket only and does not
offer TWAP correction replay. For independent recorded spot orders, use the
order report history and signed fee deltas. A correction can reduce available
cash below zero while another order retains its reserve. This does not grant
new buying power. Use receipt time for client decisions even when the ledger
already reflects the change.

For a canceled or expired partial order, a delayed cumulative report may
repeat an earlier fill total without posting anything. This requires a
positive unchanged total, the current revision, an advancing source
sequence, an economic event strictly before closure and no financial
operation. A tied timestamp needs proof of order. An authorized revision
still names the actual execution, never that confirmation. To reprocess a
history already imported by an older runtime with this ambiguity, replay
from before the confirmation.

### Corrections and chase amendments

The Chase controller checks a correction or reconciliation against the
placement or amendment that supplied the execution terms. A cancellation,
a rejected amendment or an unrelated revision cannot authorize it. A
terminal adjustment on a pending price revision can prove the accepted
limit before its ACK arrives. Partial execution still waits for the ACK.
Correcting an earlier fill after a later amendment preserves the current
working price. See the [controller tests](../../../rust/crates/quantbt-engine/src/orders/algorithms_v1/tests.rs).

This is a controller invariant. The recorded algorithm interface still
excludes Chase. For independent recorded orders, follow the
[receipt rules](../q121-08/public-order-contract.md#receiving-a-revision-before-its-fill).
