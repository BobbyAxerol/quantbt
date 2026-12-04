# Financial Transport And Recorded Reports

Unreleased local candidate pair1.2.1/0.4.4. This supplements
[NAV observations](NAV_USAGE.md), not financial-WFO or release qualification.

## One Typed Envelope

```python
from quantbt.core.financial_transport import FinancialExecutionRequestV1

# request is an existing, fully typed FinancialReplayRequest.
envelope = FinancialExecutionRequestV1(financial=request)
result = endpoint.simulate(financial_request=envelope)
```

The same `financial_request` keyword and existing factories remain. For facts
without orders use `fill_replay(accounting_backend="native_currency_v1")`.
For orders use `event_driven(accounting_backend="native_currency_v1", backend="rust",
input_mode="orders")`; callbacks instead use `input_mode="strategy"` and
`strategy.on_order_event(context)`. Endpoint profile must match request retention.
Legacy component-direct calls remain valid; the envelope is opt-in.

Default handshake lists the components actually used. An explicit handshake
must retain these requirements. Unknown capabilities/schema/API/ABI, undeclared
fields and mutable/untyped component trees reject before session creation.
The actual native descriptor is required; package version alone is insufficient.
A strict top-level dict with exactly `schema_version`, `handshake`, `financial`
is also accepted. `financial` must still be a typed request; this is not arbitrary
financial JSON deserialization. Decimal strings keep their original spelling.

## Actual Reports, Not Synthetic Liquidity

```python
from quantbt.core.order_recorded import OrderExecutionRecordedReport
from quantbt.core.financial_replay import FinancialOperation

actual_fill = FinancialOperation(
    operation_id=1000, source_event_id=1000,
    kind="spot_fill", payload=(0, 1, 0, 100), price="10.00",
    economic_at=10, available_at=10, correlation_id=10,
    definition_revision=1,
)
received = OrderExecutionRecordedReport(
    event_id=10, source_id=200, source_sequence=0,
    economic_at=10, available_at=10, received_at=12,
    order_id=10, report_id=100, order_revision_id=1,
    mode="cumulative", quantity_lots=1, cumulative_sequence=100,
    operation=actual_fill,
)
```

Here the declared base currency quantum is0.01 and order lot is1base unit, so
100base counts mean1lot. Add `recorded_reports=(received, ...)` to the existing
`OrderExecutionBundle`; its profile report mode must match. Financial operations
belong inside their report, not duplicated in request.operations.

Report IDs and fill IDs identify logical facts, distinct from transport event IDs.
Retry preserves the entire logical report and financial fact. A cumulative
increase supplies the actual incremental operation, not the cumulative monetary
amount. Repeated total3 can reconcile without another operation; a quantity-only
increase fails instead of inventing price, fees, inventory or cash.

Incremental corrections require `report_revision>0` (uint32),
`previous_report_id`, the original `fill_id` and an explicit financial correction
whose replacement retains native source/revision rules. Only terminal-order
correction is supported by this adapter. Authorization is caller asserted;
no external venue/source authentication is claimed. A corrected source fact
does not rewrite a client decision that occurred before receipt.

This first adapter is lots-based. Recorded quote budgets, cumulative corrections,
working-order reserve correction and fee-volume/definition reconciliation are
not supported. Recorded inputs cannot mix opportunities, depth matching,
algorithms or package coordination. Those synthetic routes remain separate.
No report fabricates a hedge: only an explicit callback command can request it,
and a real financial fact is still required to record execution.

## Retention And Ownership

`score`, `compact`, `audit` keep identical required account/order/obligation state
and requested NAV observations. Optional report/posting audit detail can be
omitted; absence is not zero activity. Scalar Sharpe/TWR is not fabricated from
terminal NAV. Financial feedback cannot use the legacy tentative-bar reset or
checkpoint APIs to rewind committed facts. Native in-process checkpoint witnesses
remain distinct from durable whole-program recovery, which is not supported.

Every run creates a fresh mutable native owner. Input reuse/copy/pickle does not
share account/order state; returned observation buffers stay sealed. Source-bound
candidate verification rejects a stale extension after native-source changes.
Mapping inputs are snapshotted into the typed envelope once at the public entry,
so a callback cannot replace the dict and relabel executed units/horizon afterward.
Recorded-mode callback commands are checked for lots-only demand before any
order mutation or fund reservation, just like scheduled commands.
Static execution crosses once; callback execution retains only intentional
received-fact decision/command boundaries. No default audit execution replay.
