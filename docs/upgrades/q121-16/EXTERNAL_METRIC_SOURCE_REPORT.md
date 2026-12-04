# Original Python Metric Work: Source Qualification

20 November 2026 UTC; baseline `15609dd`. Scope: Q121-16.7/R04.
**SOURCE_SCOPED_PASS / ACTUAL_RUNTIME_AND_WHOLE_LEDGER_OPEN**.
This is not a phase, performance, accounting, installed-artifact or release PASS.
The [index](external_metric_source_result.json) is valid only with its required
final custody receipt. See [admission](EXTERNAL_METRIC_SOURCE_ADMISSION.md),
[review corrections](EXTERNAL_METRIC_RECORD_BINDING_SUCCESSOR.md) and
[usage](../../actual_work_telemetry.md#python-metric-dispatch-capture).

## What Changed

The new neutral immutable recorder observes existing Python measurement
boundaries. `capture_actual_work(..., metrics=True)` enables a separate outer
view and, when reactive capture is enabled, per-invocation local/worker views.
Default calls remain disabled; existing ledger V1 output is unchanged. Metric
opt-in uses request identity V4 and ledger V2, not a silent change to V1--V3.

| Observation | Actual Meaning | Not Claimed |
| --- | --- | --- |
| `report_request` | Supported result asks its original report reducer once | Primitive NumPy work or native execution bars |
| `report_read` | Reads an existing scalar/financial score report | A second score reduction |
| `observation` | Original adapter validation or original financial daily-NAV scorer call | Another financial account |
| `return_sample_support` | Length returned by the existing canonical sample selection | Days, fills, callbacks or scored bars |

Canonical return-sample support keeps unit `canonical_returns_v1`. Financial
daily-NAV measurement has its own observation dispatch; its existing daily
support/estimator is not replaced or relabelled as canonical bar support.
The financial result report and adapter read precomputed scores. No formula,
funding, margin, execution, fee, sampler, objective, Ridge or RNG change is made.
Performance/financial scorer source hashes and existing canonical metric IDs
remain checked separately from the new dispatch schema.

## Ownership And Failures

Each record retains immutable source, operation, parent, request binding,
source-span/task context, terminal state and qualified error type. It holds no
financial result, array, callback, RNG or exception object. Copy/pickle/JSON
parsing detach container ownership. PID/thread/async-task checks reject foreign
owners; a child drops inherited telemetry context only.

Nested invocation scopes suspend the outer sink. Local and worker records are
separate producers, not duplicate accounts; reports outside invocations are
retained separately without assigning them to a financial task. A joined ledger
includes those views once. Scalar/cold routes that perform no instrumented
Python measurement may have an observed closed empty scope. Uninstrumented
caller functions remain uncovered, never measured zero.

The existing process channel carries a separate bounded metric sidecar. It
checks schema, settings, original request, session, generation, request ordinal,
PID, capture-root binding and every record binding. Detached source views also
validate their inner payload and source run/revision; detached ledger process
views rejoin the original physical epoch. All requested getters are harvested
before reset/discard, including errors, with bounded raw rejected custody.
An original financial error has priority over telemetry-finalization errors.
Post-account reporting failure does not retry finance.

Closing a prefix does not establish completion. PARTIAL records, producer
capture errors and `capture_error_type` from capacity/context failures block
completion, even if caller code caught the telemetry exception. Failed metric
operations with fully observed terminal records are distinguishable from lost
work. Malformed ERROR payloads remain renderable raw custody, not valid metrics.

## Current Tests

| Roster | Distinct Current PASS | Scope |
| --- | ---: | --- |
| Recorder/result boundaries | 49 | Default-off equivalence, canonical IDs, support exactly once, ownership, bounds, error priority, copy/pickle |
| Source/process/financial boundaries | 169 | Real neutral recorder and pure reports, simulated transport/worker functions, stale/foreign/raw custody, inner/outer ledger, exact financial method spies |
| Existing source regressions | 483 | Source capture, ledger, reactive and calendar wiring, process-calendar contracts |
| **Total** | **701** | Disjoint current source test identities |

Architecture PASS without changing limits. Final publication has its own ten
cold guard tests; they are not added to the 701 source/regression count. Earlier
joined/source rosters are retained but not added again. All source commands are
guarded against native/JIT/optimizer imports, financial execution, fork/process
creation and network. Actual process worker functions use simulated connections;
financial boundaries use source-extracted original methods and literal spies.
These are explicitly not an installed endpoint or real IPC/account proof.

Two cold diagnostics preserved real pre-correction identity counterexamples:
foreign/missing record bindings, and an incomplete detached payload incorrectly
marked complete. Diagnostic-command success means reproduction, not acceptance
of the faulty behavior. Tests now reject those cases. Source review additionally
closed the capacity-prefix completeness gap. Original sources, registrations,
logs, receipts and costs remain; no historical metric observations were invented.

## Resource And Disposition

This lane used zero native imports/accounts, actual worker processes, optimizer
proposals, fits, builds or network requests. Peak guarded worker RSS was
113,016,832 bytes (about 107.8 MiB), below the 512 MiB cap. Source commands and
final custody share the 600-second budget; retained/scratch caps are 64 MiB each,
disk reserve at least 5 GiB plus forecast. See the index/custody for measured
cost, final retained bytes, two protected hash passes and exact inactive scratch
cleanup. Source-byte history reconstruction is SHA-verified against the original
registration and does not claim original stat metadata or execution evidence.

R04 still needs actual current process/public-native measurement qualification,
expected-leaf coverage and the approved six-counter mapping. `scored_bars` is
still null, `six_counter_complete` and `whole_study_qualified` false. Old lost
public/RNG/work ledgers remain lost; no completed study/account was replayed to
recreate them. R05 strict performance disposition and remaining R07 owner
lifetimes/soak remain separate. Final core source/artifact/installed consumers
must be requalified in Q121-16.8; Rust source/native wheel were not changed here.
Q121-16.7/16.8 and overall P0--P3 qualification remain open. No default promotion,
CI, push, merge, tag, publication or release occurred.
