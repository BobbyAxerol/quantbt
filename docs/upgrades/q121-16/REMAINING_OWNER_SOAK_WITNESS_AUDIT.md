# Remaining Owner And Soak Witness Audit

2026-11-16 UTC. **INVENTORY ONLY; NO EXECUTION AUTHORITY.**
[Admission](MODE1_COMPLETE_CAPTURE_QUALIFICATION_ADMISSION.md). Canonical
`/root/bobby/pool_alpha/quantbt` HEAD `19c5f5b8cfd9a96ebe58f5cb55af8d7108daa1ae`.
WT0449f66 unmerged;16.6 scoped complete,16.7/16.8 open. Main owns original Mode1
capture. No graph/profile implementation,Carry optimizer-state audit/restart,
or P-TA/P-EXEC/completed-account replay.
Owner update:main143 source tests/architecture PASS;5362-function/14022-caller
pstats plus synthetic21448 phase edges/1024 branches fit three typed pieces
losslessly. Reported,not independently checked here;actual runtime seal pending.

## Requirements And Reuse

Read AGENTS,16.7 plan and V1.4 guide Q121-03/09/15 A-I,31.1-8,R121 register,
35.7,42.1-4/42.7. Required: independent mutable account/order/liquidity/RNG state;
fresh-equivalent reset after success/reject/liquidation/exception/cancel/churn;
stable escaped views; safe GIL/lock teardown; failed-output prefixes; supported
checkpoint state; sustained bounded resources and release. Retention cannot
change economics, clocks, callbacks, RNG or mandatory audit.

Selected bodies below are current source discriminators, NOT executed receipts.
Reuse requires exact affected source/test/helper,dependency/native,input/state,
callback/retention/platform/contract identity. Actual qualification also requires
loaded producer,expected physical roster,original output/frontier and measured
resources. Test/report hashes alone are insufficient;no new PASS here.

The [earlier map](REMAINING_RESET_CANCEL_SOAK_MAP.md) RC01-12 remains the branch
inventory, not certification. Its then-live Carry statements are historical;
current plan retains27/28 origins/terminal FAIL. No family waived. B02's proposed
executable-only target bars are superseded by opening-inclusive Rust target work,
not interchangeable with opening-exclusive Numba units.

## Exact Existing Witnesses

Bxx identifies the hash register. B04/B06-11 bodies inspected; B05 retained JSON.
Names, availability skips and green suites alone never establish current PASS.

| Exact existing witness | Honest reusable scope and missing control |
|---|---|
| B06 `test_perf02_prepared_runner_reuse_has_no_residual_state_or_output_alias` | Fresh baseline,128 reuses/96 passive orders; equity/position/fingerprint/reset/arena checks; saved arrays exact after buffer release. Carried reset forbidden. No cancel/fault/OS series. |
| B07 `test_phase73_all_certified_requests_use_one_native_batch_boundary` | Eleven implementations: static,IR,four targets,shared target AND portfolio-market,two packages,intrabar; alignment/direct parity/one crossing. Omits pct-equity-transition; not all enum variants. |
| B07 `test_phase73_worker_releases_request_owner_before_batch_result_is_observed` | Four two-worker batches restore refcounts before observation, not RSS/FD plateau. |
| B07 `test_phase73_cancel_budget_window_and_signature_guards` | Cancel BEFORE evaluate,canceled/empty fingerprint,reset/rebind; not in-flight interruption. |
| B10 `test_perf03_exception_discards_unsubmitted_staged_rows_and_requires_reset` | Stage then raise: poison/dirty,discarded row,zero scheduled buckets; reset recovers one fill, not every-field fresh equivalence. |
| B10 `test_perf03_business_rejection_remains_per_command_not_callback_atomicity` | Per-command rejection differs from callback/structural batch discard; staging is not submission. |
| B08 `cancel_is_local_and_reset_expires_old_tokens` | Committed frontier/position/equity retained; token expires on reset, not order cancel/process kill. |
| B08 `failed_output_keeps_committed_fill_and_disallows_retry` | Committed finance survives output/reducer error; no dirty retry. Not durable archive/fatal-OOM proof. |
| B08 `fresh_resume_preserves_inventory_funding_and_driver_bytes_at_every_boundary` | Suffix finance/events,caller bytes,pending clock/transaction state. In-process only; durable bytes explicitly unsupported, not arbitrary Python/ML/optimizer hydration. |
| B09 `test_native_event_repeated_score_rss_plateaus` | Actually30 scores then Python tracemalloc current<2,000,000 B/peak<8,000,000 B; NO process RSS/time-series plateau. `test_native_event_consumed_queues_are_released` only checks ten scores/last fill count<=2. |
| B04 `run`,B05 Phase71 JSON | Historical IR WFO4096 bars/32 candidates/four folds/two workers/30 repeats;11 RSS samples162.9765625 MiB/spread0;reset/pre-cancel/recovery/closed flags. JSON lacks source/artifact identity and newer harness work fields. Diagnostics pre-close,not teardown. Unread _rss_mb current/high-water semantics unknown. Not current-source/process-tree plateau or current throughput proof. |

