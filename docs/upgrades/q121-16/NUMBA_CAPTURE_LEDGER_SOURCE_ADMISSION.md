# Numba Units Capture, Digest And Ledger Source Admission

Prospective16November2026UTC, opening10:28, hardstop12:28, under the
[completion authority](COMPLETION_EXECUTION_CONTRACT.md),
[16.7](../../../upgrade/implement.md#q121-16-7), detailed guide15.A--I/42.4--42.6,
[owner proposal](NUMBA_UNIT_OWNER_SOURCE_PROPOSAL.md) and
[raw layer](MODE1_DRIVER_NUMBA_SOURCE_REPORT.md).
Earlier closed grants/FAILs/costs remain; this is new implementation work,
not renewal of an expired native or benchmark allowance.

## Frozen Contract And Division

Main implements the bounded NumBa collector/once-only handle, an additive exact
boolean `capture_actual_work(..., numba_units=False)` requiring lineage,
snapshot/ledger accessors, and original native_vectorized Numba-units branch
wiring. Use the existing neutral source planner. No fake financial/native
binding; legacy=True alone does not enable Numba. Default false creates no
buffer/digest/record; no optimization-package import just for a disabled backend.
One loaded-owner lookup/disabled wrapper branch is permitted, not a measured
zero-overhead claim. The selected Rust financial branch/body stays unchanged.

A small source-bound backend observer scopes preparation, original single
kernel call and subsequent adaptation. Reserve only after Numba units is
selected; bind post-quantization inputs once, freeze raw owner immediately after
the dispatcher returns/raises, before metrics/pandas, then close adapter status.
The original twelve returns and account arithmetic remain. Never retry or pool
mutable owner state. Preserve original errors if capture/finalization also fails.
Unknown/overflow/invalid owner data retain raw words and explicit unavailable
statuses, not certified zero. Snapshot owns no mutable arrays/account objects.

One delegated author owns `numba_unit_identity.py` and its cold tests: exact
closed mapping, structured length-framed SHA256, streaming contiguous numeric
buffers without full tobytes copies. Fields are frozen below. Another delegated
author owns `numba_unit_ledger.py` and cold tests: source/task/owner reconciliation,
generation counted once with all consumers, independent physical roster, missing/
alias/cache/duplicate/failure/mixed-owner negatives. No new executor or reducer
definitions; use CounterEvidence and existing reduction rules.

## Units And Identity

Recommend/freeze the proposal's executable-only calendar mapping for the new
capture ledger: `numba_units_executable_calendar_steps_v1` = raw completed actual
loop steps, including liquidation transitions/tails, excluding opening write.
The raw standalone snapshot remains unratified/null by itself. Capture record
and ledger explicitly declare this mapping; it is not the Rust target opening-
inclusive metric-observation unit. Cross-route equivalence must check this
unit/semantic difference, not infer same work from equal numbers or normalize
away opening observations. This changes no metric, finance or old counter name.
No JIT/source/producer authentication is inferred from authored cold rows.

Submitted commands use the previously proposed finite resolved nonzero delta
rule before admission, including invalid-price/tradability/minimum/margin rejects.
Accepted live nonzero position mutations are fills; liquidation clearing is not.
Pure Numba account callbacks/FFI are NOT_APPLICABLE/null, not measured zero or
one FFI for JIT entry. Strategy generation belongs to its disjoint source unit.

Digest API: `numba_unit_request_digest(inputs)` requires exact dict fields:
`timestamps_ns`, `symbols`, `highs`, `lows`, `closes`, `target_units`,
`funding_rates`, `is_funding_bar`, `leverages`, `fee_rates`, `contract_sizes`,
`min_qtys`, `min_notionals`, `qty_step`, `tradable`, `init_capital`, `maint_ratio`,
`slippage`, `use_funding`, `output_kind`, `trading_days`, `retain_attribution`.
Before the first seal, add `base_currency` as the23rd exact string field so
identical numeric arrays in different declared account units cannot share an
executable identity. This preserves the configured label; it is not FX/price
validation or normalization and changes no financial argument/default.
Clock int64[bar], market/target/rates float64[bar,symbol], funding bool[bar],
per-symbol float64 vectors; optional minima/tradable distinguish None from an
explicit mask/vector. Qty-step is an explicit vector. Output kind is
`scalar_score`/`full_result`; scalar days positive exact int, full days None.
Retain exact float/array bits, dtype/shape/symbol order and all contents;
nonfinite numeric market/targets are retained by hash, not financially validated
or normalized again. Require caller-quiescent C-contiguous arrays; no mutable
strategy/account/RNG state, summary signature, implicit peg or metadata-only hash.

Capture schema `quantbt.actual_work.numba_units.v1`, exported types:
`NumbaUnitRecord(invocation, task_ids, parent_span_id, request_sha256, dispatches,
dispatch_outcome, dispatch_exception_type, preparation_exception_type,
adapter_exception_type, owner, raw_owner_words, owner_error_type, closed)`;
owner is exact core `NumbaUnitOwnerSnapshot` or None; raw words are immutable24
uint64 Python ints or None. Dispatch outcomes NOT_DISPATCHED/ACTIVE/COMPLETE/
FAILED/CANCELLED describe the Python dispatcher, not a rewritten account result.
`NumbaUnitCaptureSnapshot(run_id, producer_revision, records, capture_closed,
maximum_records=100000, schema=...)`. Immutable contiguous invocations per run;
0/1dispatch, bound digest before dispatch, closed records terminal; preserve
all separate preparation/dispatcher/adaptation/capture errors and raw prefixes.
`build_numba_unit_ledger(plan, snapshot)` returns metadata with source/schema/
calendar/coverage/reasons/units/counters and always full_study_qualified=False.

## Isolation, Tests And Resources

Writes only in the existing detached worktree, not active Carry source/artifact/
environment/pins/lane/lock. Main owns capture/work_capture/backend helper/wiring
and focused tests; delegated write sets above are disjoint. No shared financial
state or automatic integration. Close all writers before source seal/tests.

Source/cold only: no account/native/JIT kernel/compile/build/install/optimizer/
benchmark/network/CI/release. Tests use immutable contracts, literal raw buffers,
exact-body backend cold doubles and independent source rosters; never execute
`_engine_units_v2` or its py_func. Keep explicit NoNumba/import and dynamic kernel
denials. Actual compiled12-value parity/error-store visibility and economics
remain mandatory after separate admission when Carry frees the financial slot.

<=600new cumulative command seconds, <=120each, original12:28stop; book up to20s
reads per delegate plus main preparation. One cold test process/numeric thread,
RSS512MiB. Start worktree128MiB/proof24MiB/scratch16MiB, conservative168MiBextra
peak; count every old proof. Collect roster and forecast before execution,
prospectively adjust only justified retained/wholepeak if needed under owner
auto-approval; no output cap relaxation. Keep RAM512MiB/inodes10000 and disk5GiB
plus full remaining Carry6GiBretention/128MiBscratch and source remaining peak.
Preserve exact preimages/FAILs/receipts; no blind retry. Architecture, host-owner
scratch inventory/protected hashes and cleanup receipt precede scoped commits.
Remaining owner families/matched Mode1/reset/cancel/soak/16.8are not waived.

## Scalar Representation Review

Source inspection shows AccountConfig retains valid integer/NumPy scalar
values rather than coercing every config number to Python float. Before any
identity test/runtime, extend the scalar-value wire to retain exact Python
int/float or native NumPy integer/floating scalar type/bytes. Keep booleans out
of numeric config fields. Python ints use the supported64-bit signed/unsigned
domain; NumPy scalar payloads remain bounded. No cast of actual kernel kwargs,
new finance validation, array copy or output/clock/retention change. Existing
Python-float request grammar remains unchanged; new scalar forms have distinct
tags. This prereview correction is not a failed account or a compatibility
claim from an unexecuted helper test.

## Collection Prelaunch Recovery

At11:06UTC the parent collection launcher referenced the nonexistent module
`carry167_full_archive`; it stopped at import before entry creation, child
startup or any test/account. Preserve that prelaunch FAIL and charge it in the
90s preparation booking. The narrow successor imports the existing allocation
helper from `legacy167_target_public_lane`, as Carry's own current controller
does. No production/test/body/budget change or financial retry is involved.

Collection then stopped at362collected/one collection error: the new delegated
ledger test used pytest's reserved parametrize name `request`. Zero test bodies
ran;6.008913s/55,840,768Bpeak and the full entry/pins/log/receipt remain. The
source-only successor renames that fixture argument to `bound_request` without
changing values/assertions, then recollects. No financial/production fix, budget
reset or claim of362PASS. A failed apply_patch match made no file change.

## Collected Roster And Prospective Evidence Forecast

Collection successor PASS:1,356nodes, zero test-body/account executions,
11.116095s/105,160,704Bpeak. Prior failed collection remains charged: cumulative
107.125007s including90s preparation/delegate booking. Source pins unchanged.
The roster includes the497previously qualified nodes plus affected source/
lineage/legacy/financial-capture consumers and four new Numba suites. Because
`work_capture` changed, run this shared-process matrix once for hook/lifetime
regression, not add repeated historical nodes to unique coverage.

Before execution, forecast1,356nodes at16KiB/node plus2MiB manifests/JUnit/logs
on the17,182,720Bexisting proof. This fits48MiB, not24MiB. Under the completion
authority, prospectively raise only cumulative source-proof retention24->48MiB
and conservative additional source peak168->192MiB; keep the inclusive128MiB
worktree,16MiBscratch,512MiBRSS,600scommands,12:28hardstop and all Carry/public/
native output limits unchanged. Do not delete old proof to fit. Whole remaining
Carry retention/scratch plus5GiB reserve still precedes launch.

## Shared-Process Boundary Successor

Matrix01retained761PASS/one FAIL at the existing enabled legacy target double.
The outer cold import allowlist omitted `legacy_native_bridge`, which is a
stdlib/typed-contract consumer of an already-loaded native module, not a native
import or account executor. Read-only inspection confirms its missing-module
branch returns None and this fixture delegates only its authored literal.
The import guard correctly stopped it; no native/account/JIT ran. Preserve
23.756057s/114,020,352Bpeak, full FAIL/log/JUnit and the denial.

Successor adds only that exact cold helper to the allowlist. All production/test
pins remain identical, so reuse761successful call nodes and execute only the
failed/unexecuted595nodes. Do not count reused nodes as new execution or remove
the prior boundary FAIL. Same600scumulative/12:28deadline and output/resources;
all real native/Numba/financial/I/O denial guards stay enabled.

The595-node continuation PASS in31.874130s/124,628,992Bpeak;1,356current unique
nodes are qualified, not1,356plus761. Cumulative measured/booked162.755194s.
Before closeout add three bounded source-integration controls (normal return,
preparation failure, adaptation failure) using the real collector/source planner
and literal dispatcher. This closes the composition gap left by authored ledger
records. No existing production/test file changes; keep1,356node reuse through
exact pins and execute only the new file, then architecture/host custody.

Three integration nodes and architecture PASS. The closeout reporter then
stopped before writing its receipt because origin JSON's `outcomes` is an exact
integer, not a list. Preserve this source-only reporter FAIL and book30s for
its interrupted read/hash/host checks; zero deletion/account/native. Successor
uses that existing integer schema with explicit type validation. Do not rerun
any test/account or change a study packet; finish only host/custody reporting.
