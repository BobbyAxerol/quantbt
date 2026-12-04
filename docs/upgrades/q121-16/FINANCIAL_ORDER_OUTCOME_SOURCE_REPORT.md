# Order Financial Outcomes: Source Qualification

22 November 2026 UTC, baseline `9f32dae`, Q121-16.7 EXM-04/05.
[Admission](FINANCIAL_ORDER_OUTCOME_SOURCE_ADMISSION.md),
[index](financial_order_outcome_source_result.json),
[shared report foundation](FINANCIAL_OUTCOME_REPORT_SOURCE_REPORT.md).

**Scope: source/cold qualification, not current public/native execution.** No
account, optimizer, native import, JIT or build ran in this increment. Public /
installed acceptance remains OPEN and must use a separate combined admission.

## Implemented Contract

The existing financial source and shared report now support original order-
produced Linear fills with fully reconciled Reserve/Release bookkeeping, one
physical account/native currency and flat opening inventory. Initial/terminal
reservation obligations must be discharged; partial reductions and residual
positions still remain open observations. Existing static behavior and source
dataclass fields/transport stay unchanged. Order profile metadata must agree
with the complete native configured execution snapshot.

Position postings join financial operations by actual identity, not by row zip.
Signed fees/rebates are assigned once. Available and Reserved journals each
retain exact before/after continuity; every operation and the terminal state
reconcile `delta(Available + Reserved) = realized delta - signed fees`.
Reserve/Release is a transfer, not PnL. Recorded zero-posting Release is legal.
Unsupported consumption/remainder tuples remain unavailable instead of silently
discarding resources. No account-admission, risk or matching engine is added.

Explicit `(order_id, report_id)` links retain null nonfinancial links and their
original financial root IDs. Root IDs are not source-event IDs or arithmetic
derived from task/correlation IDs. Native generation is a batch counter: the
complete original history bounds it, but it need not equal operation count.
Receipt metadata does not define actor knowledge; future received times are
preserved without advancing the client. Native ingress still rejects receipt
before availability. Carry/global frontiers cover committed availability and
dispatch, while actor instants cannot outrun the global clock, including
microsteps. The client may legitimately lag. Known initial-risk
diagnostics are retained without turning them into costs.

The existing exact-count episode projector handles partial exits/reversals and
rational fee splits. It feeds the same `RecordedOutcome`, Reporting V1 and
completed-outcome reducer as static results. No price-based PnL reconstruction,
shadow ledger, separate statistics or action-completion inference is used.

## Current Tests

| Root | PASS | Scope |
|---|---:|---|
| Order financial projection | 110 | Literal full/partial/reversal/loss/rebate, interleaved instruments, reservation transfers/consumption, batch counters, clocks and negative joins |
| Order report integration | 29 | Profile routing, shared reducer, JSON/statuses, two-pass identity, immutable transport and unsupported obligations |
| Existing static projection | 192 | First-profile regression |
| Existing financial report | 125 | Static report/identity/budget/error regression |
| Existing shared completed report | 39 | Shared status/consumer behavior |
| Existing execution binding | 320 | Before/after typed witness and mocked propagation |
| Existing audit feature roots | 507 | Strict feature/transport/getter behavior |
| **Total** | **1,322** | Source namespace and synthetic doubles, not financial accounts |

All current nodes, architecture and cold gates PASS. Counts overlap prior
qualifications and are not independent economic experiments. The two new roots
contain139cases. Independent read-only review identified missing cross-clock
consistency. The registered successor adds stale/microstep/client-lag tests and
source validation, and corrects the parent's earlier incomplete reading of the
native receive-time guard. The original1,314PASS, report/index/source preimages
and complete costs stay retained, not added to the current count. All seven
roots were requalified after the executed dependency changed. Review/resolution
receipts join final custody; source tests alone never replace runtime proof.

## Meaningful Literal Control

The integration fixture declares six original operations in two committed
batches: Reserve/Release/fill for entry, then Reserve/Release/fill for exit.
Two lots enter at100 and close at110; native-authored gross2,000counts,
fees3+5counts and quantum0.01 give gross20.00, signed fees0.08, net19.92,
one closed position episode and two fills. The two reservations each move10
counts out and back; neither is a loss, profit or an extra trade.

These are **authored source facts/getter doubles**, not new native accounts or
venue observations. Callback-mode metadata tests certify adapter dispatch only,
not actual callback execution or authentication. Core gross/fee/cash remains the
sole authority when the actual engine runs.

Cold readback preserves all12 original public-audit packets. Three old static
controls still normalize exactly: A02net19.92/one closed episode; A03net11.95
realized with two lots still open/no closed episode; A04net24.94/two closed
episodes. The other nine remain unavailable for profile/capture reasons. In
particular old A07/A08 contain carry-in positions and are **not** relabeled
positive order-lifetime controls. No execution witness is attached retroactively.

## Limits And Exit

Cash reconciliation is native Available+Reserved, not FX NAV or a return panel.
The admitted endpoint obligations are discharged, so the existing observed
opening/terminal Available baseline remains consistent. Unrecorded unrealized,
risk/return denominators, holding bars and independent slippage stay unavailable.
Slippage in actual fill prices is never charged twice. `closed_action` remains
unavailable without an economic obligation/completion roster, even if positions
are flat. No objective, sampler, Ridge, sizing, fee or default promotion changes.

Funding still needs a complete entitlement-clock join; corrections need native
per-fill restatement. Carry-in lifetime, other product costs, mixed currencies,
packages and unsupported reservation tuples retain explicit limits, not zero
outcomes. These wider requirements remain open where applicable.

Three genuine preimages/owner plan hunk and all parent FAILs/costs are retained.
The index requires publisher tests, two full inherited hash passes, two host
PID/FD/maps checks and exact ignored scratch cleanup before a local commit.
Final observed resource/work counts live in that immutable exit receipt. New
source600seconds/RSS512MiB, scratch64MiB, retained64+16MiB,5GiB reserve plus
forecast and12:00UTC stop remain; parent260.023seconds are not erased. No broad
cache/data/environment deletion. Current public/installed, wider authorities,
remaining16.7/16.8and release handoff remain OPEN. No CI/push/publication.
