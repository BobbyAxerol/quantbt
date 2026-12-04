# Source-Only Acceptance Preparation - Approved Grant

Owner approved the source-only successor proposed in
[the remaining-work audit](NIGHT_REMAINING_WORK_AUDIT.md#proposed-next-grant-not-yet-activated).
Authoring starts13November2026 22:36:09Asia/Saigon/15:36:09UTC; stop by
23:06:09Asia/Saigon/16:06:09UTC, also before original global20:22:48UTC.
This is a separately approved30-minute source-preparation window, not a reset
of the expired N04/N05 clocks or automatic runtime permission.

## Scope And Deliverables

1. Versioned actual-work specification and pure validation: typed observed,
   unavailable and not-applicable states; disjoint execution leaves and roles;
   sampler attempts separate. No public telemetry activation or old re-gating.
2. One immutable complete P-EXEC policy request and independent expected trace,
   mapped to existing public execution types. No constructor/endpoint call.
3. Exact-current-pair installed Mode5/winner/donor/CLI/plot roster and invalidation
   map, with actual proposed work ceilings. No installation or optimizer.
4. Seal inputs/source before collect/pure/architecture. Persist intent/log/receipt
   for each attempted command. First new error stops the lane; no auto-recovery.
5. Host-verified cleanup and report; runtime remains a separate owner decision.

Authoritative guide:
[Q121-15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[Q121-16](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16),
[algorithm semantics](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-10),
[unified plan](../../../upgrade/implement.md#q121-night-package),
[architecture](../../architecture/execution-plan.md),
[strategy boundary](../../adr/ADR-RP-002-strategy-engine-boundary.md),
[schedule boundary](../../adr/ADR-RP-005-wfo-optimizer-schedules.md).

## Budget And Cleanup Inventory

Source commands300seconds total, including failures/collection/tests/architecture
and cleanup; reserve45seconds for metadata/qualification authoring commands.
Oneworker/thread; owned RSS512MiB, scratch32MiB, retained8MiB. Entry RAM>=512MiB;
disk>=5GiB+40MiB incremental peak, inodes>=10000. No borrowed stage budget.
Existing environment/dependencies only.0native import/account/optimizer/build/
install/HTTP/CI/push/release; production `src`/Rust and old harnesses unchanged.

Create-only retained:
`.maturin/q121-16-8/attempt-001/source-prep-01`.
Only disposable path:
`.maturin/q121-16-8/attempt-001/scratch/source-prep-01`.
It holds test/Mpl/cache temporary files only. Preserve every log/JUnit/FAIL,
sealed input/expected trace/source manifest, old artifacts and private data.
Remove only that exact ignored inactive path after host PID/cwd/FD/maps and
protected hash checks; no environment/cache purge. Report actual disk delta.

## Gate And Authority

Source-only guard denies QuantBT/native/Optuna imports and process/network
execution inside qualification workers. Tests use builtin-domain specs, never
simulate a financial account. Collection, pure and architecture are distinct;
source PASS is not native conformance or a public capability release.
Full runtime request transport still requires exact-wheel staging, fresh origin
handshake, independently asserted outputs and a separately approved attempt/
output/time budget. Keep all26obligations/310records and historical FAILs.
