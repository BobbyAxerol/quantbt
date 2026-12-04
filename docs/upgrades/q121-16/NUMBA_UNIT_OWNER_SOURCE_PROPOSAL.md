# Numba Units V2 - Next Source Owner Proposal

15 November 2026 UTC. **PROPOSED_CONTRACT / NOT_IMPLEMENTED / TESTS_NOT_RUN.**
Read-only source sidecar under [cold metadata admission](CARRY_METADATA_COLD_ADMISSION.md)
and [16.7](../../../upgrade/implement.md#q121-16-7). Main owns cold inspection,
metadata/calendar/codec work and its seal. This document neither changes that
work nor grants source execution, account, optimizer, build or measurement work.

## Scope And Existing Ownership

Cover only the existing Numba units route:
`NativeVectorizedBackend._run_target_arrays` -> `_engine_units_v2`.
`target_runtime='auto'` still resolves to Numba; explicit Rust stays explicit.
Non-units target kinds, portfolio kernels, event engines, native batches and
other WFO bypass owners are not covered. Never route an account differently to
obtain telemetry, replay it for counters, or introduce a second executor.

Read: repository `AGENTS.md`; the linked 16.7 plan and guide 03/09/15/test42;
[execution ownership](../../architecture/execution-plan.md),
[strategy boundary](../../adr/ADR-RP-002-strategy-engine-boundary.md),
[WFO schedules](../../adr/ADR-RP-005-wfo-optimizer-schedules.md),
[legacy map](LEGACY_NATIVE_OWNER_IMPLEMENTATION_MAP.md),
[later target contract](LEGACY_TARGET_OWNER_ADMISSION.md),
[capture admission](ACTUAL_WORK_CAPTURE_SOURCE_ADMISSION.md), and
[physical lineage admission](WFO_PHYSICAL_LINEAGE_SOURCE_ADMISSION.md).
The later Rust target contract includes opening metric observations in scored
bars; the earlier map explicitly left that question open. Neither establishes
Numba's mapping: its opening action is an equity-buffer write, not a metric
observation. Preserve that difference for review below.

Current blockers found in source:

- `legacy_work_capture.ROUTES` contains only `rust_direct_target` and
  `rust_prepared_batch`; `LegacyBridgeRecord.native_work` requires the exact
  Rust `NativeWorkBatch`. Do not add a Numba spelling to evade these contracts.
- `WorkLineageCollector.snapshot` currently requires financial binding and
  financial-window/bridge relations. A Numba-only run cannot honestly satisfy
  it by inserting a fake financial/native record or deleting its reasons.
- `market_data_signature` binds length/endpoints/symbols/shape, not complete
  content. It is not an executable request digest.
- The Numba return is twelve economic values with no original fill/command
  owner counts. Position differences, turnover, rejection arrays, metric rows,
  path lengths and public trade counts cannot manufacture these authorities.

## Frozen Proposed Units And Hook Sites

Line references below are inspection locations, not future patch line numbers,
in `src/quantbt/core/vectorized.py::_engine_units_v2` (28).
Counts are calendar steps or command/fill events, never symbol-bars.

| Observation | Exact proposed semantics and location |
|---|---|
| Invocation attempt | Reserve an immutable intent before Numba-specific preparation/delegation. An attempted call is not an account start. Bind the executable digest only once normalized/quantized inputs exist. |
| Owner entered | Set a marker as the first kernel action, before output allocations (49). Compilation, argument conversion or dispatcher failure before this marker has no kernel entry. This marker is distinct from started. |
| Account started | Set once after `current_pos`, `equity` and liquidation state are initialized (59-63), before the opening write (65). Output allocation failure may have entered=1, started=0. No start at facade entry or metric construction. |
| Opening entered/completed | Mark entry immediately before `equity_curve[0] = equity` (65), completion immediately after it succeeds. Opening has no rebalance: `target_units[0]` is not submitted. Keep opening counts separate from executable steps. |
| Executable entered | Increment on each actual loop entry (67), before checking `liq_flag`. Record the local bar index. An exception within this step leaves entered greater than completed. |
| Executable completed | Increment only after all branch-owned state/output writes succeed: immediately before each continue at 72/103/134/231, or after normal final write at 238. Do not count by requesting `n_bars-1`. |
| Liquidation transition | Classify the completed step that first liquidates as intrabar, after-funding or after-rebalance (91/122/217). Increment completion only after its attribution/clearing/output work succeeds. Preserve the entered stage/reason if it fails first. |
| Liquidation tail | Record tail entry in the existing `liq_flag` branch (68), and tail completion only after its zero writes (69-71). These are real visited steps even though no new trading occurs. They are a subset of executable counts, not additional scored bars. |
| Command attempt | After the existing tolerance no-op gate (148-149), observe one resolved finite nonzero delta at admission, before reading/testing the price and before tradability/minimum/margin checks (151-188). Include rejected attempts. See the exact finite-resolution rule below. |
| Committed fill | Increment immediately after the live `current_pos[s] = target` (191), before fee/attribution/turnover publication (192-196). Count even if later publication fails or the account liquidates on the same bar. |
| Kernel returned | Set only once the execution loop has finished and the original return tuple is ready (240). The wrapper separately records whether dispatcher return and downstream adaptation succeeded. |

**Resolved command rule:** finite `target`, finite existing position and finite
`delta = target - current_pos[s]`, with `abs(delta) >= 1e-12`, after quantity
quantization already performed by the facade. Count an attempted close-to-zero
or reduction as well as an increase/reversal. An invalid/nonpositive price is
an admission rejection of an otherwise resolved delta and still counts once;
so do nontradable, min-quantity, min-notional and insufficient-margin rejects.
Repeated rejected targets on later entered bars are separate attempts. NaN/Inf
targets are unresolved invalid-target diagnostics, not submitted commands.
Raw target cells, tolerance no-ops, rounding computations, funding and margin
checks are not submissions. Nonfinite delta from otherwise finite arithmetic
invalidates command authority for that invocation rather than silently dropping
an attempt or changing financial control flow. Keep existing rejection codes.

**Fill rule:** one accepted, nonzero live delta is one fill. A reversal here is
one mutation/fill, not the two fills a different engine might produce. Closing
an existing position to zero counts. Sequential fills for different symbols
count separately; an earlier symbol's commit survives a later error. This
kernel has no admission previews/atomic rollback; do not import those concepts.
Liquidation clearing at 100/131/226 is not a submitted exchange fill. Zero fees
or zero retained detail do not erase a commit. Invalid nonfinite commit state
must invalidate affected authority, not become a certified normal fill count.

**Scored-bar proposal requiring ratification:** expose all raw progress above;
map `scored_bars` to completed executable steps, including completed liquidation
transition and tail steps, excluding the opening baseline. No Python metric
call is counted as another execution pass. Until the owner ratifies this
Numba-specific mapping, publish `UNAVAILABLE/null` with
`NUMBA_SCORING_CALENDAR_MAPPING_UNRATIFIED`, not `n_bars`, a successful-path
length or the Rust opening-inclusive value. If opening inclusion is chosen,
version the explicit formula to opening-completed + executable-completed;
the raw probe and economic kernel need no different behavior.

## Optional Buffer And Invocation Lifecycle

Append only `work=None` to `_engine_units_v2`; leave all existing parameters,
the twelve-value return order, financial arrays and arithmetic unchanged.
One kernel body handles both specializations. Every probe operation is guarded
by `if work is not None`; a small inlined checked increment helper operates
only on the enabled buffer. The expected Numba `None`/omitted-None specialization
eliminates probe branches and loads. This is a proposed compilation property,
not a measured performance claim; later actual Numba controls must verify it.
Do not add per-bar Python calls, dictionaries, spans, locks or telemetry arrays
proportional to bars/symbols. No global counters or backend/request last-result.

Use one fresh caller-owned contiguous, writable fixed-size `uint64[24]` buffer
(192 bytes) per invocation, never a user-supplied array. Proposed slots 0..23:
layout version; entered marker; started marker; opening entered/completed;
executable entered/completed; liquidation-transition completed; tail entered/
completed; submitted commands; committed fills; unresolved-target rejects;
last-entered-bar-plus-one; last-completed-bar-plus-one; current stage;
liquidation reason; kernel-returned marker; overflow mask; integrity mask;
four reserved-zero slots. Pure constants/validation live in a core contract
module; no core import of optimization/capture code. Stage and cursors describe
the last observed prefix, not another count. Check invariants only where their
dependent fields are valid; overflow cannot create a bogus invariant failure.

Before increment, compare with UINT64_MAX using unsigned arithmetic. On
overflow, latch that field's bit and preserve its last representable prefix;
never wrap, export saturation as a total, raise into finance or stop execution.
The affected count is unavailable; unaffected authorities remain usable.
Progress overflow also invalidates any scored-bar formula using it. Detach to
exact Python integers only after delegation terminates; reducer sums use Python
integers, with explicit range checking if later serialized to a bounded type.
Buffer validation/reservation failures happen before delegation and cannot
partially run the account. A reused/malformed/foreign handle is rejected before
a second call. Fixed buffer ownership is linear; no reset or pooling in V1.

The Python handle owns attempt ordinal, run/source revision, exact route,
current task/source links, digest binding, buffer and terminalization. Pass the
buffer explicitly into the kernel; do not consult ContextVars from compiled
code. The existing run capture is the only ambient owner. A handle is callable
once; retry always requires a new attempt identity, even for identical inputs.

For `_run_target_arrays`, begin only after the existing runtime decision selects
Numba units and before optional attribution allocation/quantization (current
Numba branch around 752). Do not reorder existing shared validation or Rust
capability checks. Earlier validation failures remain in the independent
logical roster as unentered/missing owner evidence, not invented zero accounts.
Enclose the selected Numba branch and following scalar/full adaptation in the
handle's error/finalization scope. Freeze owner counters immediately after the
single compiled call returns or raises, before metrics (around 798), pandas
construction or result metadata. Final scope exit adds adaptation outcome
without rewriting a completed owner as failed. No additional execution delegate
or duplicate implementation of `_run_target_arrays` is needed.

Retain distinct attempt, kernel and adapter outcomes: NOT_DISPATCHED, entered/
started prefix, returned execution, and subsequent measurement/publication
failure are different facts. `BaseException` cancellation follows current
capture classification; it does not add cooperative mid-kernel cancellation.
If interruption is delivered after kernel completion, preserve the completed
owner marker and record wrapper cancellation separately. Cancellation before
dispatch has observed start/steps/commands/fills=0 only if the scope positively
observed that no delegate ran. Process death/unreceived execution has unknown
work, never canceled-zero evidence. No auto retry, reset or replay after error.

Use existing `_finalize`/sanitized exception-type handling. The original
exception, cause and traceback win if freezing/closing also fails; attach the
already frozen snapshot to the exception when possible, never the mutable
buffer/account/traceback in capture metadata. On a successful economic call,
capture-finalization failure must remain visible as a telemetry failure under
the current capture policy. Freeze a known prefix on execution error; mark it
complete only if every reached authority/terminal frontier is actually known.
Snapshot failure makes affected evidence unavailable and preserves prior
records. Missing snapshots never trigger a rerun.

Frozen dataclasses contain scalar integers, immutable tuples, identities and
reason codes only. No NumPy arrays, owner references, strategy/account objects
or retained mutable output. Metadata is a fresh deep detached mapping. No live
kernel observations or cross-thread/task reads; use current PID/thread/task
checks. Copies survive capture close, backend reuse and later runs. Release
buffer references after finalization; stale handles cannot reset or mutate
earlier snapshots. A fully captured failed invocation may have measured work;
a partial capture preserves prefix values but cannot certify complete totals.

## Capture, Identity And Once-Only Reduction

Add a distinct `NumbaUnitCollector` and frozen `NumbaUnitCaptureSnapshot`, with
schema `quantbt.actual_work.numba_units.v1`. Expose explicit
`capture_actual_work(..., numba_units=False)` and `numba_unit_snapshot()`;
require an exact boolean and enabled lineage when enabled, following current
`legacy` validation. No native binding is required. `legacy=True` alone does
not enable Numba. Reserve bounded records/task links before delegation and
keep earlier records on capacity failure; obey `maximum_records`. Disabled
capture creates no digest, buffer, records or snapshots and performs no new
per-bar work. One facade-level owner lookup/disabled branch is acceptable;
do not claim zero Python dispatch overhead without measurement.

Invocation IDs are run-scoped route + monotonically allocated attempt ordinal,
not request hashes/candidate IDs. Bind role and active physical task explicitly;
an enclosing unresolved batch with multiple physical task IDs cannot be treated
as one Numba account. Reject ambiguous ownership before delegation when strict
joining is requested. Standalone unbound observations may be retained but
cannot certify role/whole-study coverage. Exact repeats are distinct invocations.

Add a neutral immutable planner/source projection accessor to the existing
`WorkLineageCollector`, reused by route-specific joins; keep its existing
financial snapshot/schema and all financial reasons intact. This is a read-only
projection of the same planner, not another planner or relaxed financial
binding. Join Numba records by run, source revision, task/attempt and actual
source span IDs where present, not equal content hashes. Do not fabricate a
financial-window span if this route has none. Reject foreign identities,
multiple owners of one physical attempt, wrong roles, duplicate finalization
and aliases claiming fresh execution. Missing route/source relations stay
explicit. Earlier unentered physical tasks must remain in the expected roster.

The enabled-only executable digest must frame a versioned structured descriptor
and exact input content: ordered full clock/symbols; high/low/close, quantized
targets, funding/mask and optional tradability; sizes/leverage/fees/minima and
rounding constraints; initial capital/maintenance/slippage/use-funding; units
timing/opening contract; scalar/full/attribution retention and metric calendar
settings. Bind original preparation identity separately if needed. Preserve
None versus explicit masks and numeric bit identity. Stream framed array
content hashes in bounded chunks; no full `.tobytes()` copy or extra financial
normalization. Do not reuse the Rust preparation namespace/cache/FFI, nor call
the summary `MarketDataSignature` a content hash. Failed preparation retains
null digest and an intent record; never synthesize a successful request SHA.

Use existing `CounterEvidence`, definitions, authorities and reduction rules
from `work_telemetry.py` without changing them. A focused Numba ledger adapter
should follow the disjoint-source-unit pattern of `financial_work_ledger.py`,
not coerce generation records with no request SHA into `InvocationWork`.
The independent expected physical roster comes from the caller/planner before
dispatch, never from returned records. Account-owner units expose fills,
commands and, after ratification, scored bars. They mark strategy evaluations
as owned by separate source-dispatch units. One captured generation feeding
full IS and shards contributes once, with all consumers retained; aliases,
cache hits and history publication do not create executions. Selected replay
and deployment accounts actually run separately and get fresh identities.
Use the existing first-consumer-role convention for a shared generation, with
all role links disclosed; cross-owner whole-study attribution remains separate.

The pure Numba account invokes no user event callback and no execution FFI.
Use NOT_APPLICABLE/null with explicit route reasons for those account-unit
populations, not one `native_boundary_calls` for entering JIT code. A measured
bridge zero is permissible only under a separately qualified actual bridge
observation, not merely the backend name. Generation/callback work outside the
kernel stays dispatcher-owned. Disabled, absent, malformed, overflowed or
unqualified producer evidence is UNAVAILABLE/null. Successfully captured flat
work can have MEASURED fills=0 and commands=0; N/A is not observed zero.

Reject duplicate IDs at reduction; identical delivery copies may be explicitly
deduplicated only by the existing lossless rule. Failed/canceled complete
leaves can contribute known work; missing/partial leaves block complete totals
while retaining prefixes. Do not sum a parent total plus its leaves or copy
one generation into each account. The new Numba ledger must not claim complete
mixed Rust/financial/Numba coverage: composing route ledgers requires a later
explicit union roster and disjoint dispatcher ownership.

## Minimal Proposed Patch And Test Roster

No files in this table are authorized edits in the present sidecar.

| Exact proposed file | Minimal function/type surface |
|---|---|
| `src/quantbt/core/vectorized.py` | `_engine_units_v2(work=None)` and one inlined checked bump helper; hooks listed above; unchanged economics and return. |
| New `src/quantbt/core/numba_unit_work.py` | Pure fixed layout/constants, scalar frozen `NumbaUnitOwnerSnapshot`, strict detached validation; no capture/native imports. |
| `src/quantbt/backends/native_vectorized.py` | Only `_run_target_arrays` Numba branch/capture finalization; bind actual inputs once and adapt after owner freeze. Leave `_rust_target_payload` and Rust legacy capture unchanged. |
| New `src/quantbt/optimization/numba_unit_capture.py` | `NumbaUnitCollector`, invocation handle/context, request framing, typed capture snapshot; no account executor. |
| `src/quantbt/optimization/work_capture.py` | `_Capture.__init__`, `_close`, `capture_actual_work`, new `numba_unit_snapshot` and optional ledger accessor; independent boolean/lifetime. |
| `src/quantbt/optimization/work_lineage.py` | Neutral frozen planner/source projection only; preserve `active_task_ids`, task order and financial snapshot semantics. |
| New `src/quantbt/optimization/numba_unit_ledger.py` | Explicit expected-roster/source/owner joins, once-only source units and existing evidence reducer; no execution or native schema. |

New prospective test homes and named proof units:

- `tests/q12116/test_numba_unit_capture.py`: disabled/no-factory/no-buffer;
  exact boolean/lineage gate; once-only delegate; reserve-before-dispatch;
  null prebinding identity; identity content/retention/clock mutations;
  failed/canceled/adapter-failed outcomes; finalize-error original precedence;
  overflow/invalid flags; detached copy/pickle/metadata; closed/foreign PID,
  thread/task and stale-handle rejection; no cross-run accumulation.
- `tests/q12116/test_numba_unit_wiring.py`: exact-body `_run_target_arrays`
  cold doubles, one delegate; quantization failure; known kernel prefix on
  failure; snapshot before metric/pandas failure; scalar/full/attribution
  adaptation parity; Rust branch untouched; explicit `auto` Numba ownership.
  These are not actual Numba or financial proof.
- `tests/q12116/test_numba_unit_ledger.py`: independent missing/unentered roster;
  one generation/two accounts/shards; alias/cache without new account; retries
  with new IDs; role/digest/revision mismatch; duplicate and conflicting owner;
  failed complete versus partial; N/A versus measured zero versus unavailable;
  mixed-owner scope refusal; no financial-binding impersonation.
- Later admitted `tests/test_numba_unit_owner.py`: actual Numba omitted/None/
  enabled specialization and exact twelve-value economic parity; single-bar
  opening-only; flat repeated no-op; buy/reduce/close/reversal; all rejection
  reasons; quantization-induced no-op; sequential multisymbol commits; all three
  liquidation transitions plus tail steps; fee/funding/slippage and attribution;
  committed fills retained despite subsequent liquidation; checked overflow
  through a probe-only driver. Verify compiled exception store visibility with
  an in-bounds probe microdriver plus exact-body error controls; neither alone
  certifies an actual kernel post-commit exception path. No unsafe out-of-bounds
  fault injection or production test-only fault hooks.

Focused existing regressions to register, not run now:
`tests/q12116/test_work_capture.py` (disabled/capacity/ownership/finalization),
`test_work_lineage.py` (alias/cache/failure prefix and financial projection),
`test_work_telemetry.py` (zero/null/duplicate/partial rules),
`test_legacy_work_capture.py` and `test_legacy_bridge_wiring.py` (unchanged Rust
routes and exact once-only delegation), and `test_financial_work_ledger.py`
(unchanged financial joins). Paths in this sentence share `tests/q12116/`.
Later actual Numba regressions:
`tests/test_phase2_native_vectorized.py` (all four existing tests) and
`tests/test_shared_quantity_constraints.py::test_native_vectorized_endpoint_quantizes_target_units`.
`tests/test_phase66_rust_target_vectorized.py::test_target_units_three_way_parity_with_independent_oracle_and_numba_production`
and `::test_target_rejection_margin_and_liquidation_parity_are_explicit` are
mixed actual-native witnesses, requiring a separate explicit admission, not a
pure/Numba-only source gate. No full-suite or benchmark execution is implied.

## Decisions Before Implementation And Handoff

Main review must ratify: opening/scored-bar mapping; invalid-price rejection
as a resolved attempt (versus a stricter market-resolution contract); complete
digest framing/retention identity; and the neutral lineage projection plus
independent expected-roster caller. The above is the concrete recommended
choice for each, not permission to silently modify shared definitions.
Actual compiled failure-prefix qualification remains an explicit test-design
gate; do not label source doubles as proof of JIT error-store behavior.

Register source preimages, exact test nodes, bounded memory/time/scratch and
cleanup before any implementation or pure/actual Numba controls. Seal after
all writers finish; source proof precedes actual Numba controls, which precede
any timing or whole-study claim. None of those executions is authorized here.
No old INCONCLUSIVE, installed artifact or 16.7/16.8 verdict changes.

Inspected SHA256 pins:

```text
core/vectorized.py                 739133d9d70360a6539d9c9dc184c0b570c3feed731f48dc9ffd136e5c6543da
backends/native_vectorized.py      b327a75a1d5ffe4246de6d6915d2b982f8c5110d021f11dfc17557eab4fcd7ad
optimization/work_capture.py       cc19e216a96f3efd99b2a6a7d809dd02c5f0c6bf58c59a625f5a8681ebc91e54
optimization/work_telemetry.py     72a89e9691c13cec0ae844b3710672b1e2c928599faa8715697500bc31c5aff8
optimization/work_lineage.py       8d8a29f8eb85aba98a78b62c53b5fcd90b570ba8c1a4d31db4b9676374806348
optimization/legacy_work_capture.py 2ecc35d956b561410c7f748e13402e46a20d753f1d78df1eb521bfcf194d23af
```

Inspection began 22:39:05 UTC. Bounded static source/docs/Git/hash reads only;
tool-reported aggregate read-command wall time below 1 second, within 60 seconds.
No tests/imports/finance/native/build/network/private-data scan, model change,
scratch, commit or production/test edits. RSS was not separately measured;
reads were small bounded text operations, not runtime memory qualification.
Only this proposal was written with `apply_patch`. Main's existing plan/admission
edits are untouched. This is the sidecar's final write; no sidecar writer or
execution session remains active. Ready for main's review and source seal.
