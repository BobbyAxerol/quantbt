# Funded Trace Population: Source Repair Admission

22 November 2026 UTC. Existing Q121-16.7 EXM-04/05/06, under the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md) and
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).
This is a diagnosed correctness successor, not a new research phase, account
retry, release grant or acceptance of reduced coverage.

## Retained Counterexample

The registered public H06 account completed once on native842aa2c9. Cash and
positions reconcile: opening20,000; gross-15, fee0.06, paid funding-0.30,
terminal19,984.64. Its complete saved buffer contains two funding trace rows,
but `carry_visited=18`: native order dispatch increments the same total counter
without adding carry trace rows. Current Python `_chronology()` incorrectly
requires `len(carry_trace)==9*carry_visited`. The public funded report correctly
fails closed as UNAVAILABLE, reason `complete native nine-column carry
chronology is not retained`. This is an actual reporting compatibility defect,
not an accounting discrepancy or permission to infer a missing value as zero.

Original account/output/report/failure and diagnostic are retained under
`.maturin/q121-16-7/attempt-001/financial-funded-public-controls-01/public/H06`.
Six financial invocations have been consumed; H07/H08 have not run. H03 was
cold-recovered without replay. The eight-control lane is INCOMPLETE; its142
source tests do not certify this newly discovered native mixed-event case.
Its original deadline and caps are not reset by this successor.

## Narrow Contract

1. Keep legacy `carry_visited` as total successful carry/order dispatch work.
2. Add a readonly versioned native `carry_trace_rows_v1` count, sampled from the
   retained native carry report before flattening/export. It counts trace rows,
   not all dispatches, fills, trades or samples. No Python length-derived grant.
3. Advertise the additive output capability `financial_carry_trace_rows_v1`.
   Existing request/account semantics, API0.4/ABI0.5 and candidate versions stay.
4. Python funded normalization uses the exact native trace population when
   available; validate integer/nonnegative/bounded/count<=total dispatches and
   all nine-column/readonly/completeness checks. Missing new getter preserves
   the old strict path: static compatible old wheels work, mixed old outputs
   remain unavailable. Never silently infer complete trace from array length.
5. Native cash, fees, positions, event order, entitlement/payment authority,
   source binding, estimator and reporting population do not change. No new
   ledger, account, shadow funding calculation or unregistered financial replay.

## First Grant: Source Only

Lane `.maturin/q121-16-7/attempt-001/financial-funded-trace-count-source-01`.
Capture genuine preimages of every existing edited file and full source pins
before edits. One worker/thread, source RSS512MiB, commands<=120s each and600s
total, wall60minutes from implementation, scratch64MiB/retained40MiB, available
RAM512MiB, disk>=5GiB plus104MiB forecast, inodes>=10,000. Include failures and
all diagnostic costs, keep old control lane and its exact wheel untouched.

Retention amendment before custody:1989per-node progress records and original
logs occupy about28.5MiB; two full-hash receipts and the lossless final custody
pin/delta manifests need additional headroom. Raise only retained32->40MiB
under the continuing auto-approved in-scope resource recommendation. No new
account, case, method, output/RSS cap or deadline; do not delete evidence.

Author Rust tests for total18/trace2, zero/default and independent exported
count/buffer parity. Source tests reproduce old mixed-count rejection, admit
explicit exact new count, reject bool/negative/over-total/missing/truncated or
mutable buffers and changed owners. Requalify affected funded/static/order and
shared reporting roots, plus architecture and document links. No native import,
compile/build, financial session, optimizer, network or CI/release in this grant.

Rust execution/exact wheel and actual successor controls need separate written
admission after source gates, covered prospectively by the owner's continuing
in-scope auto-approval. Do not call authored Rust tests executed or fabricate
the new native counter on H06's old saved packet. Preserve the original
UNAVAILABLE report; any cold/new report must have its own source/artifact scope.
Account replacement is not admitted by this source-only grant.

## Exit And Remaining Work

Exit requires current source tests/negative tests/architecture, failure-inclusive
work ledger, source invalidation map and host protected-hash/ownership cleanup.
Retain all original failures and current six accounts; do not delete evidence
to make the eight-control lane complete. Source PASS is not current native or
whole-phase PASS. Complete native qualification and the original missing
public funded coverage, then R04/R05/remaining16.7 and final16.8. No CI/release.
