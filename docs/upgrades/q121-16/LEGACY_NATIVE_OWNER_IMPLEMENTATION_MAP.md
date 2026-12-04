# Legacy Native Owner Implementation Map

15 November 2026 UTC. **SOURCE INSPECTION / PROPOSED PATCH ONLY** under
[Carry sidecar admission](CARRY_ROLE_ADMISSION.md). Only this file was written;
no imports, tests, native/account execution, builds, network, commits or runtime
qualification. This sidecar is finished before the coordinating source seal.
The [bridge report](LEGACY_BRIDGE_SOURCE_REPORT.md) and
[older inventory](PERFORMANCE_ACTUAL_WORK_WIRING_INVENTORY.md) are context, not
current native-owner evidence. Locations below refer to the inspected source.

## Patch Shape And Units

Add a focused optional Rust invocation-work module in `quantbt-execution`, not
another executor. Pass a fresh probe through existing execution delegates; an
immutable request/binding may execute repeatedly and must not own mutable work.
Use checked optional u64 counters, fixed-size state and detached frozen snapshots.
Overflow makes the affected authority unavailable, never changes finance or
silently saturates telemetry. Keep existing financial counters/output untouched.

The probe records invocation/batch-row identity, runtime owner/generation,
request fingerprint and retention, dispatch entry, account start, entered and
completed scoring-calendar progress, committed fills, submitted commands,
native terminal state and capture completeness. Account starts/progress are
lineage evidence, **not additional counters** in the six-counter reducer.

Proposed target mapping to freeze before coding:

**Opening-bar mapping is not yet frozen.** `target.rs:834/1767` really calls
`OnlineMetricReducerV2::observe` for bar0; `metrics_v2.rs:264` updates DD/exposure
and seeds the first return sample. Preserve both actual metric-observation calls
and opening-baseline observations in the probe. The executable-bar proposal
below excludes that baseline, but must not silently replace a counter contract
that includes its work. Resolve the exact scored_bars mapping with source/unit
fixtures before native producer implementation or matched measurement; sample
count and requested calendar length are not authorities for either population.

- **Start:** one after execution preflight succeeds, at mutable account
  initialization. A dequeued task, FFI call, request constructor or metric row
  is not an account start. Record a failed preflight separately with start=0.
- **Scored bars:** one completed executable close-target calendar step
  (`bar >= 1`), after that step's metric observation succeeds. Bar zero is the
  frozen opening baseline, separately recorded, not an executable scoring bar.
  Count actually processed liquidation-tail steps, including early-continue
  branches; never use requested length, daily `sample_count`, symbol count or
  `record_path` length. Preserve entered-but-incomplete bars on error. This is
  a prospective route mapping, not an assertion that today's producer exists.
- **Commands:** qualify a resolved, nonzero market-delta submission to the
  owner's admission policy, including tradability/staleness/minimum/margin
  rejection, as the target route's execution-command unit. Raw target cells,
  invalid-target Hold decisions, no-ops, preview calculations and internal
  reduction/pro-rata phases are not additional submissions. Keep this mapping
  explicitly versioned; do not promote the old `command_count` by renaming it.
  Until its tests/contract pass, publish null/UNAVAILABLE, not inferred zero.
- **Fills:** one nonzero delta committed to the live account; each split fill
  separately. No preview/rollback fills, liquidation position clearing, retained
  row count, event count or public `report_trade_count` substitution.

## Exact Target Hooks

All locations in this section are in
`rust/crates/quantbt-execution/src/target.rs`.

