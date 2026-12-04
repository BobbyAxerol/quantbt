# Signal WFO - Serial Rust And Exact Native Qualification Admission

Prospective17November2026UTC, baseline `f9afdda069504919a8663666b15423b01e41d6a1`,
under the owner [completion contract](COMPLETION_EXECUTION_CONTRACT.md) after
[source qualification](SIGNAL_WFO_WORK_SOURCE_REPORT.md). Guide
[03](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-03),
[15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-42)
remain authoritative. This is the next in-scope recommendation, not renewal of
the previous source grant or a CI/release/whole-phase approval.

## Frozen Work And Gates

1. Seal actual Rust/Python/harness inputs and predecessor custody. Reuse the
   721source and17custody/RSS witnesses only after exact dependency checks;
   author/run finite harness negatives and current architecture first.
2. Offline locked `cargo test -p quantbt-batch --lib`, full affected crate,
   one test thread with the existing1/3worker correctness fixtures unchanged.
   No filter to omit failed units. Preserve every named test result and actual
   executable, deriving its path from Cargo compiler-artifact JSON.
3. Hash/copy/read back the exercised test binary before host-cleaning only this
   lane's Cargo scratch. No cleanup credit until measured. Then run the full
   native FFI lib suite offline, including seven new embedded-Python cases;
   preserve its executable and cleanup compiler scratch separately.
4. Only after both suites PASS: build exactly one default locked/offline/release
   native0.4.4wheel, core1.2.1/API0.4/ABI0.5. No feature/profile/profiling/PGO or
   financial-source changes. Build source manifest and wheel hash are sealed.
5. Fresh native-only RECORD-verified staging, exact ELF/core origins and current
   surface proof: financial22capabilities unchanged; distinct target/signal
   work markers/classes, signal general capability and six keyword-only hooks.
   No account/runtime/session construction or financial execution in this
   surface stage. Preserve metadata before assertions when available.
6. Final host PID/FD/maps plus protected-source/artifact/evidence cleanup and
   scoped report/index/local commit. Public/runtime signal+affected-target
   lifecycle/full-WFO/other owners/performance and16.8 remain separate gates.

Rust/FFI unit tests do execute synthetic internal accounts and embedded Python
test controls; these are not zero-account tests, independent OOS, optimizers or
new research studies. Do not manufacture a total account-start count from test
counts. Report executed tests separately from available physical-work counters.
No completed science/optimizer is replayed merely for a fresh receipt.

## Prospective Resources And Custody

Fresh hard stop01:30UTC18November; commands<=900seconds each and<=1,800seconds
cumulative, source/pure commands<=120seconds and<=600seconds in that total.
One build/financial worker and numeric thread, Cargo jobs1/test-threads1;
declared existing worker-plan fixtures may create up to three Rust workers,
not a strict single-OS-thread performance certificate. RSS<=2GiB for Rust/build/
surface, <=512MiB for source/host custody; RAMavailable>=512MiB/inodes>=10,000.
Use owned-tree RSS or procfs current-image HWM, never pre-exec rusage as current
image authority. No timings here are matched speedup claims.

Whole new lane scratch<=320MiB, retained<=32MiB, additional5GiB disk reserve.
Measured symbol-free prior workspace peak295,866,368B and FFI peak264,290,304B
bound the forecast input;320MiB gives approximately13%headroom over the larger
observed peak. The batch-only dependency set has no new package dependencies.
The prior FFI executable is12,186,336B; retain current batch/FFI binaries plus
wheel/logs/source pins within32MiB. These are forecasts, not proved upper bounds;
check the whole remaining allocation before each launch and stop on excess.
Do not run all stages beside each other or narrow tests/economics to fit.

Offline test profiles preserve prior `CARGO_PROFILE_DEV_DEBUG=0`,
`CARGO_PROFILE_TEST_DEBUG=0`, incremental0. FFI test binary alone links
`/usr/local/lib/libpython3.12`; clear those test-only linker flags for the
default release wheel. Keep offline Cargo/dependency cache and active venv.
No environment creation, network/download, Git cache cleanup or new data.

Disposable inventory is only this new lane's registered `scratch/cargo`,
native-only `scratch/native` and synthetic/temp/cache entries under `scratch`.
Preserve exercised binaries, wheel/sdist artifacts, source/Git, all old/new
logs/receipts/FAILs, alpha/data/env/offline dependencies. Guard failure preserves
output/debit before a documented narrow successor; no blind account/build retry,
no output truncation or threshold waiver. Q121-16.7/16.8 stay OPEN.
