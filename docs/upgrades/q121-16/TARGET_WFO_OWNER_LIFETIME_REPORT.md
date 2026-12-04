# Target WFO Persistent Lifetime And Resource Qualification

17 November 2026 UTC. **RC04_TARGET_OWNER_AND_SCOPED_RC12_PASS /
Q121-16.7_AND_16.8_OPEN**.
[Admission](TARGET_WFO_OWNER_LIFETIME_ADMISSION.md),
[pre-finance review successor](TARGET_WFO_OWNER_REVIEW_SUCCESSOR.md),
[machine index](target_wfo_owner_lifetime_result.json),
[cleanup](../../maintenance/Q121_16_7_TARGET_WFO_OWNER_CLEANUP.md).

## Scope And Financial Contract

This qualifies the existing `NativeTargetWfoRuntimeV2` persistent target scorer,
not generic signal-WFO, prepared process workers, continuous deployment or every
RC12 lifetime. No package/Rust source, accounting, timing, objective, sampler,
selector or Ridge changed. Exact native a678b03a was re-used after current build
input, RECORD, staged-member, ELF/origin and capability verification; no rebuild.

The fixed two-candidate/two-fold fixture has constant synthetic prices, capital
1,000, leverage5, fee1/128 and zero funding/slippage. Each local account opens
flat, enters at local1 and exits local4, then stays flat. Variant A uses +1/-1;
B uses -.5/+.5. This is a lifecycle/cost oracle, not alpha or real-market edge.
Long flat tails serve the cancellation/resource test; they are not long OOS.

| Independent per-account expectation | A | B |
|---|---:|---:|
| Final equity | 998.4375 | 999.21875 |
| Total fee | 1.5625 | .78125 |
| Turnover | 200 | 100 |
| Commands / nonzero fills | 2 /2 | 2 /2 |
| Terminal position / funding / liquidation | 0 /0 /false | 0 /0 /false |

Each candidate/fold has a new account. Selected audit candidate11 costs two
additional accounts; no cached score is called an audit. Curves are not stitched.
Pilot and main are separate processes and separately identified owners, even
when their process-local numeric native IDs coincide. Main preparation is once
per lifetime; immutable market/template and two prepared tapes are re-used.

## Actual Work And Parity

Eight pilot calls (24 candidate-fold slots), then one precancel, one in-flight
cancel, one reset recovery, and144cycles of score+audit: **299 public batch calls /
900 input slots**. Captured execution crossings295; four capture-off calls remain
unmeasured rather than zero. The prospective896-start ceiling was not treated
as an actual-start measurement.

| Original observed coordinate | Value |
|---|---:|
| Captured candidate-fold slots | 888 |
| Capture-off slots, work unavailable | 12 |
| Attested queued nonexecution slots | 7 |
| Actual observed account starts / openings | 881 /881 |
| Submitted execution commands / committed nonzero fills | 1,762 /1,762 |
| Completed native metric-calendar steps, opening-inclusive | 57,737,216 |
| Main cycles / expected post-finance adaptation faults | 144 /8 |
| Financial retries / optimizer proposals / builds | 0 /0 /0 |

The scoring unit is `target_metric_calendar_steps_including_opening_v1`, not
daily return samples, requested bars or a Numba opening-exclusive count.
Every captured native row is joined to its request/fold/output ordinal; captured call IDs
are unique within process, reset generations match the prescribed schedule,
and each phase retains one owner. Cumulative `worker_tasks` counts returned
scheduler rows, including cancellation, NOT account starts.

All pilot raw off/on fields match, except that explicitly cumulative scheduler
coordinate. Every later successful raw scalar/array/fingerprint/metadata field
matches its same-input pilot reference under that same rule. Raw, detached
work, original native capsule, public result or original error are durable before
assertion. Public adaptation preserves every raw field, including NaN bits and
integer dtypes; complete output caps/readback remain enforced.

## Cancellation, Failure And Release

Precancel attested four queued rows and no accounts. In-flight cancellation was
observed inside the existing execution interval after a fixed5ms observer delay:
one account completed, three rows were canceled before execution. Successful
rows pass the full money oracle; queued rows retain NaN unavailable metrics,
zero activity and explicit sentinels. **This is account-frontier cancellation,
not aborting a running native account mid-bar.** The observer was joined.

Reset cleared cancellation, incremented the generation and permitted a separately
debited complete score. Resets at32/64/96/128 also preserve same-input results.
At16/32/64/96, both score and audit deliberately fail public adaptation AFTER
complete native work/output. Their eight original ReportFault traces remain;
no fake public success or replay. Following normal cycles compare against their
predeclared fresh reference. First output/work stayed unchanged through every
later call and explicit close; runtime weak reference was collected.

The post-close sample deliberately still has escaped scalar result/work data;
the loop's bounded last scalar/raw/work locals also remain until return. This
is not zero retained-output memory. Preparation cache entries/resident bytes
are cleared; no execution runtime or prepared native batch remains open.

## Resource And Verification Results

- 96 distinct valid pure nodes:62 unchanged fixture nodes re-used,34 current
  harness nodes executed. Initial84PASS and original source seals are retained;
  affected harness qualification is superseded, not counted twice.
- Independent pre-finance review found and corrected seven private custody/
  identity/budget gaps, plus complete reference parity. No financial account
  had run at that point. Architecture, exact startup, pilot, measured forecast,
  144-cycle runtime and independent full299-call cold census PASS.
- Soak command51.064974s; cold whole-roster94.837818s; all guarded commands
  160.570128s including both source/startup versions. This proof overhead is
  not hidden as delegate execution time, nor a matched speedup certificate.
- Maximum sampled command process-tree RSS200,044,544B. Cycles64+ RSS range
  4,050,944B versus bound9,799,680B; positive slope46,414B/cycle versus64KiB.
  Baseline193,490,944B; post-close199,991,296B, with explicit per-cycle GC and
  no allocator trim. Allocator-retained RSS is disclosed, not assumed reclaimed.
- FDs5->5, threads1->1, children none before/after. Normal cache/immutable-buffer
  and request references are recorded at all11registered checkpoints. This
  proves one bounded synthetic lifetime, not all platforms or process-fatal OOM.

Host cleanup checked161PIDs/63,653protected files and one exact plan-preimage
transition. Only two inactive native staging files were removed, no links;
scratch0, observed free+6,017,024B. Finalfree5,825,085,440B/5,872,665inodes;
retained16,015,360B before publication /96MiB. Cleanup14.618434s. Book120s
additional conservative source/control-read allowance plus final publication/
custody within1,800commands and the unchanged00:00UTC18November stop. No failed
financial control, output truncation or source/data/artifact deletion.

## Remaining Required Work

RC04's `NativeWfoRuntimeV2` signal owner and all other distinct reset/cancel/
soak lifetimes are not inherited from this target result. Full mixed-route/WFO
source joins, financial-controller scoring applicability and strict Mode1
comparative authority remain separate. B0/ENTRY already have loaded-surface
proof that the current capture API is absent; do not repeat that inventory or
infer missing work from public metrics. Their historical/segmented overall
INCONCLUSIVE gates stay unchanged. Final core wheel/sdist/installed consumers,
310-record/96-WP acceptance and handoff remain under16.8. No CI/release.
