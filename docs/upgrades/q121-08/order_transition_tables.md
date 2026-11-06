# Q121-08 Canonical Transition Registration

Status: **REGISTERED; INTEGRATION/TRANSITION TESTS NOT_RUN**. The existing arena
and indexes remain the storage substrate. These modeled rows do not redefine a
historical venue or silently alter the legacy leaves-based bar adapter.

| Current Lifecycle | Input | Result / Effects | Invalid Or Duplicate Policy |
|---|---|---|---|
| Created | Submit | Submitted; no actual inventory or accepted reserve | Same command/content idempotent; conflicting ID is structural error |
| Submitted | Arrival + admission pass | Accepted/working; reserve actual accepted demand; queue priority starts here | Unsupported combination/quantity/profile rejects explicitly |
| Submitted | Business rejection | Rejected with reason; no fill/reserve | Other independently submitted orders retain their outcomes |
| Working/partial | Actual eligible fill | Add incremental actual quantity/fees; remaining accepted demand decreases | No overfill/overclose; repeated cumulative observation adds zero |
| Working/partial | Client cancel request | Pending-cancel overlay; actual order still eligible; reserve retained | Retry is idempotent, not a second release |
| Pending cancel | Pre-effective fill | Commit fill and only reduce corresponding demand/reserve | Receive after cancel acknowledgement cannot erase an earlier actual fill |
| Pending cancel | Effective cancel | Canceled; release only remaining demand/resources | Terminal remainder and cumulative fills remain visible |
| Working/partial | Client amend request | Pending-amend overlay; accepted revision remains valid | Request is not acceptance |
| Pending amend | Effective valid total amendment | New accepted total; filled unchanged; leaves=total-filled | Total below filled rejects and keeps old valid revision |
| Pending amend | Effective invalid amendment | Old revision remains; explicit reason | No release/queue reset unless profile explicitly requires it |
| Working/partial | GTD effective deadline | Expired with actual filled and terminal unfilled retained | Boundary-first tie rule; source/cause order remains authoritative |
| Terminal | Duplicate execution report | No new financial or quantity effects | Identical logical ID/content only |
| Terminal | Authorized correction | New revision through financial correction authority; as-observed decisions retained | Conflicting unversioned content is not a duplicate |
| Any callback | Callback raises before submit | Discard staged, unsubmitted commands; keep committed facts; dirty strategy not retried | No rollback of earlier exchange fills |

Pending action, lifecycle and client knowledge are distinct dimensions. A client
projection receives authoritative facts at its declared frontier; it is not a
second position/cash book. Same-price size reduction retains priority; increase
or price change loses it. Self-trade prevention is modeled cancel-taker in the
same physical-account ownership scope, not hypothetical self-fills.

Numerical and budget registration is in
[ADR008](../../adr/ADR-Q121-008-order-acceptance-and-feedback.md). Public trace
guide39.2 must execute through an actual callback and matcher/account before this
table can be certified. An action enum or pure reducer alone is insufficient.
