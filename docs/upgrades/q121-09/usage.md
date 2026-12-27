# Explicit Finite Liquidity Candidate

Local Q121-09 source/native candidate only. This does not change a published
default or certify live queue, impact, latency or account-access policies.
Use the existing `QuantBTEndpoint.event_driven(...,
accounting_backend="native_currency_v1")` route and its typed financial request.
The private native candidate must expose `LIQUIDITY_EXECUTION_SCHEMA_VERSION=1`;
an old wheel rejects this option instead of silently changing execution fidelity.

```python
from quantbt.core.liquidity_execution import (
    LiquidityExecutionBundle, LiquidityExecutionEvent,
    LiquidityExecutionLevel, LiquidityExecutionProfile,
)

liquidity = LiquidityExecutionBundle(
    profile=LiquidityExecutionProfile(
        revision=1, model_id=1, fidelity="synthetic",
        maximum_levels=10, maximum_age_ns=1_000_000_000,
    ),
    events=(LiquidityExecutionEvent(
        event_id=1, source_id=71, source_sequence=1,
        economic_at=1, available_at=1, received_at=1,
        kind="snapshot", symbol=0, epoch=1, sequence=1,
        levels=(LiquidityExecutionLevel(side=-1, price_ticks=100, lots=3),),
    ),),
)
# Supply this as OrderExecutionBundle(..., liquidity_bundle=liquidity).
# Its instrument defines the exact price/quantity quantums; integers above
# are ticks/lots, NOT currency notionals. Do not also supply opportunities.
```

Scheduled static commands use one native call. Optional user callbacks remain
Python logic over received readonly facts, while Rust owns the clock, money,
reservations, order lifecycle, book and shared print/depth budgets. Callback
decision times remain explicit; a depth update does not silently add decisions.

An arriving/repriced limit can take eligible depth at entry. Once resting, it
requires modeled passive print evidence and cannot become a fresh taker merely
because a later observed quote moved. Price/size amendments update estimates at
their effective boundary; cancellation/expiry takes priority before same-time
execution. Unsupported queue prices remain working but unestimated/unfilled.
FOK applies to a single order. For depth orders sized in quote currency, the
matcher accepts a residual only when it cannot fund a valid lot at any
eligible price using native lot and fee rules. If depth or the order lot
limit prevents spending an affordable residual, the whole FOK cancels.
[Depth quote FOK accounting and restore](../q121-16/DEPTH_QUOTE_FOK_RESIDUAL_REPORT.md).

### Depth age

For a depth snapshot, absolute update or delta, use the source
observation time as `economic_at`. Matching can use a level from
`available_at` through `economic_at + maximum_age_ns`, inclusive.
A delayed update can already be expired when it arrives. A callback
only sees the update after receipt. Its price row retains the original
`available_at`. Check the validity flag at the decision time.

Suppose two lots at 100 expire before a buy reaches the book and two
lots at 101 remain fresh. For three lots limited to 101, IOC can buy
two at 101. FOK cancels and leaves both lots available. A post-only
bid at 100 passes this crossing check. Existing admission, depth rank,
fee and reserve constraints still apply. A trade print can advance a
qualified passive queue independently of quote age. It never renews
a displayed price. An expired reset supplies no queue estimate.

For runs using delayed depth with older engines, replay from before
the first affected update. Restore preserves booked cash and fills.
It cannot undo a stale execution. See the
[depth and recovery tests](../../../tests/q12116/test_depth_age_frontier.py).

### Instrument and bar inputs

A native tick or price-band activation invalidates the executable book for the
affected symbol. Use an explicit higher-epoch reset snapshot to resume
matching. Existing alias-only definition changes preserve current depth.
[Depth definition epoch and restore](../q121-16/DEPTH_DEFINITION_EPOCH_REPORT.md).

For `bar_conditional`, declare `participation_ppm` explicitly. Volume capacity is
known only at close and is shared across both sides. Orders must be eligible
strictly before close. An IOC arriving before an unavailable close cannot wait
for future capacity, and a new post-close IOC cannot spend that historical bar.
This is not the separate intrabar/session endpoint contract.

The Python and native admission boundaries require a bar's `available_at` to
equal its `economic_at`. A later `received_at` remains valid. An unsupported
availability clock raises `UNSUPPORTED_BAR_CLOSE_AVAILABILITY` during root or
append admission. The restriction keeps a later order from consuming volume
from an interval that has already closed. V1 and V2 durable validation also
checks retained source events, including events from a previously admitted
suffix. Valid packets use the existing codec. A packet with unsupported bar
clocks is refused before its state is installed.

Every fresh run owns mutable execution state. Reuse immutable request objects,
not mutable accounts/strategies/cursors across runs. Financial callback sessions
retain their existing no-replay/reset boundary; no new public prepared cache,
dirty-session retry or WFO capability is implied here.

See [model contract](liquidity_replenishment_contract.md),
[queue/latency limits](queue_latency_limits.md), [view fields](view-data-spec.md)
and [source-bound phase report](phase-report.md) for qualifications and limits.
