# Financial Correction Attribution: Source And Cold Admission

22 November 2026 UTC, baseline `ed30a23`, existing Q121-16.7 EXM-04/05/06.
Follow the [completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[guide30.8](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#308-corrections-restatement-và-retained-knowledge)
and [phase plan](../../../upgrade/implement.md#q121-16-7).

## Counterexample And Contract

Reuse the complete saved A05 account; do not execute it again. Opening1,000,
two original fills, original gross20 and fees0.08. A later correction changes
the original entry price/fee; native postings reduce realized by4 and increase
fees by0.04. Final gross16, fees0.12, net15.88 and cash1,015.88 reconcile.
The existing outcome consumer rejects every correction, so this valid account
currently has no certified closed-outcome report.

Add a versioned, cold attribution profile for original flat-opening,
common-currency Linear fills and linked same-quantity PositionFill revisions.
Use exact native realized-count deltas, fee rows and target/replacement IDs;
never calculate PnL from price, requested quantity or a shadow account.
Normalize only the accumulated realized-count correction offset when projecting
the original physical fill boundaries. This is explicitly a derived count
projection, not a replacement native journal or a new fill. Attribute each
native correction delta and fee difference to its original episode; preserve
raw as-observed pages, current knowledge cutoff and actual opening/closing IDs.
Corrections add no fills. Multiple revisions use differences, not original plus
final fees twice. Price strings remain provenance, never PnL operands.

Every root/replacement, fee, cash and position posting must join exactly once;
validate scope, revisions, availability, continuity, units and terminal counts.
Contradictory facts are INVALID. Quantity-changing/void revisions, corrected
reversal fills, reserved/order/product/carry obligations and missing lifetime
authority stay UNAVAILABLE pending their required distinct authority. This
increment does not close broader correction/action coverage or waive it.

Expose the supported profile through the existing bound source, shared outcome
producer and official reporting reducer. Legacy uncorrected output, account,
native wheel, optimizer, estimator, sampler and Ridge remain unchanged.

## Finite Source And Cold Grant

Lane `.maturin/q121-16-7/attempt-001/financial-correction-source-01`.
Genuine existing-file preimages precede edits. One worker/thread, RSS512MiB,
commands<=180s each/600s source total, all work including custody<=1,800s,
wall60minutes from implementation-start. Scratch64MiB, retained48MiB plus
publication16MiB; keep RAM available512MiB, disk5GiB plus128MiB forecast and
10,000inodes. Account/native/build/optimizer/network/CI/release invocations0.

Before tests close writers, seal source/tests/harness and original A05/raw
dependencies. Run literal positive/negative revision/fee/identity/clock/cash/
continuity/ownership tests and affected static/order/funded/shared reporting
regressions in the no-native namespace. Cold-read saved A05, with full raw
hashes unchanged; label it cold projection, not a fresh live-owner proof.
Preserve all failures/costs; diagnose and register any successor before use.

Complete architecture, failure-inclusive work ledger, invalidation map and
two-pass host protected-hash/owner cleanup of exact ignored inactive scratch.
Retain source, private alphas/data, raw packets, artifacts, environments and
offline dependencies. Current public-owner/installed, wider corrections/actions,
R04/R05, remaining16.7 and final16.8 are not certified by source/cold PASS.
