# P0 Typed Chronological Native Boundary Result

19 November 2026 UTC; baseline `2578482`.
[Admission](EVENT_CHRONOLOGY_REQUEST_FFI_ADMISSION.md),
[machine index](event_chronology_request_ffi_result.json),
[approved plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).

## Implemented Boundary

The exact0.4.4 native candidate now exposes immutable
`NativeChronologicalTemplateCoreV2` / `NativeChronologicalRequestCoreV2`, a
non-thread-shareable runner and frozen `NativeChronologicalOutputV2`. These wrap
the existing Rust library request and FullSession; no account, matching or
metric calculator is duplicated. `FullPreparedMarketCore` storage is shared.

Expiry travels as int64 UTC nanoseconds plus a boolean presence mask. A present
`-1ns` is not absent expiry. Shapes, source-command u32 range, explicit clock
boundaries, bundle and profile are validated; no legacy bar/index coercion.
The specific `native_event_chronological_request_v2` capability and versioned
descriptor distinguish this surface from old wheels and legacy V1. Existing
classes/defaults/registry stay unchanged. This is a static tape surface, not an
IR/callback/WFO capability promotion.

One detached execution call runs the whole static tape in Rust without per-bar
Python callbacks. Preparation/getter/export calls are additional boundaries;
this is not a claim that an entire public request costs only one boundary.
The runner keeps the last completed Rust output before Python object adaptation.
Its explicit reset/close cannot invalidate returned outputs; diagnostics name
the last completed attempt rather than presenting an earlier success as a
later failed attempt. There is no implicit financial retry/reset.

The output retains shared immutable Rust result ownership. Scalar getters do
not export dense paths. Explicit `as_dict()` is a cold COPY of retained columns
using existing accounting/metric/terminal/chronology encoders. It neither replays
the account nor claims a zero-copy export. Both audit sinks disclose row limits,
dropped rows and completeness. No legacy result-header/terminal hash or
qualification certificate is fabricated for the new result schema.

## Actual Qualification

| Gate | Result |
| --- | --- |
| Full exact Rust FFI library | 182/182 PASS, none ignored/filtered |
| New named ingress/transport tests | 3 request +10 output |
| Existing FFI regressions freshly executed | 169 |
| Prior domain/engine/execution tests | 834 dependency-checked reuse, zero reruns |
| Independent cold arithmetic self-controls | One positive +five negative PASS |
| Actual Python/native execution | 20 complete runs across19 fixtures |
| Explicit reset control | One of those20 runs, registered before runtime |
| Native preflight rejects | Five; zero execution for these malformed requests |
| Full saved-output cold readback | 20/20 PASS, no account replay |
| Format / architecture / source / RECORD / origin / handshake | PASS |
| Wheel producers / optimizer / study reruns | One / zero / zero |

The FFI unit tests use synthetic objects and existing tiny financial transitions;
they are not182 independent economic experiments. Direct Python controls below
are separately counted. No failed financial attempt or new failure recovery
occurred in this lane. Compiler warnings remain in the logs; no warning or
historical FAIL was suppressed to obtain these gates.

Exact wheel SHA-256:
`dc7a68bad07e6f3e4b03cea0ead6ab1eb49b105164c147c0e8f40e4f91370bef`.
This is a staged native wheel on the current checkout core, not a final installed
core wheel/sdist pair or PyPI publication.

## Economic And Clock Controls

All controls use capital1000, multiplier1, leverage2, fee0.0004, slippage0 and
declared modeled OHLC/OLHC, not observed venue matching. Complete packets are
saved before the independent oracle. Audit packets reconstruct MTM from actual
signed fills, per-fill fees, funding entitlement and liquidation witnesses.

| Control | Expected And Actual |
| --- | --- |
| Long/short solvent opening exit | Equity998.48, total fee1.52, two fills, flat; score/audit agree |
| Long opening gap80 | Equity618.632, fee1.368; valid reducing exit still executes |
| Short opening gap120 | Equity618.328, fee1.672; valid reducing exit still executes |
| Genuine opening MM failure / short insolvency | Equity0, only original entry fill; pre-zero equity/MM witness reconciles |
| Limit95 expiry at open | Zero fills/equity1000 |
| Same limit expiry at close / no expiry | One fill/equity1004.962, fee0.038 |
| Exact -1ns present versus absent | Present expires; absent fills; integer clock is not a sentinel |
| Clock above2^53 | Exact opening expiry remains distinct and cancels before matching |
| Funding before tied close fill | Funding10, fee0.08, equity989.92, residual position2 |
| Parent after earlier high | Child waits until later eligible bar; equity1020.9156, fee0.0844, flat |
| Compact / audit row cap0 | Equity1004.918 and fee0.082 unchanged; cap0 explicitly incomplete |
| Reset / output lifetime | Same financial/trace result; prior output survives reset and close |

External order IDs above2^60 remain int64/Python integers in fills, commands and
order journals. Financial sample clocks here are intentionally tiny; undefined
short-run metrics are retained, not evidence of alpha quality or predictive skill.
The largest retained financial JSON is15,369bytes, below the unchanged256KiB
packet cap. This measurement is fixture-specific, not a universal output bound.

## Remaining Scope And Cleanup

The native typed boundary is qualified in this bounded one-symbol scope.
Python prepared-cache/result-consumer integration, whole public/IR/WFO matrices,
causal study-level and physical-work proofs, public multi-TP, venue profiles,
closed-outcome/win-rate authority, performance/soak and final16.8 artifacts remain
OPEN. No default promotion, CI/release or speedup claim. Do not treat834 reused
library witnesses as newly executed or this result as full P0--P3 PASS.

Host custody keeps exact source/preimages, compiler binary/roster, wheel and all
complete inputs/outputs. Only this lane's registered inactive compiler/staging
scratch is removed after PID/FD/maps checks and protected hash readback. Actual
bytes/resources and the required second custody pass are recorded in the index.
