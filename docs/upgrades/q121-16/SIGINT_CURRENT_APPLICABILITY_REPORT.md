# SIGINT: Selected Current Applicability

24 November 2026 UTC. Existing
[Q121-16.8](../../../upgrade/implement.md#q121-16-8), applying the
[Q121-03 detailed contract](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-03).
This supplements the [310-record review](FINAL_REQUIREMENT_REVIEW_REPORT.md).
[Machine decision](sigint_current_applicability_result.json).

## Main Decision

**R121-06 is satisfied within the registered public safe-callback contract.**
This reuses a real historical SIGINT execution plus inspected current-source
applicability. It is **not** a newly executed d8 signal/account control, a
whole-module unchanged claim or universal interruption/deadlock proof.

The old control sends SIGINT to its recorded live child at the committed
received-fill callback. It asserts the default signal handler, one committed
fill, only submitted command 10, no staged command 99, INCOMPLETE status and
NAV unavailable. Raw quote buckets are `[97000,2000,0,0,0,0,0]`; received base
counts remain `[100,0,0,0,0,0,0]`. Escaped snapshots remain unchanged. The child
is reaped within the declared ten-second join bound. These are observed old
assertions, not values invented from current source.

The separate original bounded reentry/cooperative-cancel controls exercise
both declared GIL policies. Their selected current borrow/detach/wait and
worker-lock applicability remains the previously recorded branch proof;
cooperative cancellation is not renamed literal SIGINT.

## What Was Actually Compared

| Layer | Current applicability proof |
| --- | --- |
| Authentic old inputs | Packet binding resolves to its exact command entry SHA. Selected old test/native/Python source pins equal authentic `c8ed92c` preimages; no later entry is substituted without comparison. |
| Native abort/release | Five selected methods across CarrySession, FinancialFeedbackOwner and NativeFeedbackSessionCore have identical method bytes. |
| Callback context | The complete FinancialOrderContext AST is unchanged. |
| Native financial output | After removing only exact named new output-only metadata blocks, complete original `result`, `adapt` and `attach_carry` method bodies match the executed old bodies. NAV/status/counter mutation negatives detect changes. |
| Python staging/abort | The complete callback while-loop AST matches after resolving the explicit no-work delegate wrapper and plain-callback dispatcher. New submissions, changed delegates and suppressed primary errors reject. |
| Outer cleanup | Successful partial capture marks result attempted, so added recovery does not request another result or account. The original exception is re-raised; the unchanged close delegate runs once. |

The ordinary V1 fixture does not request the new audited-request plan, recorded
algorithm policy or active work collector. New telemetry stores detached
observations; the excluded blocks do not write legacy financial fields.
The secondary partial-getter failure branch was not exercised by the original
successful capture: both versions' note-only behavior is checked separately,
and no new runtime claim for that failure branch is made here.

## Verification And Limits

Twelve distinct source-proof checks pass: seven legacy-field checks and five
callback-AST checks. The first negative fixture incorrectly inserted a write
before rather than inside a block; its FAIL is retained. Six unchanged PASS
nodes are reused, and only the corrected negative node was executed again.
No reducer/financial guard was weakened to pass it.

No SDK/native import, account, signal delivery, optimizer, model fit, build,
installation, network, CI or release occurred in this continuation. Current
source hashes remain bound to the qualified native/core inputs; the actual
financial execution stays labeled with its historical native identity.

This does not certify SIGINT during native advance, arbitrary Python callback
behavior, OS-kill/OOM survival, every optional capture/audit combination or
cross-platform timing. It neither renews the interrupted Carry custody grant
nor closes source-review cleanup, other requirement decisions or whole phases.
R05 stays INCONCLUSIVE with its separate accepted conditional local exception.
