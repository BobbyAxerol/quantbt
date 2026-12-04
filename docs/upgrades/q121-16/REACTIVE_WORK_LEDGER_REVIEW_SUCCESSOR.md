# Reactive Ledger - Independent Adversarial Review

A read-only reviewer found three source-reconciliation gaps before exit:
missing owners of FAILED/CANCELLED physical tasks were not required, duplicate
invocations for one physical task were not blocked, and an existing source
span could be attached to a task with different generation IDs. No native or
account ran and no old evidence is invalidated financially. Retain earlier
qualification as historical, not final proof of the corrected reducer.

Require exactly one reserved original invocation per started physical task
(COMPLETE/FAILED/CANCELLED), including a zero-crossing reservation for a
preparation failure. Without a reservation keep unknown work unavailable;
do not infer zero from a failed strategy. Each reactive invocation must bind
its original strategy-evaluation source span and all participating tasks'
bound generation IDs. Reject duplicate ownership by a coverage reason while
retaining both observed prefixes, rather than silently deduplicating a retry.
These rules follow the existing once-only task dispatcher; no execution,
request identity, objective, RNG, cache policy or numerical mapping changes.

Add direct counterexamples for all three issues, keep source preimages, rerun
the affected new suite, then rejoin the same seven saved captures into a new
output directory. Reuse unchanged existing regressions and preserve all earlier
outputs and costs. Same source-only caps, cumulative 600-second commands and
03:52 UTC hard stop; no native/account/optimizer/build/benchmark/CI/release.
