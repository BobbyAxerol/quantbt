# Financial Feedback Error Custody: Source Qualification

21 November 2026, baseline `2827e8b`.
**SOURCE_QUALIFIED; ACTUAL_RECORDED_CALLBACK_CONTROLS_NOT_RUN.**
[Admission](RECORDED_FEEDBACK_CUSTODY_SOURCE_ADMISSION.md),
[machine evidence](recorded_feedback_custody_source_result.json).
This closes a reproduced source error-custody defect, not P2/16.7/16.8.

## Finding And Narrow Repair

Two independent exact-method source counterexamples reproduced that the
original exception lacked `quantbt_financial_partial`: a native submission
preflight rejection with an available failed-owner result, and owner-close
failure after the result had already been obtained. Both original RED receipts
remain FAIL_RETAINED with original source images. These fixtures use explicit
fake owners, not native accounts or financial arithmetic.

The existing financial order adapter now tracks whether result retrieval was
attempted and retains its returned object. A submission/advance error without
an existing partial gets one read-only failed-owner result before close.
Existing native partials and original exception identity are preserved. An
already-failed result getter is not retried; secondary capture errors add notes
without replacing the original failure. Close failure carries the already
obtained result, without a second getter or falsely returning success.

Successful dispatch, user callbacks and the original callback-error path keep
their result-read counts. No reservation/cancel/fill/replay is introduced by
recovery. Native incomplete results may retain NAV=null; the adapter does not
invent zero, revalue or complete them. A new result crossing on the previously
uncovered failed-submission path is observable work, not a hidden accounting
operation or a performance improvement.

Only `_feedback_execution` changes in package source. Other adapter functions /
classes and all Rust source remain unchanged. The shared bracket document now
correctly distinguishes schema1's old mix guard from the explicit capability-
gated V2original-fill variant; it does not claim corrections/base-fee support.
No version/capability/default, economics, model, sampler or public endpoint change.
Current core exception-path/installed proof must be joined in16.8; older
receipts keep their historical scopes. Existing91e5aa78native bytes are not
rebuilt or imported by this source lane.

## Verification

| Scope | Current result |
|---|---|
| New exact-method custody witnesses |13PASS |
| Existing work/raw/public-codec source regressions |50PASS |
| Source guard identity/delegation negatives |4PASS |
| Current distinct roster |67fresh PASS, no skips; old repeats not summed |
| Architecture |PASS, no raised threshold |
| Actual native/account/JIT/optimizer/build/network |0 |

The first combined green suite stopped26PASS/1FAIL because the no-execution
guard also rejected an exact extracted source method that bound an explicit
Python-only native stub. A narrowly authenticated stub allowance retains the
native-import guard and rejects real production globals/providers/callables.
Its40-node continuation passed. A later guard-delegation review removed a
second imported registry; all67current nodes were then run fresh. The final
guard records two registered stub method calls separately from zero actual
financial/native execution. Keep every intermediate receipt/cost and both REDs.

The source budget covers those attempts and host custody. Source/test files,
genuine ten preimages, all logs/rosters, exact existing artifacts and scientific
data remain. Final machine evidence records two host PID/FD/maps checks, two
inherited hash passes, exact ignored inactive synthetic scratch cleanup and
actual free-space change. No broad cache cleanup or account/study replay.
First host closure stopped before deletion on a missing inherited wheel-label
field; its failure/archive remain and360seconds upper-limit cost is charged,
not reported as a measured duration. Metadata-only successor does not rerun
source suites or accounts and keeps the same all-cost/deadline/resource caps.

## Still Required

Admit the planned fourteen actual partial-TP/cancel/late-parent/stop-limit and
callback/error controls on the exact retained native artifact. Verify original
exceptions, complete native partial packets, actual wallets/postings and no
staged rejected commands; incomplete NAV must stay null. No-op callback versus
static accounting compares equivalent semantics, not generated event IDs.
Those real route tests are not replaced by this source certificate.

Venue-attached/Close-All bindings, generic/financial/async closed-action
authority, R04/R05actual-work/performance and final16.8artifacts/installed/docs
remain mandatory. No CI, push, tag, release or default promotion.
