# Reactive Reducer Transport Source Qualification

18 November 2026 UTC; baseline `5b57cc0`. Q121-16.7 remains open.
Status: **SOURCE_CUSTODY_PASS / NATIVE_AND_PUBLIC_RUNTIME_NOT_RUN**.

## Implemented Scope

- Four existing native runner/output classes now have a separate
  `scoring_work_snapshot()` getter and a versioned reducer marker. Getters read
  the existing shared owner; they do not run or finalize an account/scorer.
  Their Rust implementation and 19 named integration/getter witnesses are
  authored, not compiled/executed in this lane.
- Strict immutable Python receipts preserve exact uint64 counts, selected
  bar/daily population and unavailable/invalid prefixes. They never derive
  `scored_bars` from marks, days, input length or native execution steps.
- Explicit `ReactiveWorkCaptureV1(..., scoring=True)` checks the marker and
  exact owner/output getter surface before capture mutation. Physical V1
  metadata and default consume payload stay unchanged.
- Scalar/original-metric/process/batch/cold-OOS source routes propagate the
  opt-in and harvest before disposal. A separate process envelope validates
  PID, generation, request and binding; both sidecars remain available even
  when physical validation fails. Original financial exceptions keep priority.
- The existing `capture_actual_work(..., reactive_scoring=True)` context joins
  reducer rows to physical invocation/task IDs. Its separate
  `reactive_scoring_snapshot()` does not change the physical V1 view.
  Default request identities are unchanged; only the explicit opt-in uses V2.

Native/reducer joins check execution status, scorer availability and valid
entered/completed counts. Returned scored executions need finalization;
disabled cold audit remains unavailable, not zero. This is computation
observability, not a trade metric or proof of causal/economic benefit.

## Actual Verification

**303 unique new source cases + 226 focused regressions = 529 cases**, with
architecture PASS. Tests load isolated source and injected owner/IPC doubles;
there is no real process fork, native extension, account, optimizer, fit, JIT,
build or network call. Import census retains that limitation explicitly.

The new cases cover exact scalar/container validation, immutable copy/pickle,
batch order/size, disabled/default probes, pre-mutation old-wheel rejection,
owner/output agreement, source/process identity, missing/invalid receipts,
failure-prefix custody, original-error priority, batch reuse and cold audit.
Actual source method coverage is not installed endpoint qualification.

Current source can reject an explicit scoring request on an incompatible wheel.
That negative source proof is not a certificate for the newly authored native
getter on a built wheel. Original-result Python metric reduction remains a
separate unmeasured owner; native objective receipts do not certify it.

## Failures And Reuse

All failed attempts, JUnit/logs, preimages and costs remain under
`.maturin/q121-16-7/attempt-001/reactive-reducer-transport-01/`.

1. A pool-only fixture omitted the scalar-present flag, then accidentally
   crossed adapter output projection with an incomplete payload. It now uses
   an explicit scalar-runner double; no production validation was bypassed.
2. The first continuation formed `tests/tests/...` deselection IDs and
   unnecessarily repeated 275 already passing source cases. Those executions
   stay in the work/cost ledger and are not counted as 275 new cases. Later
   continuation uses exact collected/JUnit identities.
3. A prelaunch seal compared an absolute source pin with a relative path;
   read-only diagnosis confirmed only the intended test changed. No child ran.
4. One imported fixture omitted its explicit `native_cold` dependency; the
   corrected source fixture then passed all remaining cases.
5. Regression found new-helper imports even when scoring was disabled. The
   default path now checks exact bool locally and imports reducer helpers only
   on the opt-in branch. Affected process/source cases were requalified;
   unrelated PASS nodes were reused by their unchanged dependencies.

## Boundaries And Next Gates

The frozen [contract](REACTIVE_REDUCER_TRANSPORT_CONTRACT.md) and
[admission](REACTIVE_REDUCER_TRANSPORT_ADMISSION.md) preserve 128 KiB reducer
root/64 participants and the existing 64 KiB scalar process bound. This does
not raise financial/native/public output caps or provide live mutable owners.

Required next: source-bound offline native compilation/execution of the 19
named witnesses, then exact-wheel class/handshake and bounded actual
single/batch/process/WFO controls. Register that runtime lane before launch.
Scoring-calendar mapping, original Python metric work, complete six-counter
ledger, broader performance/soak, final artifacts/installed consumers and all
remaining 16.7/16.8 requirements remain open. P0--P3 execution-clock/default
changes remain separately awaiting approval. No CI/release or phase PASS.

Machine [index](reactive_reducer_transport_source_result.json) records exact
source/test dependency reuse, all actual command costs, resource peaks and
host cleanup/custody. Source/test/artifact/economic evidence is retained;
only exact inactive lane scratch is eligible for cleanup.
