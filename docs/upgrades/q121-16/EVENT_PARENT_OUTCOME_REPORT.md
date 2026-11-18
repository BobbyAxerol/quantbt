# Late Parent Outcome Source Qualification

18November2026UTC;Q121-16.7/EXM-02,baseline`110a7fc`.
[Plan](../../../upgrade/implement.md#q121-16-7),
[contract/admission](EVENT_PARENT_OUTCOME_ADMISSION.md),
[execution clock](../../contracts/v1_1_execution_clock.md),
[machine evidence](event_parent_outcome_source_result.json).

## Disposition

**Scoped source qualification; compiled/native/installed qualification pending.**
This corrects demonstrated parent-activation behavior; it does not close16.7,
16.8, same-bar protection chronology, official trade metrics or release gates.
No completed optimizer/account was replayed for a receipt. No native import,
JIT, build, optimizer, network, private alpha, CI or release ran in this lane.

## Original Findings And Changes

Twenty-four original static/reactive Python accounts cover six cases under
both V2close/V3open clocks;14have incorrect expected fills/terminal positions.
The other10agree numerically, not necessarily in child disposition. Examples:

| Case | Prior behavior | Candidate behavior |
| --- | --- | --- |
| Late full-fill child | Waits after a completed parent | Activates at child's own effective bar |
| Late first-fill child after clipped3/10 | Waits despite actual fill | First-fill eligibility;never infer full demand |
| Late full-fill child after clipped3/10 | Silent waiting | Reject7`PARENT_OUTCOME_NOT_ELIGIBLE` |
| Accepted parent canceled without fill | New child waits forever | Explicit terminal-ineligible rejection |
| Waiting GTD child expires before future parent | Static can resurrect/fill expired child | Expire pending active **and** waiting children |
| Replace chain`a->b->c`;child references`a` | Old alias does not authorize late child | Latest revision resolves physical parent`c` |

Python reactive owns compact facts separately from optional reporting. Static
uses existing accepted quantity/fill/status arrays plus a path-compressed
replacement-slot chain. Rust adds compact ID/flag columns and alias bindings,
with current-bar undo journals rather than cloning all historical facts each
retry. Explicit committed in-process checkpoints copy/restore those facts;
reset and capacity diagnostics are wired. Accepted amendments govern subsequent
demand;replacement starts fresh facts. Self/circular dependencies reject.
Already-registered full-fill children after clipped terminal parents retain
their legacy waiting disposition, not a fictional completion.

History costs O(accepted revisions/IDs), not active-only memory. Static adds an
int64 replacement slot per command. Rust reuses the existing10,000,000total-order
bound; cardinality/capacity getters are not a total-RSS certificate. The existing
live-order transaction checkpoint still has its own copying costs. No measured
speedup, active-only memory claim or whole-owner lifetime PASS is made here.

## Execution And Evidence

| Proof | Result |
| --- | --- |
| New parent matrix/retention/revision/helper tests |129PASS |
| Focused matching/fill-order/lifecycle/legacy regressions |101PASS |
| Final replacement-child activation projection |8PASS |
| Current scoped total |238distinct test cases:230semantically reused after narrow projection fix,8fresh |
| Architecture;generated registry freshness |PASS;PASS |
| Full original public returns retained |235:24before,124parent,79regression,8projection |
| Rust store/integration witnesses authored |12+15tests;NOT_RUN |
| Compiled Numba/current native wheel/installed proof |NOT_RUN |

All three entry methods`run_orders`,`run_order_commands`,`run_strategy` are
captured before assertions. Public invocations are not inferred physical
account starts: wrappers can nest. Physical starts and six-counter authority
remain unqualified. Outputs are lossless and hashes are checked at closeout.

Independent review found one event-only discrepancy after the230tests:
replacement children could report the old target instead of their actual
activation parent. Cold audit reused four stored accounts, identifying two
wrong reactive targets without rerun. The
[amendment](EVENT_PARENT_ACTIVATION_PROJECTION_AMENDMENT.md) gives the resolved
parent precedence only on ACTIVATE, retaining PLACE/REPLACE target meaning.
Eight unused controls then pass for late/waiting/static/reactive/V2/V3. Prior
wrong-target objects remain historical witnesses, not current full-report
certificates. Financial predicates/accounting did not change in this successor.

## Literal Account Controls

Flat100price,20,000initial equity,one-way fee0.0004,no funding/slippage:

| Long control | Actual fills/quantities | Final equity | Final position |
| --- | --- | ---: | ---: |
| Late full |parent1,child1 |19,999.92 |0 |
| Late first after clip |seed3,parent3,child1 |19,999.72 |1 |
| Late full after clip |seed3,parent3;child rejects |19,999.76 |0 |
| Terminal no fill |none |20,000.00 |0 |
| Waiting expiry |parent1only |19,999.96 |1 |
| Alias chain |c1,child1 |19,999.92 |0 |

Short controls mirror quantities/costs and position signs. These tiny controls
prove lifecycle/account arithmetic, not alpha edge or broad market realism.

## Capability And Compatibility

Raw`native_event_parent_outcomes_v1` maps separately to canonical
`late_parent_attachment`; old full-contract flags cannot imply it. Static and
prepared tapes with parent activation reject incompatible wheels before
execution. Reactive object/numeric batch scheduling guards before mutation;
arbitrary numeric/candidate callbacks require the capability before core creation.
API0.4/core ABI0.5 and core1.2.1/native0.4.4candidate versions stay unchanged.
Generated Python/Rust/docs/corpus/manifest are synchronized. No old artifact
becomes certified by adding a source declaration; affected native proofs remain
pending until fresh qualification.

## Failures, Resources And Cleanup

The [fixture recovery](EVENT_PARENT_PROJECTION_FIXTURE_RECOVERY.md) retains a
collection FAIL before any account. An intermediate source-archive script used
an absolute lookup against relative pins and stopped before creating output;
its failure is preserved. Exact prior source/harness content was reconstructed
and matched to old SHA256pins, **not** represented as original stat metadata or
a timely archive. No account retry followed either failure.

Mechanical generation/formatting has unmeasured tree RSS, kept null rather than
claimed as a benchmark. Guarded source tests use one numeric thread/RSS512MiB;
the original3h/1200commandseconds,96MiBretained/64MiBscratch/8MiBpublication and
5GiBreserve plus whole forecast remain. All failed/old/new work is retained.
The machine evidence and exact
[cleanup/custody receipts](../../../.maturin/q121-16-7/attempt-001/event-parent-outcome-source-01/publication-successor-01/cleanup-result.json)
record measured work/resources, host ownership, full protected readback and
exact scratch removal. No broad cache, evidence, artifact, private input or
active environment cleanup is authorized by this lane.

The first closeout rejected sandbox-only PID visibility before deletion.
[Host successor](EVENT_PARENT_SOURCE_HOST_CLOSEOUT_RECOVERY.md) preserves that
FAIL/source evidence, charges120seconds conservatively and performs host-visible
ownership/custody/cleanup; no tests or accounts are repeated.

## Still Required

Compile/run Rust tests, qualify compiled Numba, exact native and installed
consumers after final source is ready. Complete no-fill/historical stop-limit
ambiguity custody, protection after intrabar entry and dual-touch semantics,
official source-specific OKX capability review, executed net-PnL outcomes and
default trade-level win-rate reporting. Also retain original16.7actual-work/
Mode1performance/Carry/lifetime and16.8coverage/artifact/handoff obligations.
No whole-guide, venue-equivalence or release-ready claim follows this report.
