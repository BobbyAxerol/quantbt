# Information Vintages And Received-Clock Queries

Candidate source API, opt-in. This is a bounded information consumer, not a
market-data provider, account, scheduler or venue-authentication service.
Existing mini-bundle V1 validation and financial-request schemas are unchanged.
Installed artifact and actual-native qualification must be reported separately.

## Standalone Queries

```python
from quantbt.contracts import (
    InformationKeyV1, InformationRevisionV1, InformationViewV1,
)

estimate = InformationKeyV1(
    instrument_id="perp", kind="funding_rate", component="rate",
    role="estimate", unit="per_event", source_id="research-source",
    basis_ref="settlement-period-20", max_staleness_ns=100,
)
row = InformationRevisionV1(
    key=estimate, observation_id="estimate-1", revision_id="estimate-1-v0",
    revision=0, value="0.001", economic_ns=5,
    effective_from_ns=5, effective_to_ns=100,
    known_ns=5, available_ns=6, received_ns=8, observation="synthetic",
)
view = InformationViewV1((estimate,), (row,), "caller-declared-snapshot")
before = view.as_of(estimate, actor="client", effective_at_ns=7, knowledge_at_ns=7)
after = view.as_of(estimate, actor="client", effective_at_ns=8, knowledge_at_ns=8)
assert before.status == "MISSING" and before.value is None
assert str(after.value) == "0.001"
```

Times in this small example are explicit integer UTC-ns, not elapsed seconds.
An exchange/native *declared* query may see availability before client receipt;
a standalone query does not prove an actual exchange frontier was dispatched.
All values remain exact decimals in their declared units, without conversion.
Estimated and final funding use different keys/roles. A final rate is not a
payment or an entitlement. No financial state changes when querying this view.

## Selection And Revisions

Keys bind instrument, kind, component, role, unit, source, basis, maximum age,
actor audience and access role. Supported kinds are funding_rate, fx, greek,
borrow_rate, borrow_capacity, haircut and ratio. Generic Greek/ratio values are
caller-supplied inputs, not newly computed model fits. A basis reference does
not authenticate an external model or historical source.

Each logical observation has a contiguous revision sequence starting at zero,
unique revision IDs and explicit supersedes links. Corrections preserve its
economic timestamp and effective interval; known time cannot go backwards.
Same-time competing observations require distinct keys, not file-order priority.
The selector first considers only actor-known records whose effective start
and optional activation have passed. It chooses the latest observation and
newest visible revision. If that observation expired, it returns MISSING rather
than resurrecting an older overlapping observation. Stale selected data returns
STALE without an actionable value, never an older apparently fresher fallback.

Client visibility requires receipt as well as knowledge, availability and any
declared fit readiness. Missing receipt is not copied from availability.
Fit cutoff/readiness must be paired and ordered; these declarations alone do
not prove a fit occurred. Future effective queries are rejected by this V1
actionable view. Inspecting already announced future-effective facts would
require a separately declared non-actionable interface; no such interface is
silently inferred here.

VALID and STALE retain the selected already-visible provenance; only VALID
exposes `.value`. A true zero remains VALID. No eligible observation returns
the same MISSING reason regardless of hidden future rows. Unauthorized keys,
actors or assessment-only access return NOT_AUTHORIZED. No nearest join,
backfill, interpolation, stablecoin peg or default rate is applied.

`.fingerprint` on the owner identifies the complete snapshot, including future
data. A selection fingerprint excludes that owner digest and unseen rows/counts:
appending or changing an unseen suffix must not change an otherwise identical
past selection. Frozen objects prevent ordinary mutation; this is not a Python
sandbox against callers deliberately bypassing private attributes.

## Verified Mini Bundles

`bundle.information_view(((record_id, key), ...))` maps explicitly selected
scalar value rows through the same selector. It rereads and validates the
owned manifest/row bytes, not cached object fields. Supported V1 source kinds
are funding_rate, fx, borrow_rate and borrow_capacity. Source ID must match the
dataset; role/unit/access must match the actual row. Rate basis, or an explicit
non-rate profile reference, must match the layer. Requested maximum age cannot
exceed the source declaration. Signed borrow consent must match.

No kind, role, overlap or checksum rule in MiniDataRowV1 is relaxed. In
particular, a Greek, haircut or ratio cannot be disguised as an old risk/mark
row; use explicit typed revision records. Unsupported mappings fail closed.
The shared limits remain128 keys,4096 revisions and1MiB canonical data.

## Financial Callback Binding

Only the isolated native-currency strategy route accepts the keyword-only
`endpoint.backtest(financial_request=..., strategy=..., information_view=view)`.
Inside `on_order_event(context)`, `context.information(key)` uses the actual
context received timestamp for both query axes and carries decision/event IDs.
The callback cannot supply a later query clock to that method. Existing
callback calls and metadata remain unchanged when no view is supplied.
The bound object retains detached visible selections only, not a reference to
the full owner or its hidden future rows, including in its private fields.

Information availability does not create another callback or native event;
queries occur only at existing received observation boundaries. This Python
binding does not add information rows to the native financial envelope, change
funding settlement, price/risk data, inventory, accounting or RNG. It also does
not prove arbitrary Python consulted no other data. Snapshot provenance in final
metadata is separate from each actor-visible selection identity.

Static orders, family routes, bar endpoints and WFO currently reject this new
keyword before execution. Their historical qualified information paths are not
replaced. Native/event integration, source authenticity and venue fidelity are
separate claims, not implied by accepting a typed view.
