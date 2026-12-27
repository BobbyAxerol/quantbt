# Q121-08 Order State And Quantity Contracts

Status: component evidence, not the final phase or release gate.
See [ADR008](../../adr/ADR-Q121-008-order-acceptance-and-feedback.md) and
[public candidate contract](public-order-contract.md).

## Lifecycle And Pending Command

Lifecycle and pending command are orthogonal. `CancelPending` and `AmendPending`
do not overwrite the still-working revision. New accepted total is not leaves.
The native reducer emits explicit rejection/disposition and economic ordinal;
same-ID same-content retry is idempotent, conflicting reuse is an error.

| Input / Prior State | Accepted Effect | Money / Information Effect |
| --- | --- | --- |
| Place / no accepted revision | Submit then accept or business reject | Only accepted demand may reserve resources; no fill is implied. |
| Cancel request / working | Preserve working demand while pending | No release until effective cancel, except actual fills in flight. |
| Cancel effective / partially filled | Terminalize unfilled remainder | Release remaining reserve; actual fills and fees survive. |
| Amend total8 / accepted10, actual3 | Accept total8, leaves5 | Re-reserve atomically; cannot reset filled3. |
| Amend total2 / actual3 | Reject amendment | Prior accepted revision and reserve remain. |
| IOC / partial eligible execution | Commit eligible actual lots, cancel remainder | Per-fill fee and terminal remainder remain separately visible. |
| FOK10 / only3 reducible or accessible | No fill commit | No liquidity depletion; terminal demand is not relabeled3. |
| GTD / boundary reached | Expire remaining demand | Boundary-first causal policy and explicit cause edges apply. |
| Partial parent / FIRST child | Activate after first actual fill | A requested/accepted parent is insufficient. |
| Partial parent / FULL child | Remain waiting | Must complete original accepted demand, not reduce-only clipped amount. |
| Cumulative1,2,3,3 / recorded source | Actual total3 | Financial detail binds each real delta; repeated total is not another fill. |
| Authorized terminal correction | Restate bound execution | Shared native financial journal; historical decisions stay immutable. |
| Fill executed10 / received12 | Physical account changes10 | Client known inventory remains unchanged before12. |
| Cancel ack26 / fill details30 | Terminal status may be known26 | Quantity fields masked until required detail prefix arrives. |
| Funding/income commit10 / received12 | Physical cash changes10 | Delivered account fact updates client projection only12; not a fake fill. |
| Raising callback | Discard unsubmitted staged commands | Stop dirty strategy; retain already committed financial facts. |

## Quantity And Resource Units

Original, accepted, filled, leaves, working, pending and terminal-unfilled demand
are distinct observations. Lots are contracts for position instruments and base
lots for spot. Quote demand uses native quote counts; it cannot be summed with
base lots. Gross actual lots, net received base and native currency reserves are
different quantities. Zero known inventory is not proof of zero venue inventory.

Trade-notional100 with1% quote fee spends101. A fee-inclusive100 budget with
0.01 base lots at10 buys9.90, spends99.99 and leaves0.01. Base-paid1% fees on
gross10 return net9.90 base. Third-currency fees require available native tokens.
Signed rebates post once but do not finance extra accepted demand in preview.
Per-fill fee minima/rounding mean split fees need not equal aggregate fees.

## Versioned Compatibility

Legacy bar commands retain leaves amendments and historical IOC terminal details.
The new native-currency profile uses total amendments and explicit remainder.
Overlap tests compare matching quantities, money and activation, not different
clock/fidelity conventions. Legacy static Rust audit rows use `order_report`;
reactive audit rows use `order_events`. A cold schema adaptation is not replay.

Working/quote-budget/nonlatest-cumulative recorded corrections are explicit
unsupported combinations until their reconciliation is separately qualified.
Advanced queue/depth, parent algorithms and atomic packages belong09/10/11;
independent FOKs are not an atomic spread.

## Evidence Binding

Native transition, budget, recorded-report and coupled session receipts are
listed in the [journal](work-journal.md). Public v1 golden trace checks27
BASE-seconds residual and30% primary completion; v2 account notifications pass
their actual candidate public controls. Fee-tier and working-definition execution
rows remain open. Test counts never substitute for an unsupported combination.

## Original Pre-Implementation Registration (Retained)

Historical status: REGISTERED; INTEGRATION/TRANSITION TESTS NOT_RUN at entry.
The existing arena and indexes remain the storage substrate. These modeled
rows do not redefine a historical venue or alter the legacy leaves adapter.

| Current Lifecycle | Input | Result / Effects | Invalid Or Duplicate Policy |
|---|---|---|---|
| Created | Submit | Submitted; no actual inventory or accepted reserve | Same command/content idempotent; conflicting ID is structural error |
| Submitted | Arrival + admission pass | Accepted/working; reserve actual accepted demand; queue priority starts here | Unsupported combination/quantity/profile rejects explicitly |
| Submitted | Business rejection | Rejected with reason; no fill/reserve | Other independently submitted orders retain their outcomes |
| Working/partial | Actual eligible fill | Add incremental actual quantity/fees; remaining accepted demand decreases | No overfill/overclose; repeated cumulative observation adds zero |
| Working/partial | Client cancel request | Pending-cancel overlay; actual order still eligible; reserve retained | Retry is idempotent, not a second release |
| Pending cancel | Pre-effective fill | Commit fill and only reduce corresponding demand/reserve | Receive after cancel acknowledgement cannot erase an earlier actual fill |
| Pending cancel | Expiry or completion wins before cancel takes effect | Keep the terminal outcome and acknowledge the outstanding cancel | No second release or change to the original execution identity |
| Pending amendment | Fill on the prior revision arrives late | Bind the fill to the command that established that revision | Absolute quantities still reflect the state at publication |
| Unknown target or duplicate placement | Same order ID exists by response time | Reject without borrowing the task or quantities of that order | Keep the request ID for correlation |
| Pending cancel | Effective cancel | Canceled; release only remaining demand/resources | Terminal remainder and cumulative fills remain visible |
| Working/partial | Client amend request | Pending-amend overlay; accepted revision remains valid | Request is not acceptance |
| Pending amend | Effective valid total amendment | New accepted total; filled unchanged; leaves=total-filled | Total below filled rejects and keeps old valid revision |
| Pending amend | Effective invalid amendment | Old revision remains; explicit reason | No release/queue reset unless profile explicitly requires it |
| Working/partial | GTD effective deadline | Expired with actual filled and terminal unfilled retained | Boundary-first tie rule; source/cause order remains authoritative |
| Terminal | Duplicate execution report | No new financial or quantity effects | Identical logical ID/content only |
| Terminal | Authorized correction | New revision through financial correction authority; as-observed decisions retained | Conflicting unversioned content is not a duplicate |
| Any callback | Callback raises before submit | Discard staged, unsubmitted commands; keep committed facts; dirty strategy not retried | No rollback of earlier exchange fills |

The registered same-price size reduction retains priority; increase or price
change loses it. Self-trade prevention is modeled cancel-taker in the same
physical-account ownership scope. The table's historical NOT_RUN label is not
the current certificate: source-bound receipt scope above controls current claims.
