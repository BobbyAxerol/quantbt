# Primary Order Ambiguity: Compiled Numba Qualification

20 November 2026 UTC, source `e958d1e`. **Ten fixed public static controls and
one private legacy-signature control qualified; Rust and the full phase remain
open.** This extends [Python qualification](ORDER_AMBIGUITY_SOURCE_REPORT.md),
not its original receipt. [Admission](ORDER_AMBIGUITY_NUMBA_ADMISSION.md),
[recovery](ORDER_AMBIGUITY_NUMBA_REFERENCE_RECOVERY.md),
[machine index](order_ambiguity_numba_result.json).

## What Actually Ran

Exactly ten public `NativeEventBackend.run_order_commands` calls, each on the
registered five hourly bars, one BTC contract, initial account20,000,
leverage3, fee0.0004, zero slippage/funding and V3 next-open. Each fresh process
crossed the original Numba kernel once; no `.py_func`, interpreter fallback,
Rust session, optimizer, build or successful-account retry. N01 additionally
called the original kernel once with all three optional history arguments
omitted. Both real nopython specializations returned the same35-field old tuple
with exact array dtype/shape/bytes and exact scalar values.

Python3.12.13, NumPy2.2.6, Numba0.65.1, llvmlite0.47.0, JIT enabled,
one numeric thread. Signature/objectmode records and original kernel inputs,
raw returns and full public objects were stored before assertions. This is
compiled-kernel correctness evidence, not a performance benchmark or a claim
about physical instructions executed inside a compiled kernel.

## Financial And History Results

| Case, Both Directions | Actual Fills | Final Equity Long / Short | Primary History |
|---|---:|---:|---|
| Stop-limit, later fill |1 each|19,999.9592 /19,999.9608|First code2 at bar1; eventual fill code0 remains separate|
| Cancel after trigger|0|20,000 /20,000|First code2/bar1 retained after cancellation|
| Expire after trigger|0|20,000 /20,000|First code2/bar1 retained after expiry|
| Trigger untouched|0|20,000 /20,000|Evaluated, code0, no first ambiguity bar|
| Waiting child|0|20,000 /20,000|Not evaluated; code/bar null, not measured zero|

Long fill1@102 costs0.0408; short fill1@98 costs0.0392. No liquidation.
Against the original sealed interpreter outputs, maximum observed absolute
error was **0** for equity, returns, positions, closes, fees, funding and margin.
The declared nonzero absolute tolerances were not widened. Fill population,
IDs, quantities/prices, lifecycle/history and old command/event/diagnostic
tables match under their registered comparison. Complete cold readback passed
without matching, account execution or financial replay.

## Source Gates And Retained Failures

Fifteen distinct current harness nodes:13 unaffected nodes reused from the
original14-node suite, one requalified roster node and one new reference-binding
node. Architecture and zero-account identity/route/frame/direction/history
preflight passed before finance. An independent read-only review found no
concrete defect on the supported backend-owned-buffer path; it is not a
runtime certificate for arbitrary direct private-kernel inputs.

Three guarded preparation FAILs remain: incorrect saved-call ordinal binding;
Timestamp JSON serialization in a cold inventory; incorrect output column name
plus a colliding immutable finally receipt name. The failed preflight also
blocked one attempted controller launch before a child/account was created.
Successors changed only the harness, used original packets and kept the
financial roster, caps, deadline and costs. No production patch was needed.

## Retention, Cleanup And Limits

All exercised isolated compiler files (2,163,600 original bytes) were archived
losslessly into542,214 bytes, SHA-256
`6d03c5063431ff24139026d960d41726289c298cab3dc48c82a4739f76581fde`.
Source, all FAILs/preimages/logs, full inputs/outputs, interpreter references,
current wheel, private data/alphas and active/offline environments remain.
Final host owner checks, two full protected hash passes and exact inactive
scratch cleanup must be PASS in the index's required exit custody receipt.
No global cache or language-server termination occurred; approved Pylance
PID2814313 was already absent when checked.

This closes the **finite static compiled Numba** gate only. Reactive Python
source proof is retained separately; Rust producer/FFI, chronology, CountOnly,
checkpoint/reset and exact installed qualification remain required. Private
mixed-None/invalid-buffer signatures were not executed here. No public endpoint,
fill, event, estimator, objective, account policy or default changed in this
lane. R04/R05/R07, P0--P3 and Q121-16.7/16.8 remain open; no CI/release approval.
