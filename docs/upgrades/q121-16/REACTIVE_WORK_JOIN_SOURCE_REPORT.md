# Reactive Work Joins - Source And Compiled Unit Result

17 November 2026 UTC. **SCOPED_REACTIVE_JOIN_SOURCE_AND_OFFLINE_UNITS_PASS**.
Q121-16.7 and Q121-16.8 remain OPEN. This is not release-wheel, installed-public,
full WFO/process, sustained-resource or latency qualification.
[Admission](REACTIVE_WORK_JOIN_SOURCE_ADMISSION.md),
[machine index](reactive_work_join_source_result.json).

## Joined Owners

| Owner | New source authority |
|---|---|
| Legacy feedback | Existing FullSession physical capture exposed through `begin_physical_work_capture`, `physical_work_snapshot`, `finish_physical_work_capture`. Actual transaction retry/commit/abort uses the existing kernel. |
| Numeric every-bar, sparse and block | Same physical account owner, with callback dispatch observed immediately before the actual Python call and native scalar reducer observations recorded around `observe`. Sparse native gaps use this same observation path. |
| Candidate batch | One shared physical callback owner plus independent candidate physical/metric owners. No multiplication of one Python call by participant count. |
| Output and error custody | Work handle survives local output loss, result consumption and runner reset. Existing original exception and diagnostics remain; snapshots never advance execution. |

The opt-in marker is `REACTIVE_PHYSICAL_WORK_SCHEMA_V1`, schema
`quantbt.reactive.physical_work.v1`. Existing constructors, callback/wake policies,
accounting, risk and default output shape remain unchanged. Capture-off adds no
work dictionary or allocated work owner. Capture-on uses bounded scalar telemetry
state separate from the mutable account; it does not share account/order/RNG state.
No speed/zero-overhead claim is made.

The financial-request feedback branch retains its separate canonical
`financial_actual_work_snapshot` authority and explicitly rejects the legacy
physical probe. Closed feedback sessions reject it too. No new financial-request
fixture was executed here; actual current-artifact branch routing remains part
of later public qualification. Source match arms are not called observed finance.

## Count Semantics

- A callback dispatch is observed after context/writer readiness, including a
  raising call. Lookup/projection failure before dispatch contributes no callback.
- Metrics count only actual optional native reducer observations. Requested
  horizon, `bars_processed`, retained path padding and reducer finalization do not
  create observations. Disabled scalar scoring returns null, not zero.
- `reactive_online_reducer_observations_v1` counts reducer calls, not daily
  observations or execution steps. The nested FullSession snapshot still keeps
  its scored-bar field unavailable. Full WFO six-counter closure stays false.
- Candidate participants have null callback allocation and the explicit reason
  `SHARED_BATCH_CALLBACK_NOT_ALLOCATED_TO_CANDIDATE`; their shared owner identity
  points to the batch fingerprint. Existing logical diagnostics keep their old
  meaning and must not be summed as physical dispatches.
- Lowercase SHA-256 identities are caller supplied, not derived by this raw
  native layer. Batch identity lists are type/length/element bounded before
  attachment. Full caller/input/FFI lineage still needs the corresponding bridge.
- Overflow, failed observation, work-owner mismatch and telemetry-lock poison
  remain explicit. Known physical prefixes do not certify financial success,
  valid metrics or complete caller coverage. Original errors are not replaced
  by an invented score, NAV or successful partial result.

## Literal Compiled Witnesses

All scenarios below are tiny synthetic controls in the actual native test binary,
not alpha economics. Numeric tapes have six hourly bars at price 100, multiplier
1, leverage 5, capital 1,000, one-way fee 0.001, no slippage/funding.

