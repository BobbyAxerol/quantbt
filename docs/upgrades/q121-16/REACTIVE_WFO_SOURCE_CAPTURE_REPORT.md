# Reactive WFO Shared Source Capture

18 November 2026 UTC. **SOURCE_QUALIFIED / NATIVE_PUBLIC_ROUTE_NOT_YET_QUALIFIED /
WHOLE_WFO_AND_PHASE_OPEN.**
[Admission](REACTIVE_WFO_SOURCE_CAPTURE_ADMISSION.md),
[custody successor](REACTIVE_WFO_CAPTURE_CUSTODY_SUCCESSOR.md),
[machine index](reactive_wfo_source_capture_result.json),
[cleanup](../../maintenance/Q121_16_7_REACTIVE_WFO_SOURCE_CLEANUP.md),
[usage and limits](../../actual_work_telemetry.md#shared-wfo-capture).

## Implemented

- Additive `capture_actual_work(..., lineage=True, reactive=True)` and detached
  `capture.reactive_snapshot()`; the default remains off and lazy.
- Reserve task/invocation identity before original marker delegation. Retain
  scalar, process and original-metric work before the next invocation/reset.
  Request identity binds original task/params, prepared market, economics,
  measurement/retention and cutoff metadata. It is not a trading feature or
  independent causal attestation.
- Reuse the existing WFO planner for reactive IS task roles, including subperiod
  tasks. Meta observer calls use the same source/task APIs. Marker-evaluation
  generation spans count dispatch attempts, not constructed strategy objects,
  successful accounts or native starts.
- Fork entry clears only inherited QuantBT telemetry ContextVars. It does not
  clear user context, mutate parent records or reset an account/model/RNG.
- Immutable records retain original dispatch, native outcome, preparation/
  adaptation/capture errors, raw bounded JSON, available native work and child
  transport identity separately. Every original delegate is called at most once;
  original exceptions survive capture failures. Missing work is not zero.

No order, fill, fee, funding, account, sampler, objective, Ridge, seed or selector
change was made. Rust sources and the previously qualified `12f85765...` native
producer are unchanged. The changed Python route still needs actual native and
installed-consumer proof; an unchanged binary is not that proof.

## Verification

636 current source/cold tests PASS across 15 suites, zero skipped; architecture
PASS. This includes 57 collector and 29 wiring witnesses, plus 550 affected
capture/lineage/legacy/financial/Numba/reactive regression witnesses. All are
pure source/doubles; no account, SDK root-facade or real-fork claim is inferred.

The suite covers scalar/process/metric source wiring, exact request changes,
task/generation joins, stale/duplicate process envelopes, ownership/thread/task
checks, capacity before delegate, single invocation, close/release, failed
preparation/native/adapter/harvest, cancellation and detached snapshots. Seven
old/new source-extracted close-order cases keep existing collector behavior when
reactive capture is disabled. Context tests use copied contexts and a synthetic
child PID, not an observed POSIX fork or actual child accounting.

Initial source gate retained 312 PASS/one FAIL: invalid finite counters were
rejected before raw custody. The narrow successor preserves exact finite JSON
floats for audit, then the unchanged typed validators still reject `1.0` as a
counter. No float-to-int coercion, nonfinite acceptance or tolerance change.
The complete affected suite was requalified; historical PASS nodes are not added
to the 636 unique current witnesses. The original failure/preimages/cost remain.

## Limits And Next Work

This is not full WFO qualification. Precomputed score reuse and selected cold-OOS
branches explicitly add unjoined reasons instead of disappearing from the
roster. Their remaining integration is required before a whole-study claim.
Raw native online observations keep `reactive_online_reducer_observations_v1`;
no scored-bar conversion or six-counter completeness is claimed.

Next: complete those exact batch/reuse/cold-OOS joins and qualify public scalar,
process and mature-meta routes with original account/error/ownership parity.
Use existing registered recipes and evidence; do not rerun completed research
optimization merely to obtain a newer receipt. Freeze any runtime request roster
and output/resource admission before executing. Remaining distinct lifetime,
scoring/performance and final16.8 artifact/installed/coverage work remain open.

## Resources

Zero native imports, accounts, optimizer proposals, learner fits, builds, network,
benchmark or CI/release calls. Source commands used 70.966133650 seconds including
the failed suite. Cleanup used 11.203162141 seconds; with 180 seconds planning/
final custody allowance the booked total is 262.169295791/600 seconds.
The source loader used explicit namespace shells, not installed root-facade
qualification. Requested audit data/financial outputs were not removed for speed.

Host cleanup checked 153 PIDs/80,714 pins/eight exact source-document transitions;
removed 35 inactive synthetic files and 16 internal links without following them.
Scratch is zero. Observed free delta +364,544 bytes; cleanup observation ended at
5,416,435,712 free bytes/5,859,276 inodes, retained 2,158,592 bytes before local
publication and current-image HWM 82,968,576 bytes. All source, old outputs,
FAILs, alphas/data, exact artifacts, environments and offline dependencies remain.
No repeated 429-group dedup or second booking of its historical recovery.
