# Reactive Ledger - Existing Source-Local Reuse Contract

The saved cold join matched all expected counts without running accounts:
38 dispatches, 41 submitted account slots, 69 logical tasks, six cache hits,
22 unstarted tasks, 1,244 callbacks and 1,181 native scalar metric visits.
It correctly left six cache relations unresolved under the first ledger.
That first reducer incorrectly required legacy financial execution-key fields
for the existing reactive `reused_tasks()` producer, which has never supplied
them. Do not mutate historical tasks or create retrospective keys.

Qualify the existing source-local contract separately: completed earlier
physical source task, exact role and bound generation IDs, explicit
`reuse_kind=reactive_precomputed_score`, matching candidate/fold/stage and no
conflicting legacy execution-key fields. The original physical task must still
join an actual invocation; every original binding/owner/sidecar check remains.
This certifies captured reuse lineage, not economic cache equivalence beyond
the separately qualified producer. Aliases remain distinct from cache hits.

Also add a reason when an account's physical prefix is incomplete, rather than
allowing `source_coverage_complete` while its unit is incomplete. Add adversarial
tests for that state, source-local reuse mismatches and numeric overflow. Keep
all first PASS and unresolved cold output. Preserve source preimages; requalify
the new ledger suite after source changes, reuse unaffected legacy regressions,
then write a new cold result without overwriting the old result. No native,
account, optimizer, build, performance or default/economic change. Same resource
caps, cumulative cost and 03:52 UTC hard stop, no reset.

Final owner-outcome review also separates an account's native terminal status
from its enclosing delegate status. A failed batch participant remains FAILED
when the batch returns normally; a completed account followed by an adaptation
failure remains COMPLETE with `dispatch_outcome=FAILED`. This changes only cold
reporting of saved facts; add both regressions before the final source seal.
