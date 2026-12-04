# Signal WFO - Review And Architecture Successor

17 November 2026 UTC, under the owner
[completion contract](COMPLETION_EXECUTION_CONTRACT.md) and
[source admission](SIGNAL_WFO_WORK_SOURCE_ADMISSION.md). Two independent
read-only reviews found no concrete change to financial calculations or Python
schema/custody behavior. They did identify missing lifetime tests and an
inherited concurrency gap: reset only observes `running`, so reset/close and a
new score can race. Generation must not change while an invocation is being
captured or finalized.

## Narrow Source Resolution

- Add a small shared RAII exclusive-activity lease for existing signal and
  target runtimes. Reset/close/score use the same atomic admission; recheck
  closed under that lease. Hold it through work finalization and release on
  every error/unwind. Do not change single-caller financial execution, worker
  order, policy, request hashes, metrics or cancellation semantics. A concurrent
  incompatible operation is rejected, never silently interleaved.
- Author focused Rust tests for lease release on unwind, no concurrent reset/
  close/score mutation, stable lazy runtime IDs and same-capsule contention.
  Add a returned-complete batch containing a recovered/unwound row to the cold
  parser tests. Synthetic probe tests are not actual-account panic witnesses.
- Architecture rejected `native_wfo.py` at1047lines versus the existing1000
  limit. Move audit-input validation to its existing support module, and
  execution/adaptation custody to its existing capture module. Remove repeated
  convenience-call branches. Keep the direct default-off native call with no
  optional keyword/capability inspection and preserve public signatures. Do
  not raise the threshold or add an exception.
- Specify/test pre-admission behavior: failed input/ingestion/budget checks do
  not dispatch, allocate or consume a capture; callers may correct input and
  use that still-unarmed capsule. Once native admission begins it is one-use.

## Evidence And Admission

Keep initial collection FAIL and architecture FAIL. The713pure PASS remain
historical source-bound evidence; after the extraction, rerun the affected
signal adapter/parser files and new harness tests. Reuse only the exact six
unchanged pure files after checking source/module dependencies. Run current
architecture and all299retained target-call wire readbacks; do not replay
accounts. Archive exact review preimages and seal a fresh source registration.

All prior debit remains in600source-command seconds,02:00UTC18November hard
stop,512MiB RSS/48MiB retained/32MiB scratch,5GiB reserve plus forecast. Still no
Rust execution/compile/build/native accounts/optimizer/network/CI/release.
The shared activity change expands the future affected native-test/artifact
map; no old target lifetime or current a678wheel becomes a current-source PASS.