| Location | Next patch |
|---|---|
| `DirectTargetRequestV1::execute` 468; `SharedPortfolioTargetRequestV1::execute` 666 | Keep default delegates; add internal observed variants taking the invocation probe. Reuse these from direct FFI and prepared workers, not two independently instrumented engines. |
| `execute_direct_target` 774, market validation 790 and mutable state 792; shared execution 1710, validation/state 1727-1728 | Mark owner start after preflight and before beginning mutable execution. Leave requirements/market/metric-construction errors distinguishable; preserve original error and whichever start/progress facts are known. |
| Opening observation 834 / 1767; loops 836 / 1769; all `metric_reducer.observe` sites including liquidation branches and normal 1287 / 2313 | Record opening baseline separately, enter each executable bar and complete it only on successful observation. Instrument every early continuation, not only the loop tail. A fallible observation cannot erase already committed fill work. |
| Direct resolution/Hold 1029-1069, no-op 1072, existing command increment 1076 | Observe one resolved nonzero delta submission before admission checks. Existing Hold rejection remains an admission diagnostic, not a submitted delta. Do not alter target resolution, rounding, available margin or symbol order. |
| Direct account mutation 1127-1153; fill counter 1154; `append_fill_and_event` 2642 | Record the committed nonzero fill at the live state mutation, independently of optional detail retention. The append helper is audit egress and cannot be the only owner hook. |
| Shared candidate collection 1870-1914; policy dispatch 1917 onward; old command increment 2219 | Count resolved nonzero submission elements before policy execution, including rejected elements. Distinguish Hold candidates: the old count includes them and runs after fills, so it is neither the desired definition nor durable failure custody. |
| `SharedPortfolioStateV1::apply_target` 1449, live mutation 1536-1542; policy calls 1945-2128 | Track successful live mutations immediately, before the fallible reporting phase. Keep the probe outside cloneable account state. Reduction/increase/residual-lot fills are separate commits, not extra target submissions. |
| All-or-none preview 2136-2199, `state = preview` 2197; committed-fill reporting 2204; `append_shared_fill` 1646 | Accumulate preview fills locally; publish their work only when the preview replaces live state. Rejected previews contribute no fills but retain submitted-command attempts. `append_shared_fill` first computes a fallible order ID, after state was committed: a failure there must retain committed fills, not return zero. |
| Result structs 535 / 705 and assembly 1331 / 2400 | Carry a frozen snapshot beside the authoritative output; snapshot on error/panic as well. Do not add telemetry to terminal economic fingerprints or change `NativeScoreOutputV1`, accounting, target audit, attribution, retention caps or public trade semantics. |

## Prepared And Direct Transport

In `rust/native_event/src/prepared_evaluation.rs`:

1. Extend `WorkerTask`/`WorkerOutcome` (371/381) with a per-dispatch probe and
   detached work outcome. `PreparedBinding` (92) remains immutable reusable
   preparation. Allocate a unique batch invocation plus row ordinal before
   queueing; candidate/fold/scenario and request hash alone are not unique
   execution identities. Preserve alignment through cost sorting (897) and
   terminal row sorting (938); bind the existing Python physical task IDs.
2. At `worker_loop` 527-549 retain the existing pre-task cancellation semantics:
   a positively observed queued cancellation has no account start; a running
   request is not interrupted by today's `cancel()` (733). Dispatch entry at
   533 is not the account-start authority. Freeze the probe inside/outside
   `catch_unwind` before dropping binding state. A lost worker leaves unknown
   work unavailable, not a canceled zero row. Do not silently introduce
   mid-account cancellation in this patch.
3. `PreparedBinding::execute` 114 calls execution then `row_from_score` 247 or
   `row_from_intrabar` 314. Preserve the native snapshot **before** reconciliation
   or adaptation can fail. `PreparedRow::failed/canceled/empty` 198-240 currently
   has zero metric placeholders: retain compatibility, but never treat these
   placeholders as owner telemetry. Native COMPLETE plus adaptation FAILED is
   different from a failed or unstarted native account.
4. `execute_batch` 881-960 currently returns early on send/receive/recovery
   errors and can lose accumulated outcomes. Retain the bounded dispatch roster
   and every returned prefix in the invocation capture before any such error;
   record unreturned identities explicitly. Worker recovery must not clear the
   failed invocation or replay its work. Snapshot before reset/generation change
   (737-747), close or pool recovery (486).
5. Add a separate typed, versioned frozen `actual_work_v1()` export on the matrix
   (owner `PreparedEvaluationMatrix` 963). Keep `score_columns` 1142 **exactly ten
   columns in its current order** and preserve `as_dict`, error slots and QMS
   metric-support semantics. Work coverage must survive bounded error-text
   overflow (`max_error_rows`), independently of successful metric rows.

Direct PyO3 hooks are in `rust/native_event/src/lib.rs`: direct target
`execute_typed/execute` 5799/5809; shared target `execute` 6001; typed native
request 5245/5256; reusable runner `execute_result` 6039. Snapshot before
`map_err` and before typed/dictionary adaptation. Extend `NativeOutputMetadataCore`
2625 and the score/compact/audit output getters (3552/3784/4050), plus
`direct_target_metadata` 9110, `direct_target_typed_output` 9466 and
`shared_portfolio_target_metadata` 9278 / dictionary transport 9316.
Success-only result fields cannot preserve an execution that raises: use an
opt-in, bounded per-call capture capsule allocated/bound before delegation,
terminalized by Rust on success/error/unwind and readable after termination.
It must remain available if Python output allocation/getters fail. No global or
request-local mutable "last result", no extra execution to obtain telemetry,
no reading live unreceived execution details. Preserve the original exception
class/message/cause if capture finalization also fails.

