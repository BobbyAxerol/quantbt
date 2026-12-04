# Q121-16.7 Python Actual-Work Capture Source Qualification

15 November 2026, UTC. **PASS_BOUNDED_PYTHON_SOURCE_CAPTURE / FULL_WORK_LEDGER_OPEN**.
Authority: [admission](ACTUAL_WORK_CAPTURE_SOURCE_ADMISSION.md) and
[documented successor](ACTUAL_WORK_CAPTURE_FIXTURE_SUCCESSOR.md).

## Implemented

- `quantbt.optimization.work_capture.capture_actual_work` supplies explicit
  run-local capture, immutable detached snapshots, exact producer-manifest
  revision, parent/child IDs and a bounded record buffer. Disabled dispatch
  does not import asyncio or fingerprint requests for telemetry.
- Actual W0 strategy calls and W1/W2 prepared user calls are recorded before
  delegation, including raising/cancelled calls. Warmup, adapter-closed,
  parameter-conversion, coercion and projection are not user evaluations.
  A successful user dispatch followed by invalid output remains a successful
  dispatch, not a successful overall candidate.
- Financial-window intent precedes prepare. Request identity stays null until
  the original financial-component identity is available. Prepare, execution
  and measurement/result adaptation are distinguished, with explicit window
  clocks, source signature and retention. These are logical window records,
  not certified physical-account leaves or a full transport/lifecycle identity.
- The permitted WFO callback gate records only actual user calls, not passive
  closing-boundary wrapper calls. Callback, strategy evaluation and window
  records remain distinct populations; no parent-plus-child counter sum.
- Nested capture and foreign PID/thread/async-task mutation fail closed.
  Capacity overflow retains the prefix and fails before another dispatch.
  Original execution exceptions are preserved if telemetry finalization fails.
  No traceback, exception message, strategy or native owner is stored.

Usage is explicit; the revision below means an authenticated source-manifest
digest supplied by the caller, not a package-version string:

```python
from quantbt.optimization.work_capture import capture_actual_work

with capture_actual_work(run_id=run_id, producer_revision=manifest_sha256) as capture:
    result = endpoint.backtest(...)
source_evidence = capture.snapshot().metadata()
```

This diagnostic buffer is not the final whole-study work sink. Do not enable
unbounded callback traces or interpret `COMPLETE` span outcome as financial,
metric, coverage or six-counter qualification.

## Verification And Retained Failures

The first pure invocation had **158 PASS / one FAIL**, stopping before all
financial-method fixtures. Its synthetic namespace lacked `__package__` for
the actual body's relative import. The original receipt/log/JUnit remain.
Independent review also caught the too-wide prepared-adapter hook; it was moved
to the actual user delegate. All 17 historical PASS nodes in the changed wiring
file were invalidated, not silently reused.

Successor: **32 fresh PASS + 141 exact-source unchanged reducer/foundation PASS
= 173 distinct current nodes**. Tests cover real method bodies with test
doubles, W0/W1/W2 success/raise/cancel, prepared pre/post-dispatch errors, clock
suppression, request binding, failure phases, capacity, immutable JSON/copy/
pickle and ownership/finalization. Ordinary collection of the wiring file now
uses a cold source loader, not eager QuantBT/optimizer imports.

Architecture PASS without changing thresholds. This is source/method-level
evidence, not an installed public call, full WFO run, accounting oracle or
performance measurement. **Zero native imports/accounts/optimizer proposals,
builds, Figures, network, CI or publication** in these lanes.

## Resource And Custody

Original failed pure 5.311170s, successor pure 3.677620s, architecture 0.784889s,
host cleanup 0.753741s: **10.527420s** counted commands/cleanup, below the
original 600s combined grant; no deadline reset. Observed peak RSS134684672B.
Combined retained3493888B at cleanup within16MiB. Host checked159PIDs and
2088protected files; both registered pytest roots removed without touching
source, artifacts, old evidence, environments or caches. Empty scratch parents
remain8192B, not falsely reported as zero. Observed disk delta+4096B;
free9804648448B at receipt, above5GiB plus forecast.

## Mandatory Follow-Up, Not Waived

1. Full logical-to-physical leaf/role and cache-alias lineage, including batch
   prefixes, observer/history/deployment and explicit score/audit witnesses.
2. Execution bridge crossings and external/internal submitted-command owners;
   native committed nonzero fills, qualified scored-bar applicability/progress,
   before-close failure snapshots and versioned capability negotiation.
3. Per-owner aggregate/drained work capture for full studies, not one permanent
   row per callback. The existing WorkLedger V1 definitions are unchanged.
4. Real-account enabled/disabled parity, current fixed Carry pilot/admission,
   required unchanged full Carry study, Mode1 diagnosis/affected measurements
   and reset/cancel/soak/resource qualification.
5. Final affected core/source/installed proofs in16.8. Historical benchmark
   INCONCLUSIVE and operational failures are unchanged. No speedup or16.7PASS.

Machine evidence: [capture_source_result.json](capture_source_result.json).
