# Target Work Transport - Source And Offline FFI Result

15 November2026UTC. **PASS_SCOPED_SOURCE_AND_OFFLINE_FFI_WITH_RETAINED_HARNESS_FAILURE**.
[Admission](LEGACY_TARGET_TRANSPORT_ADMISSION.md),
[finite recovery](LEGACY_TARGET_TRANSPORT_SUCCESSOR.md),
[receipt index](legacy_target_transport_result.json) and
[16.7](../../../upgrade/implement.md#q121-16-7).

## Implemented And Qualified Scope

Direct target typed/dictionary and shared-target native methods accept optional
keyword-only `work_capture=None`; prepared `execute_score` accepts the same
fresh capsule. Matrix `actual_work_v1()` and capsule `snapshot()` expose a frozen
batch; `as_dict()` returns independent copies. No counter comes from score rows,
trade counts, requested bars or retained detail. Unknown route owners remain
explicitly unavailable. No extra execution obtains counters.

| Concern | Implemented behavior and evidence |
|---|---|
| Identity | Fresh bounded capsule, checked process-local call ID, complete request roster, input ordinal and explicit output-row ordinal after sorting. Duplicate candidate labels do not collapse physical executions. |
| Native ownership | Original target probe captured outside panic/row adaptation; native failure, native success followed by adapter failure and queued nonexecution remain distinct. |
| Information rights | Parent receipt of a worker outcome, not publication, authorizes exposure. Unreceived counters/status/reasons are masked. Paired tests mutate private invalid/late/duplicate/out-of-range publications without changing authorized frozen data. |
| Failure custody | Preserve original errors/panic payloads, received prefixes and unknown roster entries on send/receive/recovery failure. Native commits do not become zero because adaptation fails. No retry. |
| Python allocation | Allocate prepared Python matrix under active/capture guards before successful freeze. Injected allocation failure retains original MemoryError/native prefix and no claimed output mapping. Process-fatal OOM survival is not certified. |
| Lifetime | Freeze once; later worker writes, capsule/request reuse, reset/close or mutated dictionary copies cannot change saved snapshots. Active-batch guard releases on ordinary errors/unwind and remains active through matrix allocation. |
| Compatibility | Existing score_columns remains exactly ten columns; score/dictionary/metric-adapter bodies are token-identical. Default and observed Rust rows/fingerprints match. New synchronization/custody behavior is explicit, not an accounting change. |

Transport schema is `quantbt.execution.actual_work_capture.v1`; original probe
schema is separately declared as `quantbt.execution.actual_work.v1`. Version
marker `EXECUTION_ACTUAL_WORK_CAPTURE_SCHEMA_VERSION=1` is registered only by
new native source. An older wheel is not credited with this capability.

## Actual Verification

All source writers finished before seal. Reviews found and corrected source-
budget/log-auth/import-pin weaknesses; explicit capture/signature proof; missing
output mappings/schema separation; unreceived publication metadata and final
Python-allocation lifecycle gaps. Corrections and negative tests preceded the
initial source/compile run. No known in-scope defect from those reviews remains.

| Gate | Observed result |
|---|---|
| Initial pure/architecture | 32PASS and architecturePASS. Interpreter, toolchain, libpython, NumPy/pytest and their active installed dependencies pinned:3,366pins. |
| Compile | One offline test-target compilation succeeds; libpython passed only to selected test target, not global RUSTFLAGS. No wheel/native installation. |
| Initial harness result | FAIL_RETAINED before any Rust unit: Cargo verbose stdout has188 lock-identifiable build-script lines mixed with JSON; the original JSON-only reader fails. Not a financial or Rust-unit failure. |
| Recovery | 14new purePASS/architecturePASS; original32PASS reused after exact pin verification. Strict JSON + locked-package prefix parser keeps complete raw streams and rejects unknown text/status/artifacts. |
| Rust execution | Retained authenticated executable runs once:74PASS,0failed/ignored. New named witnesses35capture+18prepared=53, included in74; all53 found exactly once in authenticated log. |
| Cleanup/reconciliation | Both host cleanupsPASS;3,491successor pins and all3,366original pins rechecked. All failures and original source/build logs retained. |

Total distinct executed PASS nodes:46Python +74Rust =120. This is not120new
financial studies or public endpoints.0Python financial endpoint calls,
optimizer proposals, timing samples, wheel builds, network or CI/release calls.
Only one compilation; recovery does not rebuild or repeat any unit/account.
Rust tests include authored tiny execution fixtures and metadata-only Python
attachment, not installed public-route or long-study certification.

The compiler emitted existing warnings and a Clone/FromPyObject deprecation for
the new frozen class under pinned PyO3 0.29. It is retained, not suppressed;
this report does not claim a warning-free or future-library-migration proof.

## Resource Evidence

Combined commands114.559987753s including87.257742109s failed harness command;
two cleanups2.471322346s/2.184411787s. Peak owned RSS816,402,432B and scratch
264,069,120B. One Cargo job/numeric/test thread; no per-OS-thread compiler or
speedup claim. First cleanup checked163hostPIDs/3,485protected files and removed
551Cargo+34synthetic pytest files/two internal links without following them.
Second checked173PIDs/3,561protected files and removed one synthetic file.

Observed cleanup free-space deltas are+243,834,880B and+20,480B respectively;
final receipt free9,317,253,120B/6,124,831inodes. Combined retained13,205,504B/
32MiB at cleanup includes9,123,768B exact test executable and all failed evidence;
two empty scratch parents8,192B remain. Later index/report metadata is additional.
No source/data/account/distribution/environment/offline-dependency deletion.

## Still Required

Python legacy bridge consumption, exact native wheel and actual public controls
are not certified by source/offline-FFI tests. Other session/intrabar/Numba and
WFO/package owners, complete disjoint leaf joining, full current Carry28x128,
matched Mode1/affected performance, reset/cancel/soak and16.8remain mandatory.
No full-legacy telemetry, all-profile ownership, current installed capability,
whole16.7PASS, economic improvement or release-ready claim.
