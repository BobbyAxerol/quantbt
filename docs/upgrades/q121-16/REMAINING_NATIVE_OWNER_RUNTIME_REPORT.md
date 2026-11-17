# Remaining Native Owners - Exact Wheel And Public Controls

17 November 2026 UTC. **SCOPED_EXACT_NATIVE_AND_PUBLIC_CONTROLS_PASS**.
Q121-16.7 and Q121-16.8 remain **OPEN**. These are synthetic accounting and
telemetry controls, not alpha economics, a latency benchmark or release approval.
[Admission](REMAINING_NATIVE_OWNER_RUNTIME_ADMISSION.md),
[storage successor](REMAINING_NATIVE_OWNER_RUNTIME_STORAGE_SUCCESSOR.md),
[thread-plan reconciliation](REMAINING_NATIVE_OWNER_PARALLELISM_RECONCILIATION.md),
[machine index](remaining_native_owner_runtime_result.json).

## Scope And Artifact

The source implemented in `dc0638989491b005c3e64d47e463b72e2d0f36b5`
now has one matching default release native wheel. There were no production
source changes in this qualification lane.

| Identity | Value |
|---|---|
| Native version | 0.4.4 candidate; not published |
| Wheel SHA-256 | `7c97b682884583b5f184ac31c490e0f0b7a9fd59c181dd85626ee81788a6a0f4` |
| Extension SHA-256 | `5eb6f0a0ed4a39ce24923d5e7e36697e65cd6cc349557aa0319f2b71df4fd917` |
| Build | Offline, locked, release, default features; one producer |
| Boundary | RECORD, origin, source/output seal and route/unit handshake PASS |

The former `796637c2...` wheel remains valid historical evidence for its source;
it is not silently relabeled as the current generic/intrabar artifact. Exact
current Rust/dependency identity permits reuse of 686 Rust source-unit witnesses
and 521 Python source witnesses. Those counts are **reused**, not tests executed
again against this release wheel. This lane additionally ran 22 pure tests,
startup, actual controls, two cold audits and final architecture checks.

## Executed Population

| Population | Input slots | Execution crossings |
|---|---:|---:|
| Five generic kinds, score/audit, capture off/on | 20 | 20 |
| Three intrabar kinds, score/audit, capture off/on | 12 | 12 |
| Six mixed kinds, two prepared projections, capture off/on | 24 | 4 |
| Total | **56** | **36** |

Generic kinds are command tape, strategy IR, dynamic portfolio targets, atomic
package and bounded package. Intrabar covers terminal exit, triggered protection
and liquidation. Prepared projections are `evaluate` and `evaluate_score_columns`.
These are not optimizer trials. Each six-row prepared batch is one crossing,
not six crossings. Two stale-binding rejections execute no financial account.

All 56 slots completed on their first financial attempt. Full original native,
typed and public outputs were retained before assertions. Capture-off/on money,
positions, fills and metric outputs match by the declared bitwise contract;
masked arrays and scalar types are preserved. Reset/rebind, stale binding and
retained original output/work across runtime reset/close passed. Cold recovery
reads saved packets; it does not rerun an account or reconstruct a live owner.

## Independent Accounting

Tiny fixtures start at 1,000 units. Fee is the binary-exact **1/128 per side**
for arithmetic verification, not a proposed trading cost; liquidation uses zero
fee. No funding or slippage. The literal expectations below were frozen before
execution and checked for each applicable score/audit/capture variant.

| Fixture | Terminal equity | Fees | Turnover | Commands / fills |
|---|---:|---:|---:|---:|
| Command tape | 998.4375 | 1.5625 | 200 | 2 / 2 |
| Strategy IR | 998.4375 | 1.5625 | 200 | 4 / 4 |
| Dynamic targets | 996.875 | 3.125 | 400 | 4 / 4 |
| Atomic / bounded package, each | 998.4375 | 1.5625 | 200 | 2 / 2 |
| Intrabar terminal | 998.4375 | 1.5625 | 200 | 2 / 2 |
| Intrabar protection | 993.4765625 | 1.5234375 | 195 | 2 / 2 |
| Intrabar liquidation | 0 | 0 | 2,980 | 1 / 2 |

Package controls retain the intended open inventory `[1, -0.5]`; it is not
flattened for reporting. Intrabar liquidation has an explicit committed exit
fill. Generic liquidation's different convention must not be converted into
invented fill counts. These controls establish the stated engine contracts,
not venue-realistic liquidation or strategy profitability.

## Observed Work

Capture-on contains **28 measured native account starts in 18 captured calls**.
Capture-off has 28 valid input slots but no probe; its measured work stays null,
not inferred from the input population or copied from the paired arm.

| Captured owner | Starts | Entered / completed metric steps | Opening observations | Commands | Fills |
|---|---:|---:|---:|---:|---:|
| Generic FullSession | 20 | 100 / 100 | 20 | 56 | 56 |
| Intrabar | 8 | 40 / 40 | 8 | 14 | 16 |

Commands total 70 and committed fills total 72. The two metric-step units are
different: FullSession metric calendar and intrabar delayed metric calendar,
both including their actually observed opening. They remain row-local;
**no combined scored-bar total is reported**. This closes these direct/prepared
native controls, not strategy generation, Python callbacks or all six counters
for every full WFO route.

## Failures And Resources

The initial whole-disk-forecast admission stopped before registration, tests,
build or finance. A prospective scratch forecast changed from 2 GiB to 768 MiB,
based on the retained reference producer, without changing the 56-slot roster,
output caps, 96 MiB retained ceiling or 5 GiB disk reserve. That failure remains.

Original prepared diagnostics contained auxiliary thread-plan values 4 although
numeric environment limits and native workers were 1. Historical auxiliary
thread activity was **not measured**. Financial parity remains supported, but
these controls do not certify strict one-thread performance. One new explicit
all-1 constructor/close control passed with zero requests/accounts. Its first
pre-import config-hash failure remains; the unused control then used a fresh
source-bound config. No wheel or financial account was retried.

Guarded commands, including failures and final architecture: **250.219122 s**.
Separate conservative bookings are 600 s planning and 120 s reporting; cleanup
is measured separately. The release build took 237.532499 s, sampled process-tree
RSS 1,087,356,928 bytes and scratch 142,774,272 bytes. Financial controls took
3.478339 s; this is execution cost, **not a matched performance result**.
Largest retained main packet: 67 arrays, 1,824 raw array bytes, 29,159 JSON bytes.
All complete-output guards passed unchanged; fixed-fixture forecasts are not
general static proofs for arbitrary reflective objects or exception text.

Host cleanup checked 185 PIDs and 50,860 protected files. Only 337 registered
inactive scratch files were removed, no links; scratch is zero. Observed free
increase **139,304,960 bytes**; final free 6,523,936,768 bytes / 5,887,397 inodes.
Retained at cleanup was 5,853,184 bytes, before report/preimage publication.
Wheel, complete outputs, old failures, source/preimages, data, environment and
offline dependencies remain. [Cleanup receipt](../../maintenance/Q121_16_7_REMAINING_NATIVE_OWNER_RUNTIME_CLEANUP.md).

## Remaining Obligations

Standalone interactive/reactive and transactional observation, remaining routed
Numba/portfolio producers, full public WFO joins, financial bar-controller scoring
calendar, active cancellation/reset and sustained resource soak remain required.
Affected performance disposition and final Q121-16.8 artifact/installed-consumer/
310-record/96-work-package closure also remain. No optimizer, research-study
replay, private alpha, external data, CI, push or release was performed.
