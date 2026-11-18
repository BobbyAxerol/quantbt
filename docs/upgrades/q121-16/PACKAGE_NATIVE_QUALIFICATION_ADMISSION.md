# Package Scenario - Serial Native Qualification

18November2026UTC, baseline a48196b, under the continuing
[completion contract](COMPLETION_EXECUTION_CONTRACT.md) and
[16.7](../../../upgrade/implement.md#q121-16-7). Read guide
[03](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-03),
[15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-42).
Previous turn PROGRESS:702Python/source tests and architecture PASS,12Rust tests
authored but unexecuted; all original FAILs and current source preimages retained.

## Gates And Exact Work

1. Seal harness/pure/negative/resource/preimage gates before mutation/build.
   Review four inactive ignored Cargo cache roots below, confirm no protected
   paths or host owners, retain inventory/hashes and small Cargo logs before
   deletion. Preserve every library/wheel/test binary outside those exact roots.
2. Rustfmt check the five affected files, `skip_children=true`. If formatting is
   required, retain check FAIL and preimages, apply only this mechanical formatter,
   seal successor with unchanged Python/source semantics and run remaining gates.
   This prospective formatting allowance is not permission to alter logic.
3. Full offline `quantbt-execution --lib` tests, one thread, test debug0. Preserve
   the exercised exact binary then serial-clean its Cargo scratch before FFI.
4. Full offline native-event `--lib` tests, one thread, same qualified libpython
   linkage only for the test executable and explicit venv NumPy dependency root.
   Preserve exercised exact binary before serial compiler cleanup.
5. Only after prior gates PASS, build one default offline release native0.4.4wheel.
   Keep API0.4/ABI0.5/core1.2.1, no profile override/fast-math. Fresh output seal,
   RECORD/origin/handshake/class/getter/scenario capability surface qualification;
   zero Python financial/session construction in this lane. Rust unit fixtures
   do execute synthetic accounts, reported separately rather than inferred from
   test count. No actual RC06 public controls until their own admission.
6. Current source/artifact index, host cleanup, protected readback and local
   commit. No optimizer/model fit/study rerun/network/CI/release or phase promotion.

The existing source702gate is reused only for unchanged Python dependencies;
new harness tests are additional. Rust-source changes invalidate affected
native-source certificates; old receipts stay historical and do not become
current merely because versions match. Any non-format compile/test defect
requires saved FAIL, diagnosis and a narrow successor before unused work.

## Cache Inventory And Staged Peak

Only these four ignored cache directories are disposable after host/custody
proof: `rust/native_event/target/debug/build`, its sibling `.fingerprint`,
`rust/native_event/target/release/build`, its sibling `.fingerprint`. They are
old host build-script/fingerprint cache, not package/shared-library/test evidence.
Keep inventory and small output/stderr/root-output/fingerprint logs. No blanket
target/cache/environment/data removal; the old `.so`, all wheels and offline
dependency sources stay. Estimated allocation68MiB is not observed recovery.

Historical FFI cleanup released248,639,488B; execution/build stages were smaller.
Use serial stage limits: scratch<=256MiB,retained<=40MiB, **combined live lane
allocation<=268MiB**. Individual maxima are not simultaneous grants. Moving an
exercised binary into retained custody before Cargo cleanup avoids a duplicate
copy peak; both source/destination hashes must match. Remaining whole forecast
is268MiB minus current scratch/retained. Build stage default target historically
about140MiB; it follows FFI cleanup, not concurrent compiler trees. Launch only
if disk has5GiB plus the entire remaining combined forecast. Keep free inodes
>=10000 and available RAM>=512MiB. If cache cleanup cannot admit that peak, do
not compile; preserve evidence and reforecast, never reduce tests to make green.

## Budget And Cleanup

Fresh hard stop05:00UTC18November; commands<=1800seconds including failures,
source<=600seconds, per source command<=120seconds/build-or-Rust<=900seconds;
240seconds additional conservative planning/final-publication allowance.
One build/test/numeric worker; RSS<=512MiB source/cold and<=2GiB Rust/build.
New lane `.maturin/q121-16-7/attempt-001/package-native-01`; only its inactive
Cargo/native staging/pytest/temp scratch is disposable after every serial stage.
Preserve source/preimages/full logs/JUnit/FAILs/executed binaries/exact wheels/
data/alphas/env/offline cache. No native pilot, account retry or silent output
truncation. Existing native caps256arrays/256KiBheader/4MiB remain. All other
owners/fullWFO/scored-calendar/performance/16.8requirements remain OPEN.