Python integration is narrow: `native_vectorized.py` 240-246 captures the typed
owner before adapting; `legacy_work_capture.py::prepared_score_invocation` 274
reads detached work before `score_columns`/`as_dict`. Both prepared adapters
(`native_prepared_evaluation.py` 503/553) reuse that helper. The current
`LegacyBridgeRecord` 58 and `owner_counts` 220 permit observations only after a
returned execution: add a separate qualified owner snapshot/error-custody field,
rather than weakening raw-observation rules. Missing capability/getter stays
explicitly unavailable; capture-disabled defaults and once-only delegation stay.
Keep the Python runtime under its unchanged 1000-line architecture limit.

## Remaining Route Owners

These are explicit follow-on dependency closures, not covered by target hooks:

| Current route/location | Actual owner and required follow-on |
|---|---|
| Prepared static/IR/portfolio/package: execution crate `lib.rs` 1095, 1143, 1171, 1183, 1289, 1390; result 1833 | Start at successful runner reset, not `run_count` (success-only). `tape.command_count()` is compiled inventory, including bar-zero slots and potentially unexecuted tail. Count submitted batches at the common session boundary, not both generated provider and caller. Preserve same-generation prefixes before reset. |
| `quantbt-engine/src/session.rs` 2432, 2670, 3118; typed static 3536 and dynamic 3719 | Submission attempts precede semantic rejection; committed fills follow live mutation/liquidity commit, independently of `StepEventSink` retention. Track actual scoring-calendar completion at observations 3628/3812. Reuse `session/runtime.rs` commit/cancel status (128/169/188); `session/transaction.rs` commit/retry/abort 141/128/160 must publish tentative fills only on commit, while retaining attempted submissions across retries. Do not count tentative/replayed rows as committed fills. |
| Target WFO `quantbt-batch/src/target_wfo.rs` `run_active` 658 / `execute_one` 740; FFI score/audit 7132/7144; Python `native_wfo_target.py` 359/396 | This bypasses prepared evaluation. Forward the same target probe for each physical fold/candidate/retention execution, including request-construction failure 750 and queued cancel 677. `completed_tasks += rows.len()` 720 includes nonexecutions. Selected audit is a fresh account, not an alias. Extend `TargetWfoSuccessV1` 467 and matrix transport, not just metrics. |
| Generic persistent WFO `quantbt-batch/src/lib.rs` worker loop around 1726-1919; FFI 6657/6669; Python `native_wfo.py` | Propagate common session snapshots through worker outcomes, queue cancellations, poison recovery and `NativeWfoMetricMatrixV2`. Runtime aggregate task/FFI statistics are not per-account six-counter leaves. |
| Intrabar execution crate `intrabar.rs` 471; loop 505; observation 1055; result 1526; detail writer 1642; Python `native_intrabar_rust.py` 493; direct FFI 2476 | Has its own state/commit path and delayed observations (`t-1`, final `n-1` at 1032), including terminal flatten. Qualify all seven fill sites, liquidation/flatten semantics, explicit command applicability and its own bar-zero/terminal-calendar mapping. Do not inherit target counts or infer from audit fills. |
| Package wrappers `native_portfolio_package.py` 234/353/447/552/654 | Direct request calls bypass the current two legacy-capture routes. Hook each execution crossing once and consume the existing execution/session owner. Admission previews are not leg submissions; actual generated commands and atomic rollback require their declared origin/commit semantics. |
| Event static/reactive: `_native_event_rust.py` 1646/1787/1825 and `native_event.py` 3009/3701/5995; native `reactive_numeric.rs` | Common session owner can cover fills/submissions; count actual user callbacks at dispatch, including raises, not wrapper transitions or successful callback totals. Numeric coruntime has separate FFI/worker transport. Retain staged-but-never-submitted versus submitted commands and terminal partial work before close. |
| Numba vectorized `core/vectorized.py::_engine_units_v2` 28/67, called by `native_vectorized.py::_run_target_arrays` 631; portfolio `core/engine.py` 695/899, called by `native_portfolio.py` 74 | These are different production owners, not Rust fallbacks certified by this map. Future counters belong at their actual loops/admission/commit sites with frozen economic returns. No FFI execution crossing is implied by a Numba call. Do not reroute workloads or replace their engines to claim coverage. |

