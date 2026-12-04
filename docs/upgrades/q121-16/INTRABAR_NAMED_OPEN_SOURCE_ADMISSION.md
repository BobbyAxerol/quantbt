# Named Intrabar Opening-Event Correction

18 November 2026 UTC. Source baseline `611a0c7`; under the continuing
[completion contract](COMPLETION_EXECUTION_CONTRACT.md) and owner-requested
[EXM-01 audit](PRE_RELEASE_EXECUTION_METRICS_AUDIT_REPORT.md).
This is a narrow correction inside [16.7](../../../upgrade/implement.md#q121-16-7),
not an OKX profile, generic event/OCO rewrite or default-policy migration.
Follow [guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan).

## Frozen Contract

For explicit OHLC/OLHC named paths, O precedes the named H/L extrema. A bracket
already executable at O with exactly one protection crossed at O resolves that
protection before subsequent whole-bar touches. Equality at O is crossed.
Stops retain worse-open/slippage/tick handling; TP retains the caller's limit
price versus open-improvement convention. No inferred favorable price beyond
those declared policies. If neither or both protections are crossed at O,
retain the existing named high/low tie policy. Missing levels/no touches stay.

Keep conservative, stop-first, TP-first and reject-ambiguous behavior exactly
unchanged. Keep the ambiguity flag as the existing whole-bar dual-touch fact,
even when an explicit named path determines opening precedence. This is not an
observed tick-path or venue-queue claim. Generic lifecycle V2/V3 parent/child,
late attachment, OCO and default closed-trade metrics are separate open work.

## Implementation And Evidence

Before patch, retain four original `run_intrabar_reference` three-bar accounts
with actual entry at 100, carried bracket and the audited opening gaps. Persist
full original result before comparing literal expected close/fees/net equity.
Those are new bounded technical arithmetic controls, not optimizer/study reruns.
Then change only the named-path resolution predicate in Python reference,
Numba source and Rust intrabar. Add literal long/short gap/equality/one-level/
missing/no-gap/default compatibility controls and Rust unit witnesses.

Source gate may run at most 32 Python reference accounts, with durable intent
and complete result before assertion; no financial retry. Numba helper bodies
run interpreted with JIT disabled, clearly not compiled-kernel qualification.
Rust tests are authored only: no compile/build/native import/account/optimizer,
network or CI/release in this lane. Exact native and installed source claims
for the changed specialized intrabar path become pending, not current PASS;
the old wheel remains retained and must not be used to certify this correction.
Existing unaffected proofs remain bound to their original source, not rewritten.

## Resources And Cleanup

Fresh lane `.maturin/q121-16-7/attempt-001/intrabar-named-open-source-01`.
Fresh 60-minute wall, at most 600 command seconds including failures; at most
120 seconds/command, one worker/numeric thread, RSS 512 MiB. Retained 32 MiB,
scratch 64 MiB, publication 8 MiB; keep 5 GiB plus whole 104 MiB forecast and
512 MiB available RAM. Register changed-source/document preimages against the
previous mature-public final custody before editing production. All FAILs and
preimages remain. Only exact inactive scratch is disposable, internal pytest
symlinks unlinked without following; host PID and full hash checks before exit.
Report actual source tests, original-route result, invalidated native witness
scope and remaining EXM/16.7/16.8 gaps. No full execution or release PASS.
