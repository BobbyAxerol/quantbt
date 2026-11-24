# Original-Entity Completion Report

24 November 2026 UTC. T66 reporting gap repaired and qualified in the selected
native-currency profile. This is not whole-guide, performance or release PASS.
Q121-16.6 remains scoped complete;16.7/16.8/final handoff stay open.

## What Changed

`result.summary(include_completion=True)` now adds the versioned `completion_v1`
view. Default summary fields/values remain unchanged. The focused cold reducer
keeps canceled, partial, unfilled and not-yet-completed original entities in
their population. Child orders/retries are not extra tasks. Entry tasks,
packages and package parents have separate, potentially overlapping populations;
their denominators and unlike quantities must not be added together.

Quantity completion, original-target fill ratio, native package lifecycle and
valuation validity are separate facts. Parent amendments keep the original
target alongside the accepted target. Unknown targets remain null with support,
not dropped or scored zero; failed execution has no certified full-population
denominator. No task roster is inferred from generic order IDs. Accounting,
native/Rust execution, optimizer and hot paths are unchanged.

See the [public contract](../../contracts/package-execution.md#original-entity-completion),
[admission](COMPLETION_POPULATION_ADMISSION.md),
[result](completion_population_result.json) and
[effective register](effective_requirement_register_completion.json).

## Actual Saved Case

The original C02 TWAP account was not rerun. Its retained typed native buffers
and saved public summary are read cold through the official current method:

| Fact | Result |
|---|---:|
| Original task demand |5|
| Actually filled |1|
| Child orders |2|
| Original-task denominator |1, not2|
| Quantity-complete / incomplete / unknown |0 /1 /0|
| Original completion |20%|
| Quantity-completion rate |0%|
| Task outcome |DEADLINE_INCOMPLETE|
| Account NAV, unchanged |20,000|

The task remains incomplete despite the financially completed account run.
Entry lifecycle/campaign closure is unavailable, not fabricated from this ratio.
The default result equals the saved public report and the genuine pre-patch
method on the same saved facts. This is cold method proof on reconstructed
immutable buffers, not a newly executed native account or new economic result.

## Qualification

49 executed source nodes PASS, including population/unknown/duplicate/unit,
parent amendment/join, detached-output and default opt-in tests. Architecture
PASS; independent static review found no actionable issue. The exact default
summary body is unchanged after removing the new explicit opt-in guard/branch.
All old core Python members except that adapter are byte-identical; only the
new reducer is added. This is selected default-path reuse, not an unconditional
claim for every consumer of the new core.

One offline core producer built wheel/sdist and a wheel from that sdist. Both
wheels have identical verified members/metadata/RECORD and current source;
privacy/allowlist checks PASS. Core1.2.1 wheel SHA-256:
`9a8fb8afed21fad65d37c28da202cd3879bf941794fee300adaacd154222e28a`.
Native0.4.4 remains exact `d8f8c07...`; default Rust source applicability is
checked, with only the already-recorded test-only inclusion delta allowed.

Two fresh outside-checkout targets independently PASS origin/handshake and the
official cold completion/default comparison. No financial account, optimizer,
model fit, JIT, native build or download was needed. Three preparation/oracle
failures remain retained: an incomplete inherited preimage roster assumption,
an argv launch mistake before a child started, and a wrong final cold assertion.
Their narrow corrections changed no accounting or expected financial values.

## Coverage And Limits

Main adopts T66 only in this qualified scope:113selected literal profiles,
3accepted limitations,194records still requiring main adoption/disposition.
All310original IDs/734fields,96WPs and five original manifests remain intact.
These counts are evidence scopes, not bug counts or requests for194new runs.
The [manifest successor](completion_manifest_joins.json) retains old proofs and
adds the exact new report/artifact branch. R05 stays numerically INCONCLUSIVE;
observed/calibration and accepted activity/data boundaries do not change.

Host two-read protected custody, resource/work accounting and exact inactive
scratch/target cleanup are mandatory and indexed by the result's terminal path.
No CI, push, release, default promotion or full acceptance is authorized here.