**Existing financial owner must not be rebuilt:**
`account/native_currency/transaction.rs::commit` 280/304/345 already owns original
nonzero fill counts; `account/carry/work.rs` 19/57/79 owns disjoint command origins
and snapshots. `financial_work.rs` 14/61/87 exports them, `financial_output.rs`
298 retains them, and `feedback_financial.rs` 219/224 plus
`feedback_session.rs` 233 enforce terminal snapshot access. Keep raw callback
ingress replacing, not adding to, the typed callback subtotal. Event-only
financial scored bars remain explicit N/A; bar-controller scored bars remain
unavailable pending its distinct calendar qualification. Target legacy probes
do not invalidate or supersede these authorities by conceptual similarity.

## Leaf Joining And Smallest Next Gate

Join only disjoint physical terminal leaves. Reuse the existing strategy
generation observation once across full-IS/shards; aliases/cache hits do not
create native starts. A prepared batch is **one** execution FFI crossing, not
one per row: retain its shared bridge observation and attribute it exactly once
under an explicit physical-owner link, never copy it to every account. Strategy
evaluations/callbacks remain dispatcher-owned; absent authorities are null with
reasons. A complete failed account can have measured work; incomplete capture
makes affected totals unavailable while retaining known prefixes. Require the
expected roster, not merely returned score rows. Do not change `work_telemetry.py`
definitions, the score tuple, optimizer ordering/RNG, financial accounting or
request/output retention identities.

Propose one separately registered **target/prepared source gate**: focused probe
and FFI export modules; target owner, prepared worker/transport, direct wrappers
and the existing Python capture helper only. Do not expand it to every route in
the table. Before edits, register exact dependency preimages, test-node roster,
<=600 combined command seconds, <=180 per command, source RSS<=512MiB,
scratch<=64MiB/new retained<=16MiB, cleanup inventory and a source-seal handoff.
No tests or source patch are authorized by this document's sidecar allowance.

Prospective focused proof units:

| Unit/test home | Required discriminators |
|---|---|
| Target `target.rs` tests near 2739; proposed focused probe tests | Preflight versus started failure; opening baseline versus completed bars; every liquidation continue; no-op/Hold/rejected submissions; live reversal split fills; pro-rata residual fills; atomic preview rollback; failure after live commit/before reporting; checked-counter overflow without economic change. Compare enabled/disabled score/compact/audit results exactly. |
| Prepared Rust tests at 1268 (existing poison-recovery unit) | Repeated identical binding gets distinct invocation IDs; sort/alignment; queued cancel with no start; cancel during running task preserves existing finish semantics; panic/row reconciliation/send/receive/recovery failures preserve returned prefixes and unknown identities; reset/close cannot mutate saved snapshots. Use fake execution units first; native account tests need a separate explicit allowance. |
| `tests/q12116/test_legacy_bridge_wiring.py` 62/123/140/150/177; `test_legacy_work_capture.py` | Extend cold exact-body doubles for separate owner getter, original exception plus capture failure, failure-capsule custody, malformed/missing/foreign/duplicate rows, capacity before dispatch, ten-column compatibility and single batch crossing without alias double count. Reuse existing reducer/lineage negatives. |
| Existing future native witnesses: `test_phase73_prepared_evaluation.py` 271/312/345/401; `test_phase66_rust_target_vectorized.py` 275/403/474/556 | These execute real native paths: enumerate separately, do not run in a zero-native cold gate. Later exact-artifact admission must prove retention/accounting parity, lifecycle/cancel and owner units before any measured status promotion. |

Exit is source qualification only with explicit remaining routes, not installed
wheel, financial runtime, performance, full-study or 16.7/16.8 acceptance. Any
Rust changes invalidate affected artifact provenance; do not rebuild or replace
the Carry lane's pinned wheel during its current sealed-source/runtime controls.

## Inspection Pins And Sidecar Receipt

SHA256 at inspection:

```text
target.rs                 6f5dc451b19891f9b4988cb14ffff06435314bb81e9c6dbe139df3065e2e9453
prepared_evaluation.rs    32edd940ca1435cdcca50264c781851fdd8f7b9e1130b2dfe3befcd7e9e01bbe
legacy_work_capture.py   b137d26b5ed746edd2392d6c57872f32ad5c3def6cb831e71fa7121998366cfa
```

Inspection used bounded text/file/Git reads only; aggregate tool-reported shell
elapsed time was <1 second, within the 30-second command-work allowance. No
scratch, runtime data or additional sidecar files were created; this document
is below 16MiB. Existing `upgrade/implement.md` and Carry admission changes were
left untouched. No source writer remains active in this sidecar.
