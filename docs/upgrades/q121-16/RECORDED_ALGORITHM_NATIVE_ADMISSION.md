# Recorded-Algorithm Native Qualification Admission

21 November 2026, baseline `76fde50`. Continue approved P2/16.7 under the
[completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[plan](../../../upgrade/implement.md#q121-16-7-execution-p0-p3),
[source contract](RECORDED_ALGORITHM_SOURCE_ADMISSION.md) and
[366-node source result](RECORDED_ALGORITHM_SOURCE_REPORT.md).
Apply the guide's [algorithm authority](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-13),
[integration](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-41)
and [acceptance ladder](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan).

## Fixed Work And Gate Order

1. Seal/test the harness and source/dependency inventory; architecture PASS.
2. Reconcile still-valid engine/execution/grid integration evidence by exact
   dependency hashes, retained compiler binary and full unfiltered old logs.
   The previous793/166/4nodes are reused, not rerun or added to fresh counts.
   Require every non-native-event Rust source and all workspace manifests/lock
   to match the old qualification; a mismatch stops this reuse recommendation.
3. Compile the complete current native FFI test target offline/locked, with
   libpython linkage for that test binary only. Retain/read back the exact
   executable and its actual unfiltered roster. Expect254old nodes plus the
   three new recorded-policy predicates; execute all257, no filters/skips.
4. Only after full PASS, build one default release native0.4.4wheel offline,
   with source/output seals and ordinary release settings. No profiling build,
   ABI/API/version bump or test-only linker flags in the release artifact.
5. Fresh-stage that exact wheel: complete RECORD/platform/ELF/origin checks,
   version0.4.4/API0.4/ABI0.5, exact descriptor with only the one registered
   capability added to the previous24, no lost prior capabilities/classes.
   Inspect callable state surfaces only; no Python financial session/account.
6. Full cold/source/build joins, host two-pass custody and exact scratch
   cleanup/local commit. Keep old wheels/receipts historical and immutable.

No new financial-method patch is admitted. Unexpected failures retain their
complete outputs and stop before unused work; diagnose first and document any
narrow source/harness successor and invalidation before another attempt.
No blind compiler/build retry. Public recorded-policy accounting, clock,
partial/cancel/prefix/retention controls still need a separately pinned roster
on the qualified artifact; this lane does not consume or certify those cases.

## Measured Forecast And Resource Budget

The previous exact-class FFI compile took76.30s and release build222.11s,
with observed scratch peaks535/640MiB and RSS912/1,203MB. These are host-specific
forecast inputs, not speedup promises or guarantees. Admit a conservative
4GiBscratch,128MiBretained plus16MiBpublication, reserve5GiB plus the full
4,240MiBremaining peak. Planning free11.56GB/RAMavailable5.1GB; check again.

Hard stop21November19:30UTC. One worker/numeric/cargo job and one Rust test
thread; native/build RSS<=2GiB, source/cold<=512MiB. RAMavailable>=512MiB,
>=1,850MiBbefore release build, inodes>=10,000. Compile/build<=900s/command,
other commands<=180s; inherited controller<=1,800s measured, all failure-inclusive
commands plus metadata120/custody360 <=3,000s. No reset of old source costs.

Only the new ignored`recorded-algorithm-native-01/scratch` is disposable after
owner checks. Retain exact distributions, compressed/read-back exercised
binaries, source images, all logs/receipts/FAILs/data/private alphas and required
environments/offline dependencies. No main-site install, network, JIT, optimizer,
external financial study/account, CI/push/release/default promotion. Internal
Rust unit fixtures are counted as native tests, not clinical public accounts.
The full P2/P3/16.7/16.8 objective remains open.