**Map-reported lookup keys only; bodies/dependencies NOT authenticated here:**
`rust/native_event/src/prepared_work_tests.rs` names
`prepared_frozen_matrix_survives_identical_reuse_runtime_reset_and_close` and
`prepared_queued_cancellation_has_no_native_probe_or_account_start`;
`tests/test_phase76_reactive_wfo.py` names
`test_phase76_worker_cancel_discards_active_child_without_leak` and
`test_phase76_worker_death_recovers_with_new_generation_and_no_market_ipc`.
B01 also inventories target probe/capsule/financial ownership witnesses.
These are receipt lookup keys, not new PASS. Prepared cancellation is mapped as
pre-execution; running tasks finish. Preserve that contract. Process discard is
different and requires fork-safety gates.

## Missing Controls

Unlisted paths are mapped pointers,not fresh reads. RC01-12 variants remain
required unless explicit delegation/dependency proof permits physical reuse.

| Population | Smallest missing closure after authenticated reuse |
|---|---|
| Direct/shared targets;prepared transport | Reuse mapped probes/capsules/tiny public controls. Two distinct executions preserve first output/work through release/close. Both prepared projections:observed queued/running cancel(existing finish semantics),reset/rebind/stale rejection,post-fault recovery. Five direct kinds plus shared target,including pct-equity-transition. No one-shot cancel API invented. |
| Static/IR/portfolio/package prepared;generic WFO | B06/B07 reset/refcount evidence useful. Common session/transaction needs starts after preflight/reset,actual submissions,commit-only fills,completed observations and failed/unknown prefixes through execution/prepared/NativeWfoMetricMatrixV2. run_count,tape inventory,returned rows are not authorities. Fixed two-candidate/two-fold lifecycle/control,retained matrix after close;no optimizer. |
| Target-WFO bypass | target_wfo run_active/execute_one and NativeTargetWfoRuntimeV2 bypass prepared. Forward target probes through each candidate/fold/retention task,construction failure/queued cancel;selected audit separately debited,not alias. Tiny lifecycle composition remains missing. |
| Numba/routed legacy/portfolio | B11 canonical _engine_units_v2:twelve returns,opening write/range(1,n_bars)/liquidation tails,NO work-owner argument. B03 isolated7ee8cc5 capture/23-field identity/ledger has1,359 cold nodes,actual JIT pending;not integrated/compiled proof. Authenticate it,then missing actual compiled enabled/disabled twelve-return/error-prefix parity/cost only. Keep explicit opening-exclusive numba_units_executable_calendar_steps_v1;standalone bars null. Portfolio fixed/equity and vectorized/basis/stat-pair/package routes need their own loop/commit authorities,retained-output/churn->fresh-success checks. Numba entry is not FFI;no Rust substitution. |
| Event static/Python/numeric/process | Reuse B08/B10/Phase76 semantics. Session/driver/coruntime count actual delegation including raises AFTER context creation. Churn/liquidation or supported callback/provider fault->fresh-equivalent independent fixture;stable views,staging discard,error/prefix,close/join. Queued native,safe-boundary session and active process cancels differ;retain GIL/lock/fork gates. |
| Intrabar direct/prepared | Distinct commit path:seven fill sites,liquidation/terminal flatten,delayed t-1/final n-1 observations,command applicability. B07 metric parity is not producer/lifetime proof. Missing predecessor->fresh successor,retained output/release and prepared queued-cancel/reset. No target authority inheritance. |
| Portfolio/shared/atomic/bounded/scenarios | native_portfolio_package five v1/five v2 branches:prove delegation/arguments before alias reuse;shared-target differs from portfolio-market;two scenario IDs. Each crossing once,generated submissions versus previews,atomic rejected-preview rollback,post-commit adaptation error. Financial PACKAGE proof is not legacy-wrapper proof. |
| Financial static/feedback/package;bar controller | Keep native-currency commit/carry command-origin authority. B01 financial e18239bc... versus target1913a40c... needs exact unchanged-dependency join. Reuse CALLBACK_ERROR/RAW_REJECT;add missing reuse/release/failure-success composition only. Raw callbacks REPLACE typed subtotal. Event-only bars N/A;bar-controller calendar separately unqualified. |
| Output/report/cache/checkpoint | Saved snapshots survive reset/close;scopes close on errors. Consumer-only faults use saved packets,not finance replay. Slow sink/cap/flush:truthful incomplete prefix,no premature success marker;release/evict then success. Supported cuts:before funding,primary-fill/before feedback,pending cancel,interest/before payment,expiry/before settlement,before flush. Reuse existing cuts;only missing supported cuts execute. Unsupported persistence explicit,no deployment reset-flat. |

