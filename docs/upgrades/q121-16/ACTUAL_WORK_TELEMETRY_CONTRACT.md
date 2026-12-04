# Actual Work Telemetry - Source Contract V1

**SOURCE_SPECIFICATION_ONLY / NOT_INSTRUMENTED / NOT_PUBLICLY_ACTIVATED.**
Authority: [source-only grant](SOURCE_PREPARATION_REGISTRATION.md),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[execution ownership](../../architecture/execution-plan.md).
Pure definitions/validators: `tools/q121_runtime/sourceprep_contracts.py`.
Runtime producers and fresh performance qualification are not part of this grant.

## Populations And Definitions

| Counter | Unit / Event | Required Authority |
|---|---|---|
| strategy_evaluations | Actual user-strategy evaluation dispatches | Evaluation dispatcher, including failed executions |
| callbacks | Actual user-event callback invocations | Callback dispatcher; not every Python/Rust transition |
| commands | Submitted execution commands, including rejected submissions | Command dispatch owner; not requested target changes |
| fills | Committed nonzero execution fill events | Execution-owner original count; each partial fill separately, no zero acceptance/report row |
| native_boundary_calls | Execution FFI invocations | Full execution bridge; not prepared-path-only batches |
| scored_bars | Actually executed scoring bars | Execution owner; requested/reused bars reported separately |

Sampler proposals are a separate ledger: COMPLETE/PRUNED/FAIL counts reconcile
to attempted slots and unique study IDs. They are not financial invocations.
Recorded cumulative/correction reports must follow their existing accounting
authority; no arbitrary report is newly treated as an additional physical fill.
The future producer must explicitly qualify each backend's definition mapping.

## Status And Provenance

MEASURED requires a nonnegative integer, exact producer revision and declared
owner. A measured zero is valid only when observed by that producer.
UNAVAILABLE has null value, missing-producer authority and a reason.
NOT_APPLICABLE has null value, explicit execution-contract authority and a
reason; it is not a manufactured zero for an unsupported or unobserved path.

Each terminal leaf records invocation ID, role and immutable request-contract
identity, which must bind account, clocks, lifecycle and output retention.
Counter values are frozen records. Allowed roles: candidate IS, counterfactual
forward, history label, observer forward, continuous deployment and selected
replay. Runtime lineage must also retain failed/partial attempted work and
mark incomplete totals unavailable; this pure terminal reducer cannot certify
an unretained failure branch.

## Aggregation And Future Hook Points

Only disjoint terminal leaves are summed, never parent WFO totals plus children.
Duplicate invocation IDs fail. One missing leaf makes that counter's total
UNAVAILABLE with the missing IDs, not a smaller observed-only sum.
The complete leaf roster must be checked against WFO's expected invocation
lineage before claiming coverage; a mathematically valid subset is not a whole
study certificate.

Capture execution-owner counters before reset/release; when sessions are
continuous, subtract the same-session opening baseline. Do not reuse mutable
account/order/model/RNG state. Strategy preprocessing/evaluation belongs to
its own permitted cutoff and lifetime, not a hidden cross-trial cache.

The future full public-call ledger must include candidate scoring, counterfactual
labels, observer work, deployment and requested final replays; optimizer cache
hits/duplicates do not imply zero native execution unless the original owner
attests that fact. Fresh/prepared/materialization/export timing stays separate.

## Non-Claims

No source helper manufactures the missing counters in the420retained WFO rows.
No old comparison is re-gated; six PASS/28INCONCLUSIVE and historical27noisy
records remain. This contract does not change economics, objective, RNG,
measurement, account continuation, output retention or a public endpoint.
Actual producer implementation, lifecycle/cancel/reset/failed-output tests and
prospective same-work timing require a separate approved scope.

## Original Numba Portfolio Owner V1

The [source-qualified portfolio extension](NUMBA_PORTFOLIO_WORK_SOURCE_REPORT.md)
uses the existing source scope, not an endpoint/account engine:

```python
with capture_actual_work(run_id=run_id, producer_revision=source_sha256,
                         lineage=True, numba_portfolio=True) as capture:
    result = original_portfolio_call()
snapshot = capture.numba_portfolio_snapshot()
```

The flag is additive/default-off. Frozen records bind original normalized
arguments, output profile, clock/symbols and task/span IDs. Raw owner V1is16uint64
words/128bytes; exact8/9financial return tuples stay unchanged. Opening-exclusive
portfolio loop steps, rebalance evaluations, submitted leg changes, committed
leg executions and liquidation transitions/tails have separate names/units.
Reversal is one signed-delta execution; liquidation zeroing is not a fill.
Unknown nonfinite submission count and saturated counters retain raw prefixes
plus explicit unavailable bits. Missing owners stay unknown, never zero.

`scored_bars` remains unavailable without a qualified reducer mapping; Numba
kernel calls are not Rust FFI. Constructor work outside legacy run, outer
facade adaptation and direct raw benchmark calls are not silently covered by
the backend lifetime. Caller-declared source revision is not producer attestation.
Source tests are not compiled/runtime/performance or whole-WFO certification.
