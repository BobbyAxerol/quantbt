# Reactive WFO: Shared Source Capture And Leaf Wiring

18 November 2026 UTC, baseline `3e65ebc`. Existing Q121-16.7 completion work,
not a new methodology/phase or a renewal of an expired runtime grant.
[Completion authority](COMPLETION_EXECUTION_CONTRACT.md),
[phase](../../../upgrade/implement.md#q121-16-7),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan),
[execution ownership](../../architecture/execution-plan.md),
[strategy boundary](../../adr/ADR-RP-002-strategy-engine-boundary.md),
[causality](../../adr/ADR-RP-005-wfo-optimizer-schedules.md),
[cleanup](../../BUILD_TEST_CLEANUP.md).

## Findings And Required Work

Existing reactive scalar/process/original-metric owners can export detached
physical-work snapshots, but public WFO marker dispatch does not request them
or join them to the shared capture. The reactive selector overrides the generic
logical batch planner. A forked worker can inherit PID-bound capture context;
using that ambient capture in its child is not a valid parent-owned lineage.

Add a default-off `reactive` option to `capture_actual_work`, requiring lineage.
Use the existing immutable work bindings/physical snapshots and a focused
collector. Reserve invocation/task identities before original delegation;
harvest the original owner in `finally` before another invocation/reset. Preserve
preparation/native/adapter/capture errors independently, once-only dispatch,
original exceptions and detached immutable records. Unknown work stays unknown.

Wire scalar WFO, process transport and the original-result meta boundary to
this collector; use existing planner/task/source-span APIs for score roles and
observer calls. Source generation records count evaluation-dispatch attempts,
not strategy instances, bars, successful accounts or user wake callbacks.
Request identity binds original task/params, prepared market identity, economics,
measurement/retention and cutoff contract; transport PID is separate. Identity
hashes are not features or automatic causal certification.

Clear only inherited QuantBT telemetry ContextVars at the fork child entry,
not account/RNG/model state or any user's ContextVar. Parent state remains
intact. Disabled paths must remain lazy, with no new native probe/serialization.
Do not modify order/fill/accounting, search, seed, objective, Ridge or defaults.

Keep shared batch callbacks unallocated to participants. Precomputed/batched
roles and selected cold OOS must not disappear from the eventual whole-study
roster: explicitly mark any unjoined branch and complete its integration before
claiming whole-WFO coverage. This source tranche does not certify six-counter
completeness, convert online observations into scored bars, or replace actual
public-route qualification. Remaining integration/actual controls are still
required, not accepted exclusions from the overall completion objective.

## Scope, Tests And Budget

Source/cold only: zero native imports/accounts, optimizer, learner fits, builds,
network, timing samples, CI or release. Pure doubles exercise exact record
schema/identity, generation/task/owner checks, scalar/process envelopes, wrong
binding/stale epoch/duplicate dispatch, overflow before delegation, failed
preparation, callback/adapter/capture failure, cancellation, detached output,
close/release, inherited context reset and disabled default parity. Tests must
say they are doubles; they are not native accounting/transport certificates.
Run affected capture/lineage/reactive suites plus architecture and documentation
links. Preserve old financial/default close-order behavior in source witnesses.
Source suites may load current `quantbt`/`core`/`optimization` namespaces without
running the eager root facade; declare exact paths and proper `ModuleSpec`
metadata. This is method/source qualification, not an installed import proof.
Update the existing `docs/actual_work_telemetry.md` with the additive option and
scoped limits, preserving its exact preimage before editing.

Two disjoint source writers: collector/its own tests, and main-owned capture/
WFO/fork wiring/integration tests/docs. Stop both before source seal. Save exact
current source and mutable-document preimages before edits; protect the owner's
unrelated plan hunk. Cleanup's parent is the preceding lane's
`post-format-protected-delta.json`, not an older pre-format digest.

Fresh source package, hard stop 13:00 UTC today, source commands at most 600
seconds plus 180-second planning/final allowance, at most 120 seconds/command;
one test worker/numeric thread and RSS at most 512 MiB. Retained at most 16 MiB,
scratch at most 16 MiB and combined at most 24 MiB; reserve 5 GiB plus remaining
combined peak and 8 MiB Git/publication forecast, RAM available at least 512 MiB.
No environment/native staging. Disposable inventory is only
`.maturin/q121-16-7/attempt-001/reactive-wfo-source-01/scratch`.
Bound original source/metadata inspection at 32 MiB; full streaming protected
SHA readback is separate at most 32 GiB/pass/two passes, no price-body decoding.
Every failure/output/debit is retained before a documented narrow successor.

## Exit

Current source tests and compatibility/disabled/error/ownership gates PASS;
all changed dependencies recorded, exact scratch host-cleaned, report/plan/
current status reconciled and local commit. Native/public-WFO runtime, scoring
unit qualification, any remaining batch/cold-OOS lineage and final16.8 stay
explicitly open until their required proofs actually exist. No scope waiver.
