# Reactive Calendar Actual Process And Public WFO Admission

20 November 2026 UTC, baseline `bb3053c`, continuing
[Q121-16.7](../../../upgrade/implement.md#q121-16-7) under the owner's
[completion authority](COMPLETION_EXECUTION_CONTRACT.md) and
[detailed guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).
Previous goal turn is PROGRESS: calendar source integration/tests/custody
committed, actual IPC/public WFO still unqualified. This admission does not
reopen old optimizers or repeat the mature-meta studies merely to add counters.

## Scope And Fixed Work

Use the existing public synthetic Phase76 fixture: 180 UTC daily observations
from 2024-01-01, rolling 45D/monthly, four Mode1/4 folds; Mode5 has its existing
one full-sample fold. Capital 20,000, leverage3/MM0.005, fee0.0004, slippage1bps,
funding on, reset-flat, seed17, two IS subperiods. Keep exact strategy behavior,
accounting, selection/defaults and all native output fields. These are changed
calendar-transport qualification controls, not new economic research or tuning.

| Case | Original Route | Expected Dispatches / Account Slots |
| --- | --- | ---: |
| m4-scalar | Public fixed direction+1, IS/shards and selected cold replay | 16 /16 |
| m1-process | Public fixed direction+1, IS/selection OOS/cold replay | 12 /12 |
| m5-batch-local | Public fixed matrix[-1,+1], failed short wake/valid peer | 4 /7 |
| metric-local | Existing original-result boundary, first fold IS then observer forward | 2 /2 |
| metric-process | Same two original-result calls through actual child IPC | 2 /2 |
| error-scalar | Public registered callback error after third committed bar | 1 /1 |
| error-process | Same registered error via actual worker | 1 /1 |

Total seven case invocations, **38 original native dispatches/41 submitted account
slots**, zero optimizer proposals/fits/builds. Process IPC is not another account.
Three normal endpoint calls plus two failing endpoint calls and four metric
boundary calls; direct boundary controls are not full mature-meta proof.
The direct boundary caller declares candidate-IS/observer-forward task scopes
and absolute windows before dispatch, rather than retrofitting task identity.
Expected windows/roles/statuses are fixed before execution. The first scalar
control is the measured pilot for admitting the remaining queue.

Capture physical/reducer/calendar and source plan/lineage on the original pass;
full native/public/error output precedes assertions/rendering. Save every
dispatch debit and terminal outcome durably, including local candidate failure.
Use native `c02dc97b...` wheel from terminal-score-calendar-native-01 with fresh
staging, RECORD/output seal/origin/handshake and zero-account ingress first.
No runtime use of historical source receipts as current artifact proof.

## Oracles And Reuse

Independently join original source invocation/task/route, child epoch/PID and
all three native receipts. Match actual reducer visits to declared absolute
windows, never daily samples/request length inferred as measurements. Complete
failed prefixes stay incomplete; scalar-disabled cold audit is NOT_APPLICABLE,
not zero. Batch shared callback work cannot be double-counted as candidate work.
Expected task windows and all attempted original returns/errors must reconcile;
current typed views still do not automatically become the complete six-counter
ledger or measure external Python metric reduction.

Read saved financial references only where source/contract identity permits;
otherwise use independent signed-fill/cash/fee/funding/mark/IM/MM arithmetic.
No capture-off account rerun merely for metadata. Retain V1 null/false summaries,
old FAILs and the missing-first-public mature-study disposition. Metrics counts
and current route proof do not retrospectively repair lost evidence or prove
every study's performance/causality. Test pure/cold positive and adversarial
oracles before native. One disjoint source worker may author that oracle without
production edits, native import, test/runtime or file access outside its roster.

## Limits And Exit

New lane `.maturin/q121-16-7/attempt-001/reactive-calendar-wfo-actual-01`;
hard stop 04:00 UTC, <=1,800 command seconds including180 publication reserve,
<=120 seconds per control/command. One financial/numeric thread, native RSS2GiB,
source RSS512MiB, scratch256MiB, retained96MiB, RAM available512MiB and disk
5GiB plus remaining peak. Native packet caps256arrays/256KiBheader/4MiB;
financial JSON256KiB/public2MiB; complete capture/overflow retained, no truncation.
The complete source/plan/lineage/three-view custody bundle is a public audit
snapshot with a separate2MiB local pickle cap; it is not a scalar financial JSON.
Prospective whole-queue forecast after first case, not a speedup claim.

Source analysis<=16MiB main plus2MiB oracle worker, excluding hash streaming.
Parent custody is reactive-calendar-wfo-source-01/publication/final-protected-delta.json.
Preserve exact document/source preimages; freeze writers before seal. Stop a
new failure, cold-diagnose and register only the narrow in-scope successor;
do not retry a completed account or unknown financial failure. Two host hash
passes and exact inactive staging/test scratch cleanup before local commit.
No network/build/private alpha, CI/push/release, default or economics change.
Expected-leaf/external-metric/whole-study reconciliation, R05/R06/R07 and16.8
remain required after these actual calendar controls.

## Batch Cold Successor
The scalar pilot and Mode1/process passed first pass. Batch Mode5 retained a
complete successful public result/four dispatches/seven account slots but its
post-return oracle failed. Exact packets and Rust source show batch always
calls `finish_run_output()` for a local failed participant: reducer population
is FINALIZED (one bar-return sample), while execution stays FAILED and calendar
stays PREFIX/incomplete. The original oracle incorrectly coupled these states.
Correct only cold oracle/fixture expectations, add negative tests and re-audit
the existing batch packet under no-native/no-finance guards. Preserve the FAIL,
all original outputs and costs; no batch account rerun or data/engine change.

Seal successor source and verify retained exact staging before new zero-account
surface/ingress. Keep old runtime config; create versioned successor config for
the changed harness source. Continue only the four unused case invocations
(six native dispatches) after all gates PASS. Same38/41 ceiling, budgets and
04:00UTC deadline; no build, optimizer, fit or retry of completed work.

The cold successor retained a second oracle FAIL, zero finance/native imports:
the full-sample selected cold window uses `run`, not `run_window`, by the exact
`native_event.py` full-grid branch. Qualify `run` only for that registered
cold[0,180) request; keep `run_window` elsewhere and add negative method tests.
Preserve both FAILs, cold receipts and packet hashes; cold-audit the same data
under successor s02, then perform the still-unused zero-account refresh/surface
and remaining cases. This is not a new account or reset of any ceiling.

All38dispatches/41slots and seven individual calendar audits are now saved. The
combined cold command stopped at the harness RNG comparator: `codec.equal`
already encodes raw values, so pre-encoding them incorrectly rejects codec
marker keys. Fix that one comparison, add positive/mutated RNG tests, verify
retained staging and versioned source config, then cold-audit originals only.
Also qualify publisher identity as (case,PID-ordinal), matching original packet
paths; PIDs/ordinals may repeat across separate command lifetimes. Add a test
before publication, do not rewrite journal/packets. Preserve the third FAIL and
all costs; zero new financial calls, same caps/deadline.

Publication tests then caught one missed tuple-key lookup after the scoped
identity correction. Fix only that lookup, keep the failed publication test
and costs, then run the ten publication controls. No runtime/finance rerun;
all seven original cases and cold accounting remain retained.
