# Persistent Reactive Process Worker Lifetime

18 November 2026 UTC. **PASS_PROCESS_SCALAR_POOL_LIFETIME_NOT_METRIC_EXECUTOR**.
Existing Q121-16.7 under the [completion contract](COMPLETION_EXECUTION_CONTRACT.md).
[Admission](PROCESS_PUBLIC_LIFETIME_ADMISSION.md),
[machine index](process_public_lifetime_result.json),
[cleanup](../../maintenance/Q121_16_7_PROCESS_PUBLIC_LIFETIME_CLEANUP.md).
This is bounded lifecycle/accounting qualification, not an alpha study,
performance improvement, full-WFO certificate or permission to release.

## Owner And Execution

The real `ForkReactiveWfoWorkerV1` uses its unchanged scalar session pool,
`metric_executor=None`, one in-flight task and one OS thread in each process.
One parent worker handles 144 scheduled calls. Intentional callback errors at
16/64 and active cancellations at 32/96 create five distinct child generations
2--6, not one native Core used 144 times. The next scheduled task recovers;
failed accounts are not retried. Close/release is followed by one independent
fresh normal account. Twelve PID/start-time epochs cover all pilot/main/fresh
children, including the zero-dispatch cancellation control.

Public preparation owns immutable market data inherited copy-on-write. Native
finance, callback details and full consumed outputs stay child-local; original
Pipe bytes are captured without replacing serialization. Maximum actual request
and response payloads are 730 and 4,687 bytes. The scalar request has a market
digest, not a market tape; the strategy fingerprint is a bounded digest, not an
account curve. Original public/IPC objects are trusted-local binary evidence;
there is no public or external pickle decoder.

The exact existing native 0.4.4 wheel is reused:
`12f857650c8f7ed8ec3e65e5c559fd140425992019c3300cfd15decb22b2b4f9`;
ELF `2d2fe5ef8ca13b0f4edd86c1d0c429836c8b355de37d74329c34d834b7d461a3`.
RECORD/source/origin/capability and zero-account safe-fork startup gates pass.
No production source, Rust, default, account, sampler, selector or ML change;
no native build, optimizer, completed study replay, network, CI or release.

## Financial Controls

Synthetic 128 hourly observations at constant price 100, capital 1,000,
leverage 5, maintenance ratio 0.005, multiplier 1, one-way fee 1/128,
no funding/slippage/flows and next-open V3. These deliberately explicit costs
are test economics, not a venue calibration or changed production default.

| Case | Equity | Fee / turnover | Fills / position |
|---|---:|---:|---:|
| Normal: decisions 0/3, fills 1/4 | 998.4375 | 1.5625 / 200 | 2 / 0 |
| Churn: 64 alternating fills | 950 | 50 / 6,400 | 64 / 0 |
| Callback error: committed prefix through bar 2 | 999.21875 | 0.78125 / 100 | 1 / 1 |

Closed-form Decimal controls, capture off/on and fresh-reference deterministic
native fields agree. All original dtypes, shapes and float bits are retained;
seven registered timing fields and the separately verified work sidecar are
excluded from deterministic equality. The adapter adds exactly the two declared
window fields; native and post-adapter mappings are checked at their own boundary.

The callback stages an exit then raises its original `LookupError`; native
diagnostics preserve the committed prefix and the staged exit is not submitted.
The parent preserves the documented `ReactiveWfoWorkerError` wrapper, not the
same exception object across processes. Full original child traceback is kept.
Active cancellation observes a live PID/start-time-bound callback at bar 2 and
uses the real parent discard. Its context shows equity 999.21875/position 1, but
the killed child's terminal native counters remain **UNKNOWN**, not zero or
inferred from that context. Predispatch cancellation sends no financial task.

The existing scalar row's `volatility=0.0` remains a legacy placeholder; this
lane does not claim a newly measured return-volatility statistic or alter it.

## Complete Population

