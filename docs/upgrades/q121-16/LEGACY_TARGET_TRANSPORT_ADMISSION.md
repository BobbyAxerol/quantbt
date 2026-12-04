# Legacy Target Work Transport - Source And Offline FFI Admission

15 November2026UTC. Continuation under the [completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[16.7](../../../upgrade/implement.md#q121-16-7), guide15-W01/W02/W04/W06 and
[qualified target owners](LEGACY_TARGET_OWNER_REPORT.md). Previous goal turn
made source/Rust progress in142cbe8; its receipts remain unchanged.

## Contract And Scope

Transport the existing invocation probe, not a new counter/account engine.
Add a bounded, fresh caller-owned capture capsule and frozen scalar exports in
a focused native module; direct target typed/dictionary and shared-target calls
accept an optional keyword-only capsule. Prepared `execute_score` accepts the
same optional capsule and matrix `actual_work_v1()` exposes the same frozen
batch snapshot. Legacy calls/defaults, dictionary/score columns/ten-column order,
metrics, target/terminal fingerprints, admission and accounting stay unchanged.

A capture binds a full input roster before dispatch: process-local unique call
ID, input ordinal, request fingerprint, and prepared runtime/generation plus
candidate/fold/scenario identity when applicable. Identical or duplicate bindings
remain different physical ordinals; cost sorting cannot change those identities.
Record the output-row ordinal explicitly after terminal row sorting; a failed
batch that returns no matrix has no invented output-row mapping.
Use checked identifier allocation and a finite positive max_rows<=65536; reject
capacity/reuse before execution. IDs are not work counters or account starts.
No mutable last-result on reusable request/runtime, global work ledger or probe
in cloned account/preparation. Existing non-target routes remain explicitly
unavailable until their actual owner is qualified; never copy zero metric slots.

Preserve native snapshots before row/output adaptation can fail. Prepared
workers retain actual target probe status on native error/panic and adapter
error; cancellation before native execution is explicit and distinct. Existing
running cancellation semantics and optimizer/scheduling order do not change.
Parent receipt of each worker outcome, not merely worker completion, establishes
the caller's information frontier. On send/receive/recovery failure keep the
returned prefix and full roster; unreceived rows have unknown counts, never
future details or measured zero. Freeze exports when the call terminates;
late workers/reset/close cannot mutate that frozen snapshot. Live getters deny
access. A mutex/telemetry-finalization problem cannot replace the original
financial error or panic, invent a result, trigger retry or silently certify
complete capture. A separate capture status distinguishes native success from
later adaptation/transport failure.

Public changes remain opt-in and additive. Runtime/native capability is not
claimed on an old wheel. Python bridge consumption and unqualified routes still
require their own final source/native/public proof; no fallback-to-old inferred
counters. No full Carry study, optimizer, benchmark, wheel or release here.
The batch transport uses `quantbt.execution.actual_work_capture.v1`, separately
declaring original probe schema `quantbt.execution.actual_work.v1`; do not give
different batch/probe layouts an indistinguishable schema identity.

## Implementation, Proof And Invalidation

Write scope: focused `rust/native_event/src/execution_work_capture.rs` and its
tests; narrow target method/module/class registration in native `lib.rs`;
`prepared_evaluation.rs` and focused worker/transport tests; qualification
harness/source tests/docs/plan. No financial/domain owner edits in this lane.
Delegate only disjoint native modules after agreeing the capture API. Preserve
preimages of existing edited files before edits; finish/review all writers and
pin imports/source/toolchain before any test/compile execution.

Expected source/Rust witnesses cover fresh/reuse/capacity/live access; detached
frozen snapshots; received versus unreceived and late writes; duplicate/sorted
row identity; queued cancellation/unknown route; panic/native/adapter errors;
retained returned prefixes; reset/close isolation and unchanged score transport.
Authenticate Rust logs/receipts and named witnesses. Source-only exact-body
tests do not certify installed PyO3 behavior. Offline Rust fixtures/metadata-only
Python attach inside Rust tests are allowed;0Python financial endpoint calls.
Run FFI unit suite with libpython linked only for the test binary. Reuse prior
633nodes only where exact dependency identity remains valid; do not label them
fresh or reuse final FFI coverage invalidated by this patch.

Pre-seal review requires target-specific linkage rather than global RUSTFLAGS:
use offline `cargo rustc --tests --profile test --message-format=json` with
the libpython link argument only after `--`; authenticate the single reported
native test executable, save its hash before running its unit suite. No wheel
or production native binary is installed. Pin the installed NumPy/pytest and
active dependency file manifests; fresh worker pycache prefix avoids loading
unsealed global bytecode caches. Exact source checks include capture argument,
keyword-only/default annotation and delegate/adapter bodies, with negative
mutations. These fixes precede execution, not recovered PASS receipts.
Final source review additionally requires unreceived publication-specific
faults to stay private until parent receipt, including duplicate/late/out-of-
range publications. Successful prepared capture freezes only after allocating
the Python matrix under its active/capture guards. Injected final-allocation
failure must preserve the original Python error, original native prefix and
failed call with no claimed output mapping; this is not a claim about surviving
process-fatal OOM. Add paired future-mutation and allocation-failure tests before
the initial seal.

## Budget And Cleanup

Opening read16:42:21UTC; harddeadline18:42:21UTC,120minutes wall. One worker and
numeric/compiler thread. <=1800combined command seconds/900perRust command;
source commands<=600combined/180each, sourceRSS<=512MiB/compiler+Rust<=2GiB.
Scratch<=2GiB/new retained<=32MiB, RAMavailable>=512MiB/inodes>=10000;
disk>=5GiB plus remaining2GiB+32MiBpeak. No network, wheel build/staging,
Python financial account/optimizer, benchmark, CI/release or scope reduction.
New failure preserves output/debit and stops; document finite successor before
recovery under existing auto-approval, never blindly retry financial execution.

Ignored `legacy-target-transport-preimages-01` retains source originals and
`legacy-target-transport-01` owns sealed command receipts. Host cleanup only
registered inactive cargo/ffi-tests/import/pytest scratch after PID/FD/maps and
protected-hash checks; keep preimages, logs, real evidence, distributions, active
environments and offline dependencies. New native source invalidates affected
binary/export certificates. Exit is scoped source/offline-FFI qualification,
not exact wheel/public runtime/whole16.7PASS or release authorization.