Join disjoint terminal physical leaves to an independent expected roster.
Full-IS/shards share one generation; aliases/cache hits add no account; one batch
FFI is one crossing, not per row. Starts/progress are lineage, not extra six-counter
units. Unknown/unreceived/overflow stays null/unavailable with reason; zero needs
positive nonexecution proof. Known failed work remains known, not successful
finance. Resource success does not create absent producers.

## Proposed Finite Package, Not Authority

Close writers and seal reusable/invalidated/missing dependencies first. B12's
1,414 cold nodes used literal owners,not native execution; affected installed-core
certificates invalidated. Old e182 wheel lacks target capture; mapped later1913
controls need authentication. Final loaded-binary/core/source/WT0449f66 joins and
affected16.8 consumers remain; build/install needs separate admission.

First actual tranche: prepared-target public lifetime/cancel/recovery,then event
staging/reset where owners exist. Common-session/intrabar/portfolio/Numba need
focused producers/source gates first. Do not repeat qualified economics for dates.

Proposed FIRST package ceilings,not all remaining RC01-12 branches:

- Source:one thread,RSS512 MiB,120 s/command,600 s total;scratch16 MiB/retained16 MiB.
  Zero build/JIT/accounts;reuse unaffected nodes.
- <=FOUR later tranches,one persistent lifetime and one worker/numeric thread each,
  <=180 s/tranche;source/runtime/closeout<=1,440 command seconds including120 s
  closeout. No overlap with main runtime/timing.
- Each:128 cycles+16 settling,24 additional reference/fault invocation slots;
  <=4 starts/invocation AND600 starts/tranche;128 input calendar slots/account,
  eight commands/16 committed fills/account. Package<=672 invocation slots,
  2,400 starts,307,200 requested calendar slots,19,200 commands/38,400 fills.
  Allowances NOT actual counters;record attempts/starts/FFI separately.
- Save original output/work;faults at16/32/64/96 if supported,then fresh-reference
  recovery;sample0/1/4/8/16/32/64/96/128/144/close. Use barriers for queued/running
  proof. Vary declared candidate inputs within frozen semantics;constant retention.
- Process-tree RSS<=2 GiB,scratch64 MiB global,retained64 MiB/tranche+16 MiB source
  (=272 MiB). Disk>=5 GiB PLUS remaining forecast,inodes>=10,000. No trimming.
  Zero optimizer proposals/fits/network/historical replay/automatic retries.
- Prospectively admit host/baselines/plateau criteria. Suggested diagnostic bands:
  cycle64+ RSS range<=max(8 MiB,5% cycle64 RSS),positive fitted slope<=64 KiB/cycle;
  no unexplained owned FD/thread/worker increase after close. Not retrospective
  thresholds or substitutes for matched p50<=1.05/p95<=1.10/RSS<=1.10 gates.
- Measure CURRENT versus PEAK process-tree RSS/children,FDs/handles,threads/pools,
  refcounts,cache bytes/evictions,arena live/capacity,audit/scratch/post-close
  reclamation;allocator capacity distinct from leaks,tracemalloc supplementary.
  Timeout/OOM/lost worker/missing output/exhaustion stays FAIL/INCONCLUSIVE,no
  extension. Predeclare inactive scratch/protected hashes;retain cleanup receipt.
  Source closure,conformance,public integration,soak,matched performance,16.8
  remain separate.

## Actual Read Scope And Hashes

