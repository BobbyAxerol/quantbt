# Q121-08 Candidate Public Order Contract

Status: locally scoped source/public-route proof; not a public release certificate.
The authoritative scope is [phase08](../../../upgrade/implement.md#q121-08) and
[ADR008](../../adr/ADR-Q121-008-order-acceptance-and-feedback.md).

## Existing Endpoint, Explicit Opt-In

The new candidate uses the existing `QuantBTEndpoint.event_driven` facade:

```python
endpoint = QuantBTEndpoint.event_driven(
    input_mode="strategy",  # or orders for one static native batch
    profile="audit",       # research=compact; optimize=score
    backend="rust",
    accounting_backend="native_currency_v1",
)
result = endpoint.simulate(financial_request=request, strategy=strategy)
```

`request` is `quantbt.core.financial_replay.FinancialReplayRequest`, with a frozen
`quantbt.core.order_execution.OrderExecutionBundle`. Static mode uses the bundle's
scheduled commands and does not accept a strategy. A callback implements
`on_order_event(context)` and either calls `context.submit(command)` or returns a
command tuple/list, not both. This is an explicit new protocol, not a silent
reinterpretation of legacy `on_bar_close` or an OHLC fill tape.

The financial request owns opening balances, native currency quantum, fees,
instrument units, risk and event clocks. Account/bar factory overrides and mixed
bar/signal/order arguments reject; they are not ignored. Existing calls without
the opt-in retain their versioned legacy contracts. `fill_replay` remains
accounting from supplied facts and rejects this matching bundle.

## Native Ownership And Clocks

Static execution makes one native batch call. Dynamic execution uses the existing
`NativeFeedbackSessionCore`, with mutually exclusive legacy-FullSession and
financial-CarrySession variants. The financial variant owns one account, one
order arena/index set and one causal clock. It cannot enter legacy tentative-bar
begin/step/abort/retry, reset or checkpoint APIs. No Python cash/PnL/margin book or
execution replay is added.

Client callbacks see immutable received observations, not the physical account
or a future market suffix. `context.known_balance_count` and
`known_position_count` are received-execution knowledge in native quantum/lot
units. Zero knowledge does not prove current venue inventory is zero. An
unrepresentable transient count is `None`, never a wrapped or valid zero.
An overtaking cancel acknowledgement has masked quantity fields until its
execution-detail prefix arrives. The final actual audit is a different view.

Non-order committed carry effects use the same received projection. Carry events
honor their explicit `received_at`; direct financial operations, whose source
schema has no receive field, use the modeled profile's feedback latency.
`received_account_report_ids/times` and operation pointers bind received facts to
the original native journal. These are not order fills. The final audit retains
account-report timing and delivery state separately; compact/score omit those
rows but retain counts. Unknown cash before receipt is not imported from the
physical account. Publication capacity/clock is preflighted before cash commit.

Commands remain staged until the callback returns successfully. A raising
callback discards that unsubmitted batch, stops the session and retains committed
financial facts in `quantbt_financial_partial`; it does not rewind or retry dirty
strategy state. The actual financial result is unavailable during an active
client callback. All native/public claims still need the registered actual-route
receipts, not this description alone.

## Retrying an order after a missing acknowledgement

For native currency sessions, persist the original command and its ID with
the caller checkpoint. After restore, replay the same command with the same
ID if delivery is uncertain. Repeating that command in the retained history
does not create another reservation or extend its latency. A changed payload
under the same command ID conflicts. A new PLACE with a fresh command ID and
an existing order ID is rejected. A genuinely new order can spend again.
The V4/V5 chronological routes require unique order IDs for placements, even
after a full fill. Do not infer a retry from two identical chronological rows.

Use the report kind to interpret the IDs.

- A command response identifies the request. A rejected duplicate PLACE or
  a request for an unknown order has no bound task or quantity snapshot.
  Preserve the validity masks even if another order now has that ID.
- For a fill, the command and revision identify the accepted terms at
  execution. An amend requested at t9 and effective at t13 cannot own a t10
  fill first available at t14. Account totals on that report describe the
  state at publication. Apply the signed delta once, when received by the
  client. Do not reapply an absolute filled count as an incremental fill.
- A correction for one revision keeps that binding. A correction group
  spanning revisions has one aggregate report under the current accepted
  terms. Use its constituent records for execution-level attribution.
- Automatic expiry refers to the accepted revision. A pending cancel may
  still receive an idempotent acknowledgement after expiry or completion.
  The acknowledgement alone never proves that a second release occurred.
  Check the actual release postings and the remaining working quantity.

For fee reservations on `post_only` orders, standard routes conservatively
reserve `max(maker, taker)` fee (see [compatibility_notes.md](compatibility_notes.md#fees-constraints-and-reporting));
the verified OKX working-credit GTC route reserves maker-only (pooled-depth GTC
is not yet separately tested in this suite).

In recorded replay a late fee or a fill at an earlier price can leave an
underfunded reservation. Inspect `account.discrepancies` for
`UnfundedRemainder` and compare required and funded counts. The recorded
trade remains a fact. Do not assume an implicit transfer from free cash.

## Typed Inputs And Observations

IDs are exact numeric identities: order IDs fit the existing int64 alias index;
task/command/revision IDs retain uint64. Input event IDs stay below2^56 and
external source IDs below2^63. Reserved setup/generated/financial namespaces are
separate. Limits count retained input/generated nodes; they never grow silently.
Exact decimal strings enter native arithmetic without a float conversion.

Initial order risk is `order_bundle.initial_risk`, whose frontier equals
`started_at`. Final `request.risk_request` is independent and matches final
report `as_of`. A final risk frame is never silently moved into the past. Risk
currency and native obligation currency are independent of display currency.
Without configured risk, no derivative-risk increase receives a margin proxy.

`result.native.order_execution` provides readonly homogeneous SoA buffers, with
`array_schema` declaring dtype, width and ordered columns. `enum_schema` declares
explicit codes. IDs, times, quantities, native reserve amounts, role/currency fees
and validity masks remain distinct. Full-i128 decimal metadata is also available
as exact strings; a masked i64 coefficient is not an unknown input quantum.
The legacy signed reservation view rejects an unrepresentable identity; the
additive `reservation_metadata_u64` preserves it without a float or signed wrap.

Score/compact omit final audit report rows with explicit unavailable detail,
while original fill/correction/reject counters and final demand/working/remainder
observations remain. A correction or repeated cumulative snapshot is not a new
original fill. Original/accepted/working/terminal quantities use the declared
demand unit; gross lot fills and currency reserves are not interchangeable.

There is not yet a qualified canonical account-return panel for these economic
events. `full_report()` returns the financial/order summary; no fabricated
Sharpe/trade win rate or return plot is derived from terminal NAV. Shared chart
rendering remains15/16.

## Explicit Limits And Open Certification

The bounded synthetic opportunity model is not an observed order book, hidden
queue, impact calibration or venue-exact profile. Depth/replenishment belongs09;
parent algorithms10; package/spread execution11 and family closure12 remain
separate. Supported overlap does not mean every new financial/TIF combination
has been promoted on every old bar route.

Recorded corrections require the original order revision, execution
identity, economic time, and an explicit predecessor. A later increase in
order size cannot authorize a larger earlier fill. Compare effective fills
with the accepted total at each revision, including amendments without a
trade. For example, when an order moves from 5 lots to 2 and back to 5, an
earlier fill corrected from 1 to 3 violates the intermediate limit. The
whole update fails before fees, inventory or collateral can change.

A recorded reduce-only fill needs sufficient owned quantity both at its
economic time and when the account commits the report. If publication
order crosses economic order, the owner checks effective quantities again
in economic order, preserving committed order for ties. A later entry
cannot finance a previous sale. For example, if 10 entry lots are corrected
to 7 and a TP sold 4, only 3 remain. If the entry is revised to 3, that TP
would reverse the position. Reject the inconsistent update, including
its fees. The same check applies when the TP arrives after the revision.
See the [linear cases](../../../tests/q12116/test_reduction_economic_rights.py).

A spot sale requires settled liquid base inventory for both the trade and
its positive base fees. Neither a later purchase nor newly borrowed base
can supply an earlier shortfall. The ordinary reservation check still
applies at commit. See the [fee cases](../../../tests/q12116/test_spot_protection_clock.py).
A saved stream with an inconsistent economic reduction may now fail
validation on restore. Replay from a valid prefix with corrected source facts.

A purchase correction can leave a shortfall against working sell orders
before either has traded. For example, revising 10 bought units to 6
with 4 and 3 reserved leaves −1 available and 7 reserved. Inspect
`CurrencyShortfall`. A recorded reduction cannot spend from that wallet
while the deficit persists. A smaller lots amendment may release its
own token and replace it atomically when the full new remainder,
including base fees, fits alongside the other claims. With no base fee,
reducing 4 to 3 restores zero available and 6 reserved. Reducing 4 to 3
when only 5 units remain fails and preserves both reservations. A rebate
is usable only after the sale earns it. Check the
[competing sales](../../../tests/q12116/test_spot_sell_rights_after_bust.py)
for the distinction between the physical balance and the signed deltas
received by the client.

When several markets share the same base wallet, count the principal,
interest, payables and the other orders' holds together. A positive
available balance can include borrowed units. For example, with 6 bought
units, 2 borrowed, and 4 and 3 reserved, available is 1. The second
seller may reduce at most 2 owned units before fees. A three-unit
recorded sale fails, as does a correction that would leave an earlier
sale short. A smaller amendment must cover its full remainder when
repairing this deficit. A later cancel cannot fund a previous trade.
At a shared timestamp, use the engine's dispatch order to determine
when a credit becomes spendable. Keep the proceeds and fees of each
sale in its own declared currencies.

[Two-market coverage](../../../tests/q12116/test_spot_cross_market_revision_rights.py)
includes original and restated checkpoints. A prior checkpoint with
a sale that consumed another order's backing can now fail validation.
Resume from a valid prefix and supply consistent source reports.

For a recorded order, resolve the financial root through the order and
previous report in `carry.execution_links`. Keep `source_event_id`,
`revision` and `definition_revision` identical on the correction
operation and its replacement fill. Advance the fill revision by one
while keeping the original financial source and instrument definition.
Use the report event's own identifiers for the new message. A correction
numbered 98 around a replacement numbered 2 would otherwise block a
valid revision 3. The engine rejects the inconsistent correction before
it can advance the financial source.

The outer correction can have its own authorized cause. Leave the
replacement's `causation_id` unset or repeat the original fill's cause.
In the recorded route, several orders can share a `correlation_id`.
A new revision can change that label. An exact retry must preserve it.
Resume an incompatible checkpoint from a valid prefix before the first
inconsistent correction, then supply corrected reports.

The [two-revision tests](../../../tests/q12116/test_recorded_correction_lineage.py)
include three orders sharing one label. At t28 the client sees only the
second correction's signed deltas. The first correction arrives at t33.
Until then, absolute order quantities are unavailable. Use the linked
revision sequence when reconciling late receipts. The most recently
received report can describe an older state.

When detaching a working order with its recorded financial history,
keep the predecessor's operation IDs and source event IDs spent. A new
fill needs fresh IDs, even on another account in the same imported
journal. Only a linked correction can advance the original source.
A new transport ID does not authorize a second posting. An incompatible
checkpoint with a duplicate trade requires replay from a clean prefix.

A recorded linear order imported while partially filled may finish
in the next segment. Keep the sealed action prefix and original request
chain when transferring it again. The terminal order can still receive
a linked fee correction. It cannot fill again merely because its history
is retained. A historical receipt-only export cannot recover a missing
order. Replay from the preceding working-order checkpoint in that case.

The [three-session example](../../../tests/q12116/test_recorded_three_session_restatement.py)
voids a one-lot sale and replaces it with three lots. The revised native
book starts at the opening of the imported journal, even for a fee
correction to a fill in the current segment. Reconcile the journal opening
there and count each segment's postings once. With the fee change
received at t27 and the earlier void received at t32, the action completes
at t32. Never use the temporarily negative quantity inferred from
out-of-order receipts as authority to open a short.

For [fees paid in another currency](../../../tests/q12116/test_recorded_three_session_fx.py),
`with_action_fx_basis` uses the FX observation known at the original
fill dispatch. Sum signed fee lines within each version of one fill
and one currency before reporting conversion. At 2.5, two charges of
one unit on that fill convert to five reporting units. The same
charges on separate fills convert to two units each under half-even
rounding. A later correction reverses the previous rounded amount and
applies the new rounded amount at the original fixing. Pricing the
difference directly can change the result. Keep the original fee lines
for audit. The report grants no spending rights. Cash from an actual
conversion follows its own execution and receipt clocks.

In the [partial fill and reconnect example](../../../tests/q12116/test_recorded_session_transition.py),
two sellers share one base currency. After the amendment, cancellation
and last sale the physical reserve is zero. At t32 the sum of received
reserve changes can still read −2 until the missing +2 arrives at t33.
Use that sum to reconcile receipts. Only the native account can grant
spending rights. Its checks include the base fee, principal and interest.

For a recorded correction, leave both `reservation_id` and `resources`
unset on the replacement fill. The native owner replays the original
reservation and records any new working hold separately. Supplying a
token on a replacement rejects the entire batch, even when the requested
remainder is empty. If an older checkpoint contains such a correction,
resume from a valid prefix before the batch and replay the corrected
source. The checkpoint schema is unchanged.

In the [three-order example](../../../tests/q12116/test_shared_spot_correction_batch.py),
the purchase falls from 10 to 9 and each sale falls from 2 to 1.
Total base rises by 1, while the two sellers need 2 additional lots
reserved. Available base therefore falls from 5 to 4. The same batch
changes the two quote balances from 1,198 and 290 to 1,224 and 173.
The ledger applies all three legs at t20. The client sees the changes
at t29. When the original arrives later, preserve the signed deltas
and wait for the missing report before using the affected order's
absolute quantities.

The recorded order examples use separate reduce-only commands. See the
[bracket authority limits](../q121-10/oco_bracket_profiles.md#parent-changes-and-protective-retries)
before using algorithm tasks.

For incremental fills, a delayed report can complete the order. Its
availability time determines when completion is known. The last effective
execution determines the economic boundary. A trade at t11 remains eligible
for a price correction if a t5 trade completes the total on delivery at
t15. A voided fill contributes no quantity. An already terminal order
does not resume working after a bust.

The original terminal lots profile has scoped extensions. Ordinary spot
orders support working quantity changes with reserve reconciliation.
A single cumulative revision of an earlier price or fee can preserve the
later total. For changes that shift later quantities supply the authorized
restatement or correction group and its downstream witness. Use the
actual quantities of each member for fees and cash. A cumulative snapshot
is a running total. See the [two-revision spot examples](../../../tests/q12116/test_group_amend_reconciliation.py).
Working linear corrections have separate reduce-only and observation
requirements. Do not extrapolate this to arbitrary working positions,
quote budgets or other products.

[Linear examples](../../../tests/q12116/test_amended_reversal_journal.py)
compare the signed postings for terminal orders with a replay of the same
economic fills. Revised episode metrics belong to the current accounting
vintage. A fill crossing zero splits its fee between the closed and
remaining lots. Historical decisions must use the receipts known at their
own cutoff. A later correction does not establish what the client knew
earlier.

Legacy versioned IOC
terminal/remainder conventions are not relabeled as the new lifecycle contract.
Actual quantities and child activation are checked independently.

Candidate v7 has actual public proof for order/account feedback, effective rules,
declared specialized-route overlap, affected regression and cost controls. The
[phase report](phase-report.md) and its strict JSON bind final source, terminal
cleanup and artifact identities. Candidate metadata remains unpromoted: local
conformance is not detailed09 matching, downstream integration or release proof.

### Receiving a revision before its fill

A public recorded order can deliver two corrections and the original
execution in any receipt order. Use the signed fill and fee deltas once
per report ID. The client balance is the opening amount plus delivered
effects. A negative intermediate projection is possible. It does not
establish a loan or a right to spend. The native account checks actual
resources at admission.

For example, an original one-lot trade is revised to three and then two.
If the second correction arrives first, its delta is −1. Until both prior
details arrive, the corrected order's absolute filled and working counts
are masked. Re-read the masks on the next decision snapshot. The last
message to arrive can be the oldest execution. Use publication order for
the latest complete snapshot of that order. Keep the root request for
stream restore across all appended generations.

See the [permutation and buying power tests](../../../tests/q12116/test_inverted_correction_receipts.py).

### Admission at the quote minimum

For limit orders the threshold uses the submitted limit and executable
remaining lots, including after an amendment. Equality passes this check.
A better bid in the book does not qualify a sell limit below the minimum.
FOK also passes through admission before any depth is consumed. Market
orders retain the bounded reference. Margin and fee reservations can use
a different upper bound.

Compare in native quote counts using the bound fill math and currency
rounding. For example, three linear lots with multiplier 7 at 100.05
give 2101.05. With quantum 1 and half-even rounding, the count is
2101 on both sides. A minimum of 2102 rejects the order. With quantum
0.01 the count is 210105. These are model rules for the supplied
currency configuration.

An oversized pending reduce-only request on a position keeps its real
leaves. The risk preview caps its completion at the reducible lots when
other packets cannot alter that account, instrument and position side.
Even a zero cap counts toward the eight-packet envelope. Another fill
on the same key can make the cap path-dependent and the guard remains
in force. This rule does not grant a shared spot wallet extra inventory.
