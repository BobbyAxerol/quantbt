# Packet B - Fixed-Profile Output Proof Completion Proposal

## Status, Goal And Authority
**PROPOSED_SOURCE_ONLY / NOT_EXECUTED / NO_NATIVE_AUTHORITY.** One bounded
completion package within Q121-16.6, not five new phases. The owner approved
the preceding static reconciliation; implementation/testing below needs a new
grant. Old deadlines, counters and failures remain unchanged.

Goal: certify the complete supported fixed-profile capture and output for the
11sealed controls before asking to run accounts. Do not pursue a universal
Rust/Python exception theorem or remove a required HELD flag to enable execution.

## Entry And Detailed Guide
Entry: baseline6ba85c6 or explicitly reconciled docs-only successor;
fixed manifest SHA a5ccfad2a5b7a754ecf63bf490e2d4b5d6112e555abe5173b5add805d939544c,
exact unchanged native wheel SHA
6516330464a11e4921e35fd6136f9b6656b37dabcfd2a6404f70bf700d301cd0,
802valid prior source nodes and source/evidence identities verified for reuse.
Any changed dependency invalidates affected proof; no blanket old-PASS reuse.

Follow[Q121-16.6](../../../upgrade/implement.md#q121-16-6) and its linked
[guide13](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-13),
[14](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-14),
[15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[APF32](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v13-apf),
[governance35](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v13-governance)
and[cleanup runbook](../../BUILD_TEST_CLEANUP.md).

## Scope And Work Packages
Research modules under tools/q121_runtime, focused tests and registration/
evidence/docs only. No Rust/public src or economics changes. Prefer small
profile/route helpers composed with existing source/codec proofs; no new account
engine, duplicate serializer or generic exception-message allowlist.

| Work | Required implementation | Tests and exit evidence |
|---|---|---|
| S1:15exclusions | Source-pinned option/match/call guards joined to exact typed request fields. No name-only/file-wide exclusions. | Each branch/input/source mutation must invalidate its exclusion; preserve initial risk and binding fees; same-hash B10/B11 remain two IDs. |
| S2:22Rust sites | Enumerate actual shared-converter callers, exact primitive types/ranges/decimal/enum constructors and validation error routes. | Bool/negative ID/overflow/quantum/rounding/domain/binding/fee mutations fail closed; valid negative signal not misclassified as an ID. Include observation-plan horizon and initial-risk paths. |
| S3:10Python sites | Join24getter types/shape/offset/mask/name domains to immutable exact owner; retain explicit exception causes and full frame bounds. | Missing field, foreign dtype/owner, wrong shape/offset/mask, new call/raise/source must reject or produce an explicitly supported bounded failure; no NaN-to-zero or padded fake history. |
| S4:composition | Keep ingress, native-batch and post-success adapter failures distinct. Capture native owner before adaptation; compose message, stack, cause/context/notes/attrs, optional partial and capture-error ownership. | Authored whole positive packets for every distinct supported route, late-adapter failure retains committed owner, unknown/extra field/frame/chain rejects; no rerun/account calls in tests. |
| S5:complete admission | Join normal/error/history/controller/native/financial/public schemas and cardinalities for each case. Preserve original evidence and actual-vs-authored labeling. | Lossless encode/readback and field-membership checks; full combined positive packets and adversarial over-bound/missing/extra-field tests. All11source certificates required; architecture and host cleanup last. |

S4 must cover PyO3 typed getattr/extract/iter/cast boundaries or identify the
remaining exact blocker; merely mapping the47sites is insufficient. Unsupported
resource/OOM/panic/interruption and foreign-object routes keep explicit
uncertified status. Unknown failures retain available original evidence and stop;
they cannot be assigned a finite certified bound by assertion. If a required
fixed-profile route cannot be proven, keep readiness HELD and report the exact
counterexample. Do not silently change the acceptance gate or claim all errors
are closed. Any gate-scope amendment requires separate owner approval.

## Output, Economics And Compatibility
Keep native caps256arrays/262144B header/4194304B total; financial JSON262144B,
public JSON2097152B. No Packet A1MiB waiver, audit omission, truncation,
summary substitution, array cast or cap increase. Existing normal/source and
supported-error bounds are reused only with exact dependency proof.

All requests, money goldens, clocks, risk/margin checks, fee/FX, TA/grid modeled
semantics, retention and native wheel remain fixed. No public API/default change,
performance claim, optimizer or new economic outcome. Rehydrate the exact
immutable tuple/dataclass contract; JSON lists are not a native input shortcut.

## Proposed Resource Admission And Cleanup
New grant requested:60minutes wall from first admitted work,600command seconds
cumulative, maximum180seconds/command, one worker/thread, owned RSS512MiB,
scratch64MiB. Proposed new retained allowance8MiB, combined old02--07 plus new
lane16MiB; the old8MiB measurement/cap is not rewritten. Disk reserve5GiB plus
72MiB forecast, available RAM at least512MiB. These allowances are proposed,
not activated by publishing this document.

Before execution seal source, selected node roster/reuse identities, full
forecast and approved deadline. Persist progress/output before assertions;
count every failed/partial command. No automatic retry or successor on a new
failure without approval. No resets of prior grants or deletion of FAIL evidence.

Cleanup inventory: only newly created ignored synthetic pytest scratch and
temporary authored packet working files after lossless retained readback.
Verify host ownership, internal symlinks without following, protected hashes
and actual free bytes/inodes. No old lanes, artifacts, data, dependency cache,
active environment or source deletion. Keep logs/JUnit/receipts/source pins and
report actual new/reused tests, resource costs and reclaimed bytes separately.

## Deliverables And Exit Gate
Sealed registration/node roster; exact47site dispositions and route certificate;
full authored combined packet witnesses and negative tests; per-case output
bounds including errors; reuse/invalidation ledger; architecture, report,
machine facts and host cleanup receipt. Report authored/source evidence as
such, never as emitted native observations or accounting PASS.

Exit requires no unresolved required fixed-profile source/output obligation,
all affected tests PASS, exact reuse proved, all unchanged caps fit and cleanup
verified. Otherwise a specific HELD disposition remains; source/test completion
is not permission to execute accounts. Commit coherent verified research-only
changes locally; do not push/CI/release or begin16.7.

## Separately Approved Next Step
After this gate, present a fresh native admission for the existing11accounts
and actual getter ownership only. The older
[native proposal](PACKET_B_PUBLIC_CONTROLS_NATIVE_PROPOSAL.md) is tentative,
not authority; reforecast costs/output and fresh-stage exact artifact then.
No account rerun/replacement is implied. Long shared coordinator/five replays,
16384-row audit capacity and remaining visuals remain separate16.6work.
