# Reactive Reducer Transport V1 Freeze

18 November 2026 UTC, baseline `5b57cc0`; continuing Q121-16.7 authority.
No P0 clock/default change, scorer change, automatic scored-bar conversion,
new financial endpoint or complete-ledger claim.

## Native Sidecar
Add `scoring_work_snapshot()` to the existing single runner/output and batch
runner/output. Export `REACTIVE_REDUCER_WORK_SCHEMA_V1` equal to
`quantbt.reactive.reducer_work.v1`. The existing physical-work V1 payload and
default consume payload remain unchanged. Native capture is already opt-in;
read the retained shared owner, never re-execute or finalize a scorer on read.

Single/participant exact fields:
`schema, request_fingerprint, role, status, candidate_index,
shared_callback_owner, scoring_status, owner_invalid_reason, receipt,
scored_bars, six_counter_complete`.
Roles and execution statuses retain physical-work meanings. `scored_bars` is
always null, completeness false. Shared callback root additionally contains
`candidate_work` in exact declared participant order; it has no scorer receipt.

`receipt` is null or an exact mapping of `entered_marks, completed_marks,
bar_samples, daily_samples, finalization_attempts, finalized,
selected_population, selected_samples, invalid_reason`. Counts are exact uint64,
not bool/float. Selected population is null/bar_returns/daily_returns; samples
are null until finalization. Invalid reason/owner reason is null or bounded
canonical text (<=128 ASCII characters). No aliases or implied account PnL.

Scoring statuses:
- `NOT_APPLICABLE_CALLBACK_ONLY_OWNER`: shared batch callback, null receipt.
- `NOT_APPLICABLE_SCALAR_METRICS_DISABLED`: no native scorer, null receipt.
- `NOT_OBSERVED`: scorer enabled but no mark entered, null receipt.
- `PREFIX`: receipt exists, not finalized and not invalid, known work only.
- `FINALIZED`: one successful finalization, balanced entered/completed marks,
  no invalid reason, selected count equals its accepted sample stream.
- `INVALID`: owner/receipt invalidation or inconsistent terminal receipt.

Invalid receipts preserve typed bounded prefixes, not complete totals; no
invented zero. Unknown fields/status/populations reject. A finalized receipt
does not prove account success or independent OOS. Root sidecar cap128 KiB,
max64participants; source/process scalar packet cap64 KiB remains unchanged.
No financial/public/native packet cap is raised.

## Python Capture
`ReactiveWorkCaptureV1(binding, *, scoring=False)` is additive, exact bool.
False retains all original probe calls/payloads. True requires the new exact
native marker plus owner/output getter surface **before** native capture begins.
Existing `metadata()` remains physical V1. Separate `scoring_snapshot()` returns
a strict detached `ReactiveReducerWorkSnapshotV1`; `scoring_metadata()` is null
when not requested, otherwise the exact envelope:
`schema,binding,producer_pid,required,capture_error_type,native_work,
caller_lineage_qualified,six_counter_complete`.
Envelope schema is `quantbt.reactive.python_reducer_capture.v1`; required true,
lineage/completeness false. Preserve original errors and any valid physical
prefix if scoring capture fails. Normal returned scored execution cannot
silently succeed with a missing/invalid required receipt. Compare original owner
and output getter before consuming output. Do not change returned finance.

## Process And WFO
Add explicit exact-bool `scoring_work=False` to existing score/metric delegation;
true requires physical binding and compatible executor capability before worker
dispatch. Never transport a live capture owner. A separately versioned process
score sidecar has `schema,session_id,generation,request_id,worker_pid,binding,
capture`, schema `quantbt.reactive.process_reducer_work.v1`; capture is the
Python scoring envelope above. Default responses/physical V1 remain unchanged.
Validate exact generation/request/PID/binding before adaptation/discard; retain
original error even if the sidecar is malformed. New process scalar metadata
stays within its existing64 KiB bound. Reuse source-local helpers, no new IPC
account engine or worker type.

Expose an explicit whole-WFO opt-in only when all requested source routes can
propagate/harvest it. Do not advertise through WFO before source+runtime proof;
until then low-level/process capability and whole-ledger status stay separate.
Native receipt does not observe subsequent Python original-result metric work.
Old wheels reject explicit new requests before mutation; no fallback to N bars.

## Source-Local Opt-In And Cross-Checks
The existing `capture_actual_work` context adds exact-bool
`reactive_scoring=False`; true requires the existing reactive/lineage owners.
Expose `reactive_scoring_snapshot()` separately, leaving physical V1 metadata
unchanged. Each reducer row shares the physical invocation/task identities;
source custody records raw capture/transport, original outcome and errors.
The request identity is V2 only for this explicit opt-in; default identities
and RNG are unchanged. Every requested route must harvest before disposal.

Validated physical/reducer rows must agree on execution status, scorer
availability and, for valid receipts, entered/completed observations. Returned
scored runs require finalization; disabled cold audit remains unavailable.
Invalid prefixes stay retained without enforcing repaired/finalized totals.
Process validation failure still retains both raw sidecars before discard;
the original financial error retains precedence. These are source joins, not
an assertion of actual process/whole-WFO qualification before runtime proofs.

## Mixed Batch Outcomes
A normally returned batch means the shared orchestration completed, not that
every candidate succeeded. A physical/reducer participant with matching
`FAILED` status may retain its own prefix or finalized-prefix receipt while
the root and healthy candidates are COMPLETE. Preserve the candidate-error
payload without inventing completion or totals. Only COMPLETE participants
require a valid finalized receipt on a returned batch; failed participants
remain failed even if their numerical reducer finalized its shorter prefix.
ACTIVE participants, status/identity disagreement and invalid COMPLETE
participants still reject. Single-run and shared-root completion rules do not
change. This clarification restores opt-in compatibility with the existing
native candidate-local error contract, not a new financial policy.
