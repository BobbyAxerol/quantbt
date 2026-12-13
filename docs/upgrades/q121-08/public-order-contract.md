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

Recorded source corrections currently qualify the terminal lots-denominated,
latest-cumulative contract in the native owner. Working/quote/nonlatest-source
combinations reject pending additional reconciliation. Legacy versioned IOC
terminal/remainder conventions are not relabeled as the new lifecycle contract.
Actual quantities and child activation are checked independently.

Candidate v7 has actual public proof for order/account feedback, effective rules,
declared specialized-route overlap, affected regression and cost controls. The
[phase report](phase-report.md) and its strict JSON bind final source, terminal
cleanup and artifact identities. Candidate metadata remains unpromoted: local
conformance is not detailed09 matching, downstream integration or release proof.
