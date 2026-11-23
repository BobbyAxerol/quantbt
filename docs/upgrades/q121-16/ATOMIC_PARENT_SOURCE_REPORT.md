# Atomic Parent Quantity Controls: Source Checkpoint

23 November 2026 UTC. **Python source contracts PASS; native implementation
is not compiled or runtime-qualified yet. ATM-10 and Q121-16.8 remain open.**

[Source admission](ATOMIC_PARENT_SOURCE_ADMISSION.md),
[frozen pre-implementation contract](ATOMIC_PARENT_CONTROL_CONTRACT_PROPOSAL.md),
[result/custody index](atomic_parent_source_result.json),
[phase](../../../upgrade/implement.md#q121-16-8) and
[guide ATM-10](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16).
The frozen proposal describes the earlier design snapshot; the source prototype
described below now exists, but it is not a qualified native capability.

## Implemented Source Surface

The exact original `PackageExecutionBundle` V1 field/hash shape is retained.
New exact `PackageExecutionBundleV2` requires a nonempty, schema-one
`PackageParentControlPlanV1`. Immutable scheduled commands distinguish transport
event identity from logical command identity, package/account, expected/new
parent revision and cancel versus replacement TOTAL. The global4096transport
limit includes retries; controls also share the existing package/order input
budget and source/event namespaces. Only existing atomic policies are supported.

Capability `package_parent_control_v1` is required by the envelope and direct
financial route only for V2. Native lowering, scheduler actions and a separate
version-one parent-output snapshot have been implemented in source. Existing
V1 arrays are not resized. The public package report adds parent data only when
that opt-in output exists. **No old installed wheel is relabeled as supporting
this source, and no new wheel has been built.**

| State/behavior | Explicit rule |
|---|---|
|TOTAL replacement |After5matched, TOTAL8leaves3; original target/profile/ratios remain in provenance |
|Cancel |Effective cancellation stops only the unfilled remainder; committed fills/fees/quote use remain |
|Physical versus known |Request, native effectiveness and receipt clocks are separate; client planning waits for its own acknowledgement and outstanding attempt receipts |
|Revision |Initial0, exact successor; stale request is a business rejection, not a silent overwrite |
|Retry |Exact logical payload keeps first effect/receipt clocks; conflicting payload rejects |
|Queued attempt |Revision/token supersession cannot post money, consume quotes or clear a newer active token |
|Late committed receipt |Known matched quantity updates once; no parent resurrection or newer-disposition overwrite |
|Resources |Attempts, steps, deadline and quote capacity never reset on amendment |
|Output |Actual/known targets and matched counts, eligible/terminal remainder, masks, commands and attempts are explicit |

All economic actions still use the existing native CarrySession/atomic
workspace. No ledger, venue matching model, arbitrary graph replacement,
margin relaxation, price clipping, strategy change or default promotion was added.

## Review Findings And Source Fixes

An independent read-only review retained three concrete findings on the initial
prototype. Its exact inspected source hashes and counterexamples are saved.

1. **Helper visibility:** two shared inherent methods lived below the atomic
   module's visibility boundary. Their visibility is now limited to the common
   package ancestor, not exposed as a general public Rust API.
2. **Completed-parent revival:** a final client match could physically complete
   before its delayed feedback set actor state. The effectiveness predicate and
   parent reducer now reject an upward replacement against a physically complete
   pre-command target. A scheduler regression is authored for commit before
   effectiveness and receipt after effectiveness.
3. **Terminal remainder:** deadline/budget stops are not user cancellation.
   The new snapshot carries explicit physical terminal state, so stopped partials
   report eligible0and terminal remainder, preserving M+E+C=A. Negative matched
   quantity and impossible conservation return an error, not fabricated counts.

These are **source fixes awaiting compiler/native proof**, not three executed
runtime failures or an independent approval of the patched implementation.
The review's pre-fix source is retained separately; no finding was deleted.

## Executed Checks

| Scope | Unique PASS |
|---|---:|
|New immutable parent/V2/envelope contracts |109 |
|New parent-report/null-mask/boundary projection controls |7 |
|Existing package contracts |321 |
|Existing financial envelope contracts |84 |
|Total |521 |

The first source test run retained69PASS/oneFAIL. The failure was an assertion
using substring `ack`, which also matched `package_id`; it did not indicate a
native acknowledgement field. Only that assertion was corrected to the exact
forbidden clock names. Unaffected69nodes were reused after checking unchanged
production and the rest of the test module's AST;452previously unqualified nodes
then PASS. Original FAIL, JUnit and all costs remain. These are521unique cases,
not590tests or521financial executions.

All tests used actual source modules under isolated package namespaces, without
an eager SDK facade, native/JIT/optimizer import or account. Collection found
exactly521nodes. Architecture and whitespace PASS. Rustfmt parsed25affected
Rust files; **this is syntax parsing, not compiler/type/privacy checking**.
Nineteen Rust unit/integration regressions are authored, zero executed here.

The first parser command failed because isolated HOME caused a rustup shim to
attempt an unauthorized channel lookup; DNS failed before Rustfmt ran. That
operational FAIL and attempted lookup are retained, with zero successful
downloads. A prospective successor pins the direct installed formatter binary
and explicit offline environment. No production source changed for that repair.
This failure is not rewritten into a passing offline command.

## Remaining Gates And Invalidation

Next is separately admitted offline Rust compilation/tests, one exact native
producer and native boundary/getter qualification, followed by the bounded actual
public parent controls with independent accounting/quote/clock oracles. Include
late-completion, queued-old/new-token races, retries, rollback, failure custody,
and score/compact/audit parity. Current source evidence does not prove them.
Only affected controls may rerun; completed economic studies remain untouched.

Unlike the preceding APF-only change, this patch changes native engine/FFI
source, so the earlier native source certificate is not current for it. Keep
the old binary/receipts and their original scope. After native source is stable,
build the affected final core wheel/sdist once, including the pending capital-risk
APF view, and qualify the affected installed consumers. Version labels alone do
not provide source identity, platform portability or a release grant.

## Resources And Custody

Zero native accounts, optimizer proposals, fits, native imports, Rust compiles,
builds or benchmarks. The single source delegate completed and closed; its later
read-only review has a separate90-second booking. Main180plus two90-second
bookings and measured commands remain inside600source seconds/1,800whole
seconds and the original90-minute stop. RSS512MiB, retained32MiB and pure
scratch64MiB limits remain unchanged.

The machine index requires host-visible ownership checks, exact inactive pure
scratch cleanup and two complete inherited protected-hash reads. Source, previous
receipts/FAILs, artifacts, data/alphas/offline dependencies and the unrelated owner
plan hunk are preserved. R04UNKNOWN/R05INCONCLUSIVE and accepted fidelity limits
are unchanged. No CI, push, release, publication or production activation.

The first custody pass was explicitly interrupted after finding a report-counter
error: the initial partial test run loaded28source modules, while the completed
remainder loaded31. No native import occurred in either run. The old index,
interruption and incomplete custody remain retained; the successor corrects only
that metadata, charges the interrupted work and repeats protected custody without
rerunning tests, accounts or compilation. The already removed pure scratch is
not recreated.