Four required inputs plus TWELVE additional files. All sixteen full SHA256s
matched at inspection/pre-write;only pre-existing dirty plan differed
from HEAD among inspected tracked inputs. A=required,B=additional. Full content
except plan/guide/B10 ranges;heading/keyword searches also charged,including full
raw stdout where displays truncated. Stable hashes do not prove writer closure.

```text
A1 AGENTS.md
bbfe9a1a0446e0e3e4d6549079fef74fab67a82519345409fe2d05eee460c0bf
A2 docs/upgrades/q121-16/MODE1_COMPLETE_CAPTURE_QUALIFICATION_ADMISSION.md
1953c2e81562a9ae0819f76a621f83f792685d00c1ff1c0f62c608b20b3a3cdf
A3 upgrade/implement.md
75630ffa5d587e27bd6ef0a8798110e0ac6c7f40f70ffc34bb2f65c13251aeec
Plan:49965-50055,51168-51255; context49500-49640; keyword searches.
A4 upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md
436752f1b60877f24bfe8453b9e99f9abdf34bade345839b4cb7ab3f633955bc
Guide:4451-4613,4979-5054,5435-5510,5891-5966,6105-6125,
6386-6391,7241-7322,7375-7394; heading/keyword searches.
B01 docs/upgrades/q121-16/REMAINING_RESET_CANCEL_SOAK_MAP.md
36602e3b814828515e0de014800f46c29f4a85b9006a2e6b3353440f0a15437f
B02 docs/upgrades/q121-16/LEGACY_NATIVE_OWNER_IMPLEMENTATION_MAP.md
4636c86aa89401e9dbdd63e6f26817f68bce40024cc074aad93caaf7925c496b
B03 docs/upgrades/q121-16/NUMBA_CAPTURE_LEDGER_SOURCE_REPORT.md
6acb202025a8d18ecefcab1f95a60884fb611b7d5a74bae4a1d5bae80fed496b
B04 benchmarks/native_event/benchmark_phase71_runtime_soak.py
8e02199c359d11613b6516d2d92b64743f5a7d45b1d296cfa0d0ddd827e8bf32
B05 benchmarks/native_event/results/phase71_runtime_soak.json
b898a7b551449aa2a59277990668d3a374296692a991a91e005dd5de5af8a19c
B06 tests/test_perf_02_session_reuse.py
d9a312a9936f221e120d4d5dcfbe5829af2c4d2ce38a6d2109a5f81de2389e3b
B07 tests/test_phase73_prepared_evaluation.py
9ba0bcf45efe796244b87d753abc30b347807bedf6fb93c966a664050947f70a
B08 rust/crates/quantbt-engine/tests/q121_session_safety.rs
6b93d7576b3f46c472d8764733aa7571242b34d07ec5246e2f2556023ecde4fa
B09 tests/native_event/test_reactive_memory_lifetime.py
b252cdbb98a7ee36e6c1b8f77805d7259574e9a393d3fad8d4569a843bbee4ff
B10 tests/test_perf_03_reactive_boundary.py (1-65,300-490)
58b06d539a4d74b0376203b51f4ac3dbe8666fe2dd2e6e69717b67b767b5de4d
B11 src/quantbt/core/vectorized.py
739133d9d70360a6539d9c9dc184c0b570c3feed731f48dc9ffd136e5c6543da
B12 docs/upgrades/q121-16/LEGACY_NATIVE_BRIDGE_REPORT.md
43d6fb15f2651bc5ba702c8152fea1aae045d239094705a227848160248440a8
```

Reads:pwd/rg/cat/sed/wc/sha256sum,Git identity/status/name-only diff,UTC date.
Discovery not body inspection;native directory absent. Text-only wc recount. Pre-write conservative
export charge467,589 B includes14,848 B initial/recount allowance;32,768 B reserved
for document/final read checks gives<=500,357 B (<524,288 B). Reported shell read
time0.026 s pre-write, final total bounded<1 s (<60 s); not runtime resource proof.

Only this <=16 KiB audit authored; no other edits/commit/scratch, imports/tests/
finance/native/optimizer/JIT/build/network/process control. Existing dirty plan
and untracked admission preserved. No background/source-writer session launched;
this sidecar writer closes after final single-file verification. Main must close
its other writers before shared seals. Full dependency receipts, loaded binaries,
raw public archives and unlisted bodies NOT authenticated. No all-owner, installed,
matched-performance, sustained-soak or whole-phase PASS.
