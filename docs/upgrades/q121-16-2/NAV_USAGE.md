# Native Financial NAV Observations

Local candidate only: core 1.2.1 / native 0.4.4. The wheel must advertise
`FINANCIAL_OBSERVATION_SCHEMA_VERSION == 1`. Released/older wheels without that
capability reject this opt-in before execution; legacy requests remain unchanged.

```python
from quantbt import QuantBTEndpoint
from quantbt.core.financial_observations import FinancialObservationPlan
from quantbt.core.financial_replay import (
    FinancialCurrency, FinancialOperation, FinancialPrice, FinancialReplayRequest,
)

request = FinancialReplayRequest(
    accounts=(0,), currencies=(FinancialCurrency("1"),),
    opening_balances=((0, 0, (1000, 0, 0, 0, 0, 0, 0)),),
    operations=(FinancialOperation(1, 1, "capital", (-1, 0, 0, 200), 10, 10),),
    as_of=20, reporting_currency=0,
    fx=(FinancialPrice(1.0, 0, 0, maximum_age_ns=100),),
    retention="score",
    observation_plan=FinancialObservationPlan(
        opening_at=0, grid_times=(0, 10, 20), capture_events=False,
        maximum_snapshots=16,
    ),
)
result = QuantBTEndpoint.fill_replay(
    accounting_backend="native_currency_v1", report_level="score",
).simulate(financial_request=request)
history = result.observation_history
nav, valid = history.buffers["nav"], history.buffers["valid"]
times, kinds = history.buffers["clocks"], history.buffers["kinds"]
```

Times are explicit UTC nanoseconds, not automatically inferred bar timestamps.
`clocks` columns are sampled/economic/available/received; `identities` columns
are event-identity/source-identity/sequence. In direct financial replay these
are the operation ID, its declared source-event ID and zero (no source sequence
was supplied). In causal carry/order execution they are the native clock's
event ID, SourceId and source sequence. These two source namespaces must not be
joined as if interchangeable feed IDs. Boundary rows have zero identities.
Direct facts have no receive field, so their received clock equals availability;
causal events retain their declared receive clock, including delayed receipt.

Kinds: 0 opening, 1 committed event, 2 pre-capital, 3 post-capital, 4 grid,
5 closing. Grid rows follow all events at their timestamp. Paused callbacks do
not receive these exchange-side result buffers or future physical balances.

`account_offsets`, `wallet_offsets`, `position_offsets` and `price_offsets`
join each snapshot to its variable-length rows. Wallet counts are exact integer
counts in declared currency quantum, ordered available/reserved/locked/principal/
interest/receivable/payable. Position values retain the instrument's native
valuation convention; premium assets are not UPL. A missing native exposure row
(including zero-lot positions) is explicitly invalid in `position_valid`, not an
invented zero valuation. `flow_counts` joins to the committed capital-flow prefix.

Price keys are kind/binding-index (0 FX, 1 mark). Price clocks are economic/
available/maximum-age; separate values/revisions preserve the valuation witness.
An input can be present but unavailable/stale. Read clocks and NAV issue reasons
together; a future witness is not permission to use that price historically.

Invalid NAV is NaN with `valid=False` and native issue strings; negative NAV is
retained as a valid financial fact. No forward-fill, inferred terminal path,
Sharpe, CAGR or exact TWR is manufactured. Capital snapshots include attached
operation fees. A return service must reconcile flow and investment costs before
claiming an exact flow-adjusted factor. Existing plot defaults remain unchanged.

All returned NumPy buffers have immutable bytes backing, including after trusted
copy/pickle reconstruction. Optional audit postings remain retention-dependent;
explicitly requested NAV inputs do not disappear under score retention.

## Explicit Larger Observation Budget

`FinancialObservationPlan` remains input schema 1, with at most 100,000
snapshots and a fixed 1,000,000 conceptual-cell ceiling. A separate local
candidate option is available for larger, explicitly budgeted outputs:

```python
from dataclasses import replace
from quantbt.core.financial_observations import FinancialObservationPlanV2

request = replace(request, observation_plan=FinancialObservationPlanV2(
    opening_at=0, grid_times=(0, 10, 20), capture_events=True,
    maximum_snapshots=200_000, maximum_cells=2_000_000,
))
```

This is an input resource extension, not a different account or valuation law.
The wheel must advertise `FINANCIAL_OBSERVATION_BUDGET_SCHEMA_VERSION == 2`
and output `FINANCIAL_OBSERVATION_SCHEMA_VERSION == 1`. Typed envelopes also
require `financial_observation_budget_v2`; old wheels reject before mutation,
never silently use V1. Existing V1 request fields, default caps and canonical
identity are unchanged. Core/native package versions alone do not grant support.

Per snapshot, cells count balance rows + position rows + account count + FX
slots + instrument-mark slots, including absent price slots. Cells are not
bytes or just `len(nav)`; the total cap and snapshot cap are both enforced.
Opening, requested grids, event/feedback and pre/post-capital rows all count.
Larger budgets do not reserve memory in advance or guarantee a particular
campaign will fit. Keep a caller-side RSS/output budget as well.

On exhaustion after a committed event, the request fails with partial committed
facts and incomplete history; it does not truncate into a successful result or
undo the fill. A failed session cannot be reused as a successful continuation.
The [local admission](../q121-16-4/OBSERVATION_BUDGET_V2_ADMISSION.md) and subsequent
source-bound qualification distinguish this option from any long-study grant.

Financial-request WFO is not inferred from these NAV buffers. The separately
approved [typed envelope and narrow recorded reports](TRANSPORT_USAGE.md) reuse
the same owner; their qualification is separate from the historical NAV receipt.
