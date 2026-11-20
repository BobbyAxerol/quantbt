# Order Ambiguity Compiled Numba Admission

20 November 2026 UTC, baseline `e958d1e`. Previous turn PROGRESS: Python source
fix/272current nodes/89original public returns and full cold parity committed.
Under [Q121-16.7](../../../upgrade/implement.md#q121-16-7),
[P0--P3 authority](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [completion contract](COMPLETION_EXECUTION_CONTRACT.md).

## Frozen Actual Work And Expected Evidence

Use exactly the current five-bar public fixture, account20000/leverage3,
fee0.0004/slippage0/fundingoff and declared V3 clock. Run static fill/cancel/
expiry/untouched/waiting x long/short:10public Python-backend calls with JIT
enabled, not10new optimizers. Reuse the source lane's exact interpreter outputs,
not another interpreter/account pass. The first case also runs one independent
private kernel control with all three optional history arguments omitted.
Total maximum10public+1private financial dispatches; no account retry/replacement.

Register existing reference folders before outcomes. Validate source/frame/recipe
identity and qualified interpreter reference status first. Fresh Numba CPUDispatcher,
DISABLE_JIT=0, nopython overloads/objectmodeFalse and actual original kernel
crossings must be observed. A Python function/py_func fallback is not PASS.
Legacy None signature keeps its full old return tuple byte-identical to the
history-enabled kernel on the same tiny account, including lifecycle counters.
No new history field may change current fill ambiguity0 versus historical2/bar1.

Complete public result, original raw kernel result and input, signature/call
records are stored before assertions. Compare financial paths against sealed
interpreter results: equity/margin absolute1e-9, returns1e-15, fees/funding1e-12,
positions/qty/prices/IDs/status/history exact. No relative tolerance, risk/fee/
objective/parameter change, trimming, disabled checks or financial replay.
Private legacy tuple comparison is exact dtype/shape/bytes/scalars, not tolerance.
Known waiting/never-observed remains null, observed/no ambiguity0, no phantom fills.

One fixture per fresh process after predecessor PASS, original outputs durable
before checks. Source/harness gates and zero-account preflight precede controls;
full cold readback/architecture/custody follow. Compiler/request/capture failure
retains intent/error and stops, no automatic account or successful-case rerun.
Any required typing repair needs recorded source-only diagnosis/requalification
before continuation; no change is presumed needed by this admission.

## Resources, Artifacts And Cleanup

Lane `.maturin/q121-16-7/attempt-001/order-ambiguity-numba-01`; hard stop
20November2026 13:30UTC. One worker/numeric thread, RSS2GiB (source512MiB),
first control<=600s (two signature compilations), others/source<=120s;
total1200commandseconds including180final custody. Scratch256MiB,
retained96MiB+16MiBpublication/Git; RAMavailable>=512MiB, inodes10000,
diskreserve>=5GiB plus whole368MiB remaining forecast. No Rust native imports,
build/wheel producer, model fit/optimizer, data/network, CI/release or default.

Set a fresh NUMBA_CACHE_DIR solely in this ignored scratch. Preserve every
exercised JIT cache file in a hash-pinned lossless archive before cleanup;
record NumPy/Numba/llvmlite/Python/platform and nopython signatures. Do not edit
or clear current global/env/dependency caches. No performance promotion from
these correctness witnesses or cold/warm timings. Actual physical work not
observable inside the compiled kernel remains distinct from Python dispatches.

Archive current docs before updates, every changed used harness before successor
edits, and seal only after writers close. Full public/input/raw tuples<=2MiB
each; preserve complete overflow, never truncate. Parent is the source lane's
final protected delta; host PID/FD/maps and two full protected hash passes before
deleting only exact ignored inactive scratch. Keep source/Git/owner hunk/data/
alphas/env/all FAILs/receipts/current native wheel. Native history/FFI/chronology/
CountOnly/checkpoint/installed and whole16.7/16.8remain mandatory, not waived.
