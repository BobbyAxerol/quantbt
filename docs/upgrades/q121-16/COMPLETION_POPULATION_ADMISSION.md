# T66 - Original-Entity Completion Reporting

24 November 2026 UTC, opening07:50, hard stop09:50. This is new finite work
under the owner completion contract and auto-approved recommendations, not a
renewal of a closed lane. Q121-16.6 stays scoped complete. No CI/release.

## Defect And Contract

[Guide T66](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md)
requires canceled tasks with partial fills to remain in the completion
denominator. The saved C02 TWAP has original demand5, filled1 and an incomplete
deadline, but the official summary has no population reducer. This is a report
gap, not evidence that fills, cash or accounting are wrong.

Add keyword-only `summary(include_completion=False)`, exact bool. Default output
and engine behavior stay unchanged. Opt-in uses only retained canonical rows,
with schema `quantbt.execution_completion.v1`. Separate original entry-task,
package and package-parent populations; never pool these overlapping domains,
count child retries as new tasks, or sum quantities across units/instruments.
Every configured original entity stays in its population, regardless of
cancel/reject, partial/unfilled outcome or activation. Stable identity and
schema are required; duplicates/malformed facts fail closed.

Entry quantity completion uses actual filled/original target, not the number
of child orders or actor-known fills. Zero/unknown target is unavailable, not
zero completion. Entry completion does not imply protection/campaign closure.
Package quantity and lifecycle flags retain their native meanings, not debt
settlement finality. Parent original and accepted amended targets are reported
separately. Unknown metrics remain null with support counts. Empty known
populations and unavailable rosters are distinct; incomplete execution cannot
be presented as a certified full population. No inferred task roster from
generic order IDs, no success-only denominator and no second accounting ledger.

## Qualification And Invalidation

Implement a focused cold reducer and adversarial tests for partial/canceled,
unfilled, mixed units, retries, amendment, unknown/empty and output ownership.
Use saved actual C02 buffers/public report for the real partial example; do not
rerun its account or any optimizer. Compare default report with genuine source
preimages and old wheel. Native/Rust are unchanged; reuse exact native d8f8c07
with verified default Rust applicability. Only the new opt-in report is new.

After source/pure/architecture gates, run one offline core producer: wheel,
sdist and a wheel derived from that sdist. Verify source members/RECORD/privacy,
then fresh-stage both exact core wheels with the existing native wheel outside
checkout. Installed cold consumers call the official method on captured typed
buffers, explicitly not new financial executions. Verify origin/ownership and
equal wheel/sdist results. No main-environment installs or dependency downloads.
Old default-branch witnesses may be reused only with function/dependency
identity proof, not merely matching package version. Broader acceptance stays
open; no automatic promotion or all-profile PASS.

## Resources, Custody And Recovery

Lane `.maturin/q121-16-8/attempt-002/completion-population-01`; one worker/thread,
source/cold RSS512MiB, build/installed RSS2GiB, RAM available512MiB minimum.
Source commands600seconds combined including exploration; producer1800seconds
combined/900per command; installed consumers180seconds combined. Retained64MiB,
scratch512MiB plus outside targets192MiB, total forecast768MiB. Keep disk free
at least5GiB plus that whole forecast. Public JSON2MiB; saved financial/native
packet caps remain unchanged; no new account packets are authorized.

Capture genuine inherited preimages before edits. Preserve every FAIL and
charge recovery work; diagnose cold, register narrow successors before running
them, no blind retries. Keep owner plan hunk untouched. After writers close,
host-owner checks, exact inactive scratch/target cleanup and full inherited
protected-image reads before/after cleanup are required. Custody has a separate
360second cap, RSS512MiB and the same09:50 hard stop; forecast4.9GB/read.
Keep all distributions/offline dependencies. Commit verified scoped work only.
