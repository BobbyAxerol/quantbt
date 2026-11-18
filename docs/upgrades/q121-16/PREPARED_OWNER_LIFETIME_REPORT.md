# Current Prepared Evaluator - Mixed Owner Lifetime

18November2026UTC. **SCOPED_SEGMENTED_LIFETIME_PASS / HISTORICAL_REFCOUNT_FAIL_RETAINED**.
[Admission](PREPARED_OWNER_LIFETIME_ADMISSION.md),
[codec successor](PREPARED_OWNER_CODEC_SUCCESSOR.md),
[reference successor](PREPARED_OWNER_REFERENCE_SUCCESSOR.md),
[machine index](prepared_owner_lifetime_result.json),
[cleanup](../../maintenance/Q121_16_7_PREPARED_OWNER_CLEANUP.md).
Q121-16.7/16.8remain OPEN; no CI/release or general performance certification.

## Actual Scope

The existing `NativePreparedEvaluationRuntimeV1` executed12distinct immutable
request implementations through both `evaluate` and `evaluate_score_columns`:
command tape,IR,dynamic portfolio,atomic/bounded packages,intrabar terminal,
units,notional,weight,equity-fraction,pct-equity-transition and shared target.
Exact f2fcb0a0 wheel/6429aeac ELF was freshly staged; core came from current
source, not a final installed wheel. No production or native change/build.

Tiny constant-price controls have nonzero fees, explicit residual positions,
literal money/counter oracles and distinct metric calendars. They test account
and owner contracts, not alpha edge or real-market economics. A131073bar flat
tail on the command fixture creates a real account-frontier cancel opportunity;
it is not long-horizon trading evidence. All-1 parallelism was explicit, but a
caller plus one persistent Rust worker is two OS threads, not one.

| Original observation | Result |
|---|---:|
| Physical batch calls / input slots |298 /3576 |
| Captured slots / off slots unmeasured |3552 /24 |
| Observed native account starts / openings |3506 /3506 |
| Attested queued nonexecution rows |46 |
| Observed commands / committed fills |9348 /9348 |
| Captured physical execution crossings |296 |
| Expected post-finance adaptation faults |8 |
| Stale-binding preflight checks / financial calls from them |16 /0 |
| Main cycles, both projections in each |144 |
| Separate process/runtime owners |3 |
| Current source tests / architecture |66 PASS / PASS |
| Financial retries / optimizer proposals / native builds |0 /0 /0 |

Do not sum unlike scoring units. Original observations are38,541,302full-session
steps,1,460intrabar-delayed steps and8,760target steps; each includes its declared
opening baseline. Queued rows retain unavailable metrics, not successful zero
returns. Capture-off slots are not retrospectively assigned measured starts.
The scalar public call did not call `as_dict`; dictionary output was a separate
cold read after execution. All raw/public/column/work/capsule/error packets were
saved before financial assertions; full cold census joins every original row.

## Failures, Recovery And Meaning

Four pilot batches passed. Repeated AST preparation in the cold harness made
the original conservative forecast exceed900seconds. Cache only the closed
codec functions, not data/state. All original packets were cold-replayed three
times and matched compressed bytes/types/bits exactly; fresh/cached negative
and independent-array tests passed. The216.55second revised forecast is an
admission estimate, not an engine speedup benchmark.

The first main process stopped after three batches: recovery had refcount4before
and2after, failing equality. Independent source review plus archived-function
weakref tests identify a stale-exception traceback cycle retaining old bindings
until GC; packet timings alone do not identify the exact collection instant.
The harness now clears that traceback only after preserving/validating the
expected error. Native code and the before/after equality predicate are unchanged.
Cold audit certified that saved financial output against literal/public/work/
pilot checks, but its ownership baseline stays INCONCLUSIVE_GC_RELEASE. The
original FAIL is not rewritten or counted as a successful ownership observation.

Only the291unused batches ran under a separate owner. Both projections share
that owner throughout144cycles, while the first projection's earlier frontier
belongs to the stopped owner. Generations and physical IDs are process-scoped;
this is not exact resume or one owner surviving the entire frontier sequence.
Both actual account-frontier cancels qualified; no per-bar interruption claim.
All16stale checks rejected before native dispatch. Eight deliberate report
faults retained completed financial work without replay; escaped output/work
remained unchanged through reset, close and release.

## Resources And Custody

Regular checkpoints had FDs5,threads2,no children; after close FDs5,threads1.
From cycle64, RSS range4,055,040B and slope47,251.53B/cycle are below the
registered10,409,369.6B/65,536B gates. RSS grew from206,311,424B atcycle0 to
212,242,432B at144 and213,278,720B after close; this is not a zero-growth or
unbounded-lifetime proof. No allocator trim was used. Cache reports retained
5,105B; immutable request/market buffers outside that cache are separately
owned and included in process RSS, not claimed to fit in that small number.

67.090269540guarded seconds include the failed main attempt; host cleanup took
13.002088591seconds. With240seconds planning/closeout booking, total accounting
is320.092358131/1800seconds under the unchanged04:30UTC hard stop. The unused
allowance is not a benchmark. Cleanup checked151host PIDs/cwd/FD/maps and71,797
protected files/one plan-preimage transition. Removed only71inactive scratch
files/three internal links without following; scratch0,free+6,520,832B,
final5,617,958,912B/5,863,382inodes,HWM57,085,952B,retained18,399,232B before
publication/96MiB. All full outputs/source/old FAILs/wheels/data/alphas/env/cache
remain. Native staging is gone; future native use requires fresh exact staging.

This closes the scoped mixed prepared owner composition only. Other resource
owners, complete public WFO lineage/scored-calendar joins, strict matched Mode1
performance and16.8final artifacts/installed coverage remain separate gates.
No historical dedup, completed optimizer or financial study was repeated.