| Control | Observed result |
|---|---|
| Every-bar buy/close, scalar off/on | 6 dispatches, 6 committed execution steps, 2 commands/2 fills; terminal equity 999.8 and flat inventory. Scalar on has 6 actual reducer observations; scalar off has null scoring work. |
| Sparse and block, no orders | 1 dispatch, 6 actual steps and 6 reducer observations each, including native gap execution; no fake callback-per-bar count. |
| Raising single callback at second bar | Original `LookupError`, 2 dispatches/2 committed steps/2 observations, 1 submitted command/1 committed fill. Newly staged rows are not inflated into engine submissions. |
| Two-candidate batch | One shared owner records **6** physical dispatches; old per-candidate logical diagnostics sum to **12**. Each account has 6 steps/observations; callback allocation stays null at participant level. |
| Candidate 1 locally rejected after first observation | Candidate 0 completes 6 observations; candidate 1 retains **1 step / 1 observation**, FAILED, not padded into 6. Batch call completes with the existing candidate error code. |
| Whole-batch callback raises on second bar | Original `LookupError`; root records 2 dispatches and each account retains its own 2-step/2-observation FAILED prefix. No account replay. |
| Invalid execution window / identity roster | Positive zero pre-execution work; no candidate owner attachment on malformed roster. Terminal capture cannot silently be reused without reset. |
| Feedback transaction automatic retry | Baseline ignores requested bar-zero commands; two actual buy ingestions yield one committed fill. Abort leaves no committed fill; snapshots/reset/closed guards retain their declared scopes. |

Capture-off/on comparisons cover retained financial arrays, selected command/fill
identity and quantity fields, terminal inventory/equity and all scalar metric
values by bits. This is not a whole public-packet equality certificate; that
remains required at current-artifact qualification. Runtime telemetry and timing
values are not financial equality fields. Work stays readable after
output consumption and remains unchanged through reset; caller-side copies do
not mutate native state.

## Verification And Resource Cost

**92 native unit tests executed and PASS**, including ten authored numeric-work
tests and six feedback-work tests. Embedded Python strategy and NumPy operations
really ran in those Rust fixtures. This is not zero execution, nor an installed
Python endpoint qualification. No external financial runner, optimizer, research
replay, release build, network, CI or release was launched.

The existing 175 Python and 794 non-native Rust workspace witnesses are reused,
not rerun, after verifying **978 unchanged dependency files**. No old native FFI
unit result was counted as current execution; the affected full native target ran.
Source reuse, architecture, compiled native target, cold qualifier and final
architecture all PASS. Exact executed test binary is retained; SHA-256:
`76abf075de1f3ffeff3ab3a25e6abe47616ed35afbc3def2f1bae8d680baa48d`.

Guarded command total **90.703178 seconds**, including the 88.612773-second offline
native compile/test. Sampled tree RSS 738,222,080 bytes; sampled scratch peak
264,290,304 bytes, within 2 GiB / 384 MiB. These are preparation/unit costs, not
paired speedup evidence. Planning/report bookings are separately 600/120 seconds.
No qualification command failed in this tranche; all historical failures remain.

Host cleanup checked 179 PIDs / 50,974 protected files with four exact preimage-
backed source/plan transitions. Only 547 registered inactive scratch files were
removed, no links; scratch zero. Observed free increase **246,226,944 bytes**;
final free 5,872,336,896 bytes / 5,887,143 inodes. Retained at cleanup 16,662,528
bytes before report publication, within 64 MiB. Exact binary, source/preimages,
old/current evidence, wheels, data, environment and offline cache remain.
[Cleanup](../../maintenance/Q121_16_7_REACTIVE_WORK_JOIN_SOURCE_CLEANUP.md).

## Remaining Required Work

The previous native wheel remains historical for the changed source. Consolidate
remaining related Rust changes before a new exact release artifact/public
qualification; this source tranche built no wheel. Public Python adaptation,
process-worker transport, nonzero-window and full WFO caller/physical joins,
active cancellation/reset/plateau soak and comparative performance still need
their actual current-artifact witnesses.

Remaining Numba/portfolio owners, the financial bar-controller scoring calendar,
strict affected performance disposition and Q121-16.8 final artifacts/installed
consumers/310 records/96 work packages remain mandatory. No scope reduction or
whole-phase PASS follows from these source/compiled controls.
