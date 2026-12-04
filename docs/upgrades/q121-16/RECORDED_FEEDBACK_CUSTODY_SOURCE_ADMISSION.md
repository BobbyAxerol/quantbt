# Recorded Feedback Error Custody: Source Admission

21 November 2026, baseline `2827e8b`. Approved P2/P3/16.7 continuation under
the [completion contract](COMPLETION_EXECUTION_CONTRACT.md) and
[execution plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3).
Read guide [13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[40](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-40),
[41](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-41),
[42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-42),
ownership ADRs and cleanup runbook. Previous goal turn PROGRESS: twelve public
controls and local commit2827e8b; scope is not reduced to those controls.

## Confirmed Source Boundary And Recommendation

Native recorded-policy IOC/post-only preflight correctly rejects before staging
and marks the existing owner failed, but its plain ValueError has no partial
financial snapshot. Python `_feedback_execution` closes the owner after its
outer except; optional work recovery reads only counters. Thus an available
committed financial prefix is lost to the caller. Independent read-only review
confirms feedback_financial.rs:94--114, financial_order_adapter.py:92--105 and
financial_work_capture.py:258. This is custody, not an incorrect rejection or
permission to support IOC/post-only on a recorded-fact route.

First retain genuine source/doc images and reproduce via the exact adapter
method with an isolated fake native owner, zero real accounts/native imports.
Only after that named RED, patch the existing Python error boundary to obtain
an available detached result once before close when no native partial already
exists. Preserve original exception identity, existing native partials and
notes on secondary failure; never retry a failed result getter. Keep an already
obtained result if close itself raises. Do not resume, cancel, rerun, mutate
account/fills or manufacture a NAV. Incomplete native results may have NAV=null;
their actual wallets/postings must remain available, not re-marked to success.

No change to successful command/actor/economic paths, native predicates,
funds/margin checks, fee/funding, sampler/Ridge, schema/version or defaults.
Rust/wheel bytes remain unchanged; current core source/installed qualification
is invalidated on this Python exception path and must be joined in16.8. The
previous twelve public accounts remain historical, not rerun or retagged as
executions of this patch.

## Source Witnesses And Later Runtime

Source method controls: submit/advance preflight partial recovery with/without
work capture; preattached owner preservation; callback buffered-command discard;
result getter failure not retried; unavailable secondary snapshot keeps original
failure and note; close failure carries the completed raw owner; construction
failure has no invented owner. Focused existing work/callback/custody regressions
and architecture. Failures remain, not rewritten as PASS.

Then separately admit actual recorded partial-TP/cancel races, late-parent
quota growth, stop-limit triggered-without-fact, terminal cancel knowledge,
no-op callback route, intentional post-fill callback failure, disallowed callback
commands, missing/mismatched financial facts. Planned maximum fourteen actual
requests, exact existing91e5aa78wheel; no optimizer/build or replay of completed
accounts. Expected traces, output/error custody and fresh staging are locked in
their runtime admission before execution. Source tests are not that certificate.
Attached venue bindings, Close-All, async action closure, R04/R05/performance
and16.8 remain mandatory. Correct stale shared bracket documentation about the
now-explicit V2guard, preserving schema1's rejection.

## Source Budget And Cleanup

New hard stop21November20:15UTC, source commands<=600seconds plus120metadata /
360host custody within1,200seconds all-cost; per command180seconds. One worker /
numeric thread, RSS512MiB, scratch64MiB, retained48MiB+8MiBpublication, RAMavailable
>=512MiB, disk>=5GiB+120MiBwholepeak, inodes>=10,000. Opening filesystem11.78GB
free/5.84millionfree inodes. This is no timing/speedup evidence.

Only disposable inventory: new `recorded-feedback-custody-source-01/scratch`.
Preserve source, exact artifact/scientific outputs/private alphas/data/env/offline
dependencies and all RED/FAIL/UNKNOWN. Two host PID/FD/maps and inherited hash
passes, genuine source transitions, exact inactive cleanup and local commit.
No native import/session/account/JIT/optimizer/build/HTTP/CI/push/release.

## Source Harness Continuation

Both named source REDs reproduced missing partial attributes before patch.
After patch13new custody nodes and13existing nodes PASS, then source guard
correctly stopped an extracted `run_financial_replay` method using an explicit
Python native stub. Retain26PASS/1FAIL and all costs. The successor admits only
the pinned fixture's isolated namespace/no production __file__, exact lambda
closure and SimpleNamespace module with a Python-only dispatch function from
that same fixture. Real production globals/native callable/providers remain
blocked, verified by three negative witnesses; real native imports stay denied.
No native method is invoked or substituted in package source. Record stub calls
separately from actual financial executions. Reuse unchanged26node evidence;
run37unfinished nodes plus those three guard negatives under the same grant.

That continuation's40nodes PASS. Review then found the profile imported the
entry module to find its parent guard, creating a second blocked-call registry.
Bind the original guard callable before profiling instead; add a delegation
golden. No runtime/financial method changes. For instrumentation qualification,
run all67source/cold nodes fresh (63original plus4guard witnesses), not sum the
earlier26+40as fresh evidence. Preserve all previous PASS/FAIL and costs; same
deadline/resources and still zero native/account/build/optimizer executions.

First host closure completed the initial custody scan/archive, then stopped
before deletion because the inherited inventory formatter requested WHEEL.
Provide the already-retained91e5aa78label as metadata only, not a new artifact
qualification. Keep original failure/archive; create a separately named successor
archive and recheck source/publication gates. Charge the failed host attempt at
its360second SIGALRM upper limit (duration was not measured), in addition to
all old command costs and a new<=360second closure, within the same1,200second
all-cost ceiling/deadline. No source suite/account/build rerun or core change.