| Measurement | Result |
|---|---:|
| Current source tests / subtests / skipped | 197 / 37 / 0 |
| Caller attempts / financial dispatches | 151 / 150 |
| Completed native returns / normal parent returns | 144 / 143 |
| Intended callback errors / active cancels / predispatch cancel | 3 / 3 / 1 |
| Retained unintended parent harness-error response | 1 |
| Captured native starts | 146 |
| Captured committed steps / scalar observations | 18,313 / 18,313 |
| Captured commands / committed fills | 4,567 / 4,567 |
| Native work unavailable: one off plus three active kills | 4 tasks |

Committed steps and streaming observations are not certified physical
`scored_bars`: that coordinate is unavailable, `six_counter_complete=false`,
and automatic whole-WFO lineage remains unqualified. Caller hashes do not
substitute for library-produced complete study/fold/generation lineage.

## Resources And Ownership

Warm comparable checkpoints are 65/97/128/144, each with a live recovered child.
Combined sampled RSS is 302,772,224--302,837,760 bytes: range 65,536 bytes and
slope 983.49 bytes/cycle, inside the frozen bands. PSS is reported separately
(218,856,448--220,134,400 bytes); parent plus child RSS is not unique physical
memory because market pages are shared copy-on-write.

Parent prepared-object refcount is 4 at warm checkpoints. Cached child native
Core/prepared-market refcounts are 2/3 with stable identities within each PID
epoch; they are not merged across generations. Successful test strategies are
reclaimed. Live parent FD/thread counts are 9/1 and child counts 11/1, stable
within generation. After release the parent has 5 FDs, one thread and no child,
matching the opening descriptor/thread baseline. Seven graceful-child closes
also pass empty-pool and escaped-value checks. Active-killed children do not
receive fabricated finalizer receipts.

The first normal/churn native mappings, detached work and parent scalar results
remain unchanged across permitted reuse/reset/discard/close. Canonical equality
distinguishes bool from int and retains numeric bits. This is a finite Linux
process-pool resource witness, not universal allocator, arbitrary callback,
unbounded soak, cross-platform, parallel or no-OOM proof.

## Failures, Recovery And Remaining Scope

Three supervisor FAILs remain: fake task namespace (187 PASS/1 FAIL), the first
off pilot's incorrect window-mutation assertion after native finance completed,
and exclusive-create refusal when a successor startup reused an old output name.
The original off native packet is reused for financial off/on comparison;
its parent return and old lifetime assertion remain failed. No account was
redispatched to repair a harness, renderer or receipt. Later pilot packets are
cold-reused under unchanged financial dependencies; the stricter current lifetime
checks are applied to the main sequence, not retroactively claimed for old code.

The [task](PROCESS_LIFETIME_TASK_FIXTURE_SUCCESSOR.md),
[window](PROCESS_LIFETIME_WINDOW_ADAPTER_SUCCESSOR.md),
[startup custody](PROCESS_LIFETIME_STARTUP_CUSTODY_SUCCESSOR.md) and
[independent-review gate](PROCESS_LIFETIME_REVIEW_GATES_SUCCESSOR.md) successors
preserve preimages, errors and all costs. Recorded commands total 187.824338s;
cleanup plus 180s planning/final-custody allowance gives 384.937136s booked,
not a speed benchmark. Host cleanup verifies 80,519 protected paths, removes
only admitted inactive scratch, and preserves every packet/error/artifact/source.

The metric-witness process executor is distinct and still required. Python and
Rust callback owners, sparse/block and candidate-batch lifetimes, static request
refcounts, financial/package/checkpoint/sink lifetimes, full-WFO/scoring lineage,
strict matched performance/Mode 1, clone policy and final Q121-16.8 work remain
open. No complete RC05/RC12, whole phase, general regime robustness or profitable
strategy claim follows from these controls. Historical 429-group dedup is not
repeated or booked as a new recovery.
