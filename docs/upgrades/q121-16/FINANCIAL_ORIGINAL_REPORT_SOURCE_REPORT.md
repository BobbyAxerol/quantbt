# Original Financial Reports: Source Qualification

22 November 2026 UTC; Q121-16.7/R04, baseline `4a0432c`.
**455 current source tests, source comparison and architecture PASS.**
Final custody is required by `financial_original_report_source_result.json`.
This is not actual-public, installed-core, whole-R04 or release qualification.
[Admission](FINANCIAL_ORIGINAL_REPORT_SOURCE_ADMISSION.md) /
[scope lock](COMPLETION_SCOPE_RECONCILIATION.md) /
[usage](../../actual_work_telemetry.md#original-financial-result-reports).

## Gap And Change

The saved [original financial caller](FINANCIAL_METRIC_NATIVE_REPORT.md) has a
fourth report record without its original task context. That old receipt and
account are unchanged. No old account was replayed or report rewritten.

The existing capture-local weak registry now also recognizes original
`FinancialWfoResultV1` objects. It binds the original completed native bridge,
request and financial window/task. A later report restores metric context only;
it does not reopen a task, read another native snapshot or execute finance.
Validation uses the indexed original invocation, not the latest account or a
linear scan through previous accounts. The existing reactive origin remains
distinct and retains its validator.

The financial window must be complete before a report, but its owning outer
task may still be active. Post-task reads require the completed original task.
Wrong/failed/incomplete source custody and conflicting active tasks reject.
Unregistered, copied and foreign-capture reports cannot borrow nested/last
account context. Metric-only calls without financial custody retain their
ordinary source observations, without acquiring a native attribution claim.

The metadata-only public WFO attachment moves the association to its replacement
wrapper only when native/history/score identities are unchanged. Capacity-one
transfer does not need a second registry slot. Ordinary copy/deepcopy/pickle
does not transfer rights. Registry references to results and captures are weak.
The frozen/slotted result adds weak-reference support on supported Python3.11+;
its four dataclass fields and report signature remain unchanged.

## Current Proof

| Current source shard | Distinct PASS |
|---|---:|
|Financial original-result provenance and original measurement boundaries |161 |
|Reactive report/source/ledger compatibility |103 |
|Financial metric/capture/ledger and WFO lineage regressions |191 |
|**Total on final source seal** |**455** |

Tests cover all six physical task roles, exact post-window/post-task identity,
literal report return/exception behavior, indexed lookup, nesting/context reset,
weak release, copies, capacity and metadata attachment. They use real Python
recorders and explicit source doubles, not native accounts. The two existing
mock wrapper delegations are authenticated and separately recorded; zero native
financial execution is inferred from neither their names nor their call count.

An independent comparison of genuine previous/current source finds identical
full-report body, score dataclass fields, original measurement delegate and
user-callback permission body. This is AST/source equality, not a new native
accounting or runtime speedup certificate. Architecture passes without threshold
changes. Native Rust and its qualified artifact are unchanged by this patch.

## Failure And Work Ledger

The original new-test invocation retained140 PASS/1 FAIL: the structural test
walked a FunctionDef including its decorator while intending to inventory only
body calls. S1 narrows that inventory to the body, preserving the exact expected
calls and production code. The later financial shard retained53 PASS/1 FAIL
when a shared guard rejected an existing Python-only compiled wrapper test.

S2 reuses the previously qualified exact mock-wrapper guard without changing
it or any production/test code. It authenticates source code, namespace, package
and pinned test-lambda origin; other native/account/network/JIT guards remain.
Exactly two Python mock delegations pass. All three shards were requalified on
the final harness seal. **457 historical PASS executions overlap these455
current nodes and are not additional cases.** Both original failed receipts,
source preimages, blocked-call record, JUnit and costs remain.

Guarded commands through architecture total229.077214seconds, including failures
and repeated qualification. Maximum sampled owned RSS121,454,592bytes; sampled
scratch peak200,704bytes. Preparation/delegated metadata allowance, publisher
checks and final host custody are charged separately. These are qualification
costs, not financial-engine latency or a throughput result.

## Invalidation And Remaining Work

No account, optimizer, model fit, native import/JIT/build, benchmark, download,
CI or release ran. Account arithmetic, requests, execution/settlement clocks,
fees/funding, objectives, sampler, Ridge and numerical reports are unchanged.
Current installed-core proof must include these two changed Python modules;
the unchanged native source does not justify another native build.

An affected finite public WFO caller still needs its own admission and full
save-first accounting/provenance checks. Do not rerun an old optimizer/study or
call the old fourth record retrospectively bound. Independent required-metric
population, whole-work/dependency/performance and final16.8 gates remain distinct.

Final exit requires exact host PID/FD/maps checks and two inherited protected
hash passes, then only the registered ignored inactive test scratch is removed.
Preserve all source, artifacts, accounts, failures, private data/alphas,
environments and offline dependencies; the terminal receipt records actual
bytes/inodes and disk delta, not apparent directory-size savings.
