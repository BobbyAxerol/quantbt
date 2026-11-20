# External Metric Record Binding Successor

## Scope And Authority

Source-only continuation of Q121-16.7 under the approved completion goal and
[source admission](EXTERNAL_METRIC_SOURCE_ADMISSION.md). No account, process
worker, optimizer, native import, build, network or benchmark is authorized by
this receipt. Existing deadline and resource/output limits remain unchanged.

## Preserved Counterexample

The guarded `review` command reproduced a source identity gap: a process
envelope with correct request, session, generation, PID and capture-root binding
accepted an individual metric record with a missing or foreign binding. Its
receipt proves the diagnostic ran, not that the faulty behavior passed. Preserve
`record-binding-counterexample.json`, the original source pins and preimages.

## Correction And Tests

Validate every remote record's exact request binding before the core snapshot
parser. Retain bounded raw transport custody when validation rejects a record.
Do not change the recorder's general-purpose optional binding contract, request
identity, metric formula, canonical metric ID, accounting or result.

Negative tests cover missing, foreign and non-string record bindings, rejection
before core parsing, and raw failure custody. Requalify the affected source and
transport tests; reuse unaffected evidence only with its source pins.

The second cold diagnostic reproduced a detached-view identity gap: a minimal
JSON object without schema/run/request/PID was marked complete when its wrapper
said CAPTURED. Require canonical inner snapshot validation before completion,
join its run/revision to the source snapshot, and rejoin remote epochs to the
original physical invocation in the ledger. ERROR rows preserve malformed raw
JSON without interpreting it as complete evidence. Keep the separate original
`detached-binding-counterexample.json`; its behavior is not a PASS.

Source review also requires an explicit snapshot `capture_error_type` for
dispatches rejected by capacity or context preparation. Closing an otherwise
terminal prefix must not erase that gap. Keep the first qualified error type,
not an exception object; inner/outer ledger completion and returned worker-score
acceptance must reject a capture fault. ERROR responses can retain the prefix.
This new unreleased capture schema remains strict; no older saved diagnostic
receipt is rewritten to include fields it did not observe.

## Financial Measurement Coverage

Record the existing financial WFO daily-NAV scorer invocation once, and the
financial metric adapter's precomputed-score read separately. This is dispatch
instrumentation, not a second reduction or a new estimator. Keep financial
scorer/metric-contract source and IDs unchanged. Source-level method tests are
not installed endpoint, IPC or native-account qualification.

## Exit

Pure/source tests, architecture, source-history reconciliation and exact scratch
cleanup must pass before publication. R04 whole-study/six-counter coverage and
runtime/installed qualification remain open; metric calls and sample support
must never be relabelled as native scored bars.
