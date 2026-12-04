# Financial WFO Strategy Ownership

Financial WFO diagnostic windows and deployment use the existing financial
session owner. A factory in `FinancialWfoExecutionV1` must create a fresh
callback actor for every execution, even when its params or input tape match
another window. Native accounts do not reset Python strategy state.

```python
def strategy_factory():
    return MyPolicy()  # A new actor, not a retained singleton.
```

The process-local identity guard claims the underlying actor before wrapping
it or constructing the financial account. Returning a still-live actor again
raises `ValueError`; an object without `on_order_event` or weak-reference
support raises `TypeError`. A slot-only class can provide `__weakref__` in its
slots. No actor is retained strongly by the guard; it does not store account,
order, model or RNG state. This is identity enforcement, not proof that an
arbitrary factory does not import external mutable data into a new actor.

`None` keeps the existing no-callback behavior. One deployment actor may keep
its state within its continuous account; this restriction concerns reuse
between separate executions, not callbacks within that account.

The bar-only `WfoCallbackActivationPlanV1` is not supported by a
`FinancialWfoWindowV1`. Passing it is rejected explicitly before the provider
builds an execution. Financial windows keep their existing sealed-policy and
first-permitted-action contract; the bar plan is not silently ignored.

## Metric Witness Freshness

`PreparedMetricWitness` checks its registered market prefix and the funding
series aligned to the requested calendar before a market/header cache hit.
Mutation produces the existing `META_WITNESS_SOURCE_MUTATED` or
`META_WITNESS_FUNDING_MUTATED` error. Closing the owner rejects further lookups
with `META_WITNESS_CLOSED`.

The signature formula and detached header copies are unchanged. Independently
registered sources with the same permitted prefix can reuse the same identity
even if unseen suffixes differ. Explicit `validate_source()` still validates
the complete registered source. Cache hits now include a requested-prefix
validation scan; this correctness change is not a speedup claim. Metadata
separately reports the retained calendar bytes.

Native preparation caches immutable supplied inputs, not mutable strategy
actors or financial outcomes. A matching input hash alone does not certify
the causality of the Python code that produced an input tape. See the
[execution boundary](adr/ADR-RP-002-strategy-engine-boundary.md) and
[WFO schedule contract](adr/ADR-RP-005-wfo-optimizer-schedules.md).
