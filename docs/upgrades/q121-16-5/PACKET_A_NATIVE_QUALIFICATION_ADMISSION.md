# Packet A Native Qualification Admission

**PREPARATION_COMPLETE / EXECUTION_NOT_AUTHORIZED / Q121-16.5_OPEN.**
The owner approved preparing this admission after the
[source result](PACKET_A_SOURCE_REPORT.md), not running Rust, building, staging,
importing native or creating accounts. The source-only deadline remains expired;
this document does not renew it or the night-package goal.

## Goal, Dependencies And Guide

Qualify the compiled Packet A implementation against core1.2.1/native0.4.4,
API0.4/coreABI0.5. The baseline is source commit
`8ccf2d5c4df3aa09d5f80b304df3246167b9be78`. Preserve the owner's unrelated
`upgrade/implement.md` marker edit, all original FAILs and old exact artifacts.

Read the [phase](../../../upgrade/implement.md#q121-16-5),
[Packet A](../q121-16/REMAINING_ACCEPTANCE_COMPLETION_PACKAGE.md#packet-a---exact-parent-report-and-lifecycle-boundaries),
[response/frontier contract](PACKET_A_RESPONSE_CONTRACT.md),
[guide Q121-08](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-08),
[Q121-10](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-10),
[Q121-11](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-11),
[Q121-16](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16),
and [cleanup runbook](../../BUILD_TEST_CLEANUP.md) before execution.
[Machine inventory](packet_a_native_admission.json) supplies the measured entry.

302distinct cold/source tests and architecture already PASS; reuse their
82+220node receipts rather than rerunning them merely to increase counts.
The1083successor pins verify, including old artifacts and original failure
custody.312current Rust/build-input files have a separate canonical-map digest.
These are inventory/source facts, not a compile, resolver, wheel or runtime PASS.

## Scope And Explicit Exclusions

The proposed next approval covers a narrow qualification harness, pure/negative
instrumentation gates, offline Rust tests, one release native wheel, exact-wheel
staging and **zero-account** descriptor/class-surface checks. No production
source, account equations, response clocks, risk gate, recipe or default change.
A compile/test/source defect stops and is reported, not automatically repaired.

There are **zero Python financial execute/session calls** in this proposed
package. Rust unit tests exercise their own native account/policy fixtures;
their test count is reported separately, never as public account evidence.
Exact P04/P05/P06 and suffix/default/retention/ownership accounts, full-output
capture/oracles and public regression with financial calls need subsequent
admission. No market pilot, optimizer, P-TA/P-EXEC/installed-consumer rerun,
download/decode, environment replacement, core wheel/sdist build, benchmark,
Q121-16.6 work, CI, push, merge, tag, release or publication.

## Execution Gates For The Next Approval

| Gate | Work | Required result / first-failure behavior |
|---|---|---|
| G0 Source-only harness | Implement a validated Packet A context, shared owner/resource/RECORD primitives, create-only receipts, exact interpreter/command/output binding and zero-account worker. Add focused negative tests before any compiler/native import. | Seal concrete files, real collected harness nodes, argv/environment, current312Rust inputs, inherited1083pins and protected artifacts. No invocation of an old FX context with mutated globals or obsolete source pins. |
| G1 Engine | Run the engine suite once; extract the12added named Packet A witnesses from the same complete log. | Each named result occurs exactly once; no skipped/missing witness or nonzero exit. Record all other executed tests too. |
| G2 Dependents | Run the six existing dependent crates once with one test thread. | Preserve complete totals and failures; historical82is not a promised current count. |
| G3 Native Rust/FFI | Run the native library tests once, including the5added parser witnesses, using the explicit test-binary-only Python link recipe below. | Record exact interpreter/library hash, flags and test results. Linkage is not yet tested; failure stops, with no fallback to compile-only PASS. |
| G4 Release artifact | Build exactly one fresh offline/locked/default-feature release wheel, with ordinary production flags. Seal source/lock/features/interpreter/argv and wheel hash in the successful build receipt. | Reject old/reused/multiple/missing outputs or source drift before staging. No continuation after failed build. |
| G5 Exact wheel | Verify safe members, one extension, full RECORD hash/size coverage and metadata; stage only in the new isolated target. Import from an external working directory with explicitly validated core/dependency roots. | Loaded extension path/hash must match that exact wheel; core origin must be current source, not an installed old core. No site-packages mutation or fallback. |
| G6 Zero-account surface | Check all7descriptor version fields and19capabilities; mutate a returned descriptor/list and verify the next call is unchanged. Check the19frontier class descriptors and two parent-output descriptors. | Persist complete actual descriptor and results. Reject missing/new/mismatched field/schema or capability before any financial call. This is not a getter-value/ownership proof. |
| G7 Exit | Run architecture/docs checks as admitted; reconcile every attempted command and preserved hash, then host-verified scratch cleanup. | Outcome is compiled/native-boundary qualification only, with separate public/runtime rows still HELD. No whole-phase or financial/default-parity promotion. |

G0 is a required future implementation gate, **not an existing runnable Packet A
native controller**. The FX controller has fixed historical contexts, paths and
source/interpreter checks; it cannot simply be launched under this proposal.
Reuse shared helpers through explicit validated parameters, preserving their old
defaults and tests. This admission contains no unimplemented command advertised
as ready to run.

## Proposed Rust And Build Commands

All commands are proposals, **not executed**. A sealed controller must own them
and enforce the resource/debit gates; do not run these snippets directly.

```text
cargo test --offline --locked --manifest-path rust/Cargo.toml -p quantbt-engine -- --test-threads=1
cargo test --offline --locked --manifest-path rust/Cargo.toml -p quantbt-domain -p quantbt-execution -p quantbt-strategy-ir -p quantbt-batch -p quantbt-portfolio -p quantbt-package -- --test-threads=1
cargo test --offline --locked --manifest-path rust/Cargo.toml -p quantbt-native --lib -- --test-threads=1
/root/bobby/pool_alpha/quantbt/.venv/bin/python -m maturin build --offline --locked --release --manifest-path rust/native_event/Cargo.toml --interpreter /root/bobby/pool_alpha/quantbt/.venv/bin/python --out .maturin/q121-16-5/attempt-001/native-wheel-packet-a-v1
```

Common environment: one build job/test/numeric thread, `CARGO_INCREMENTAL=0`,
`CARGO_NET_OFFLINE=true`, explicit `PYO3_PYTHON` using the interpreter above,
disabled pytest plugin autoload, explicit import roots and scrubbed conflicting
Python/Q121/QuantBT/Cargo/Rust/PyO3 settings. Never log arbitrary inherited env
or secrets. Record actual toolchain versions only in the later execution grant.
Keep native default features; no profiling/all-features/no-default-features.

**G3 test-only link recipe:** the source enables PyO3 `extension-module`, which
does not supply ordinary Linux libpython linkage. The local interpreter reports
shared Python at `/usr/lib/x86_64-linux-gnu/libpython3.12.so.1.0`. Verify/hash it
against that interpreter before launching. Use a separate FFI-test target and
exact `RUSTFLAGS=-C link-arg=/usr/lib/x86_64-linux-gnu/libpython3.12.so.1.0`, with
`CARGO_ENCODED_RUSTFLAGS` absent. This bounded test-binary recipe is **not yet
executed or proven**. Any compile/link failure retains evidence and stops;
no flag experiments or retry are implied.

G1/G2/G4 share one fresh ordinary Cargo target; G3 alone uses the separate
test target. G4 restores empty ordinary Rust/encoded-Rust/rustdoc flags, never
inherits the G3 link flag, and produces the default release extension. Pure
harness tests must prove this separation before G1. A native Rust test binary
does not certify the loaded wheel or public route; G5/G6 remain independent.

## Named Witnesses And Coverage Boundaries

The [machine roster](packet_a_native_admission.json) enumerates **17added source
test functions:12engine/5FFI**. Source inventory is not test collection or
execution. The selected files contain42functions in total, including25existing
algorithm functions; the crate-wide commands will run a broader actual roster.
Do not separately run the17and then count them again in the full suites.

New classes/getters are on the existing result spine:
`OrderReportFrontierCore` has19declared getters; `OrderExecutionOutputCore`
adds `business_responses` and `report_frontiers`. G6 checks their real native
descriptors, not their values. There is no existing public cold constructor for
a nonempty frontier. **Do not add a production test factory** or fake it with a
Python object merely to call ownership PASS. Nonempty nested-container copying,
signed-i128 values, lifetime/reset independence, full row schemas, actual GTD
execution, public no-leakage, retention and default financial parity remain for
the separately admitted real account packets. All output caps/old raw rosters
stay unchanged; their successor full-output proof is a precondition to pilots.
In particular, native output limits remain256arrays/256KiBheader/4MiB, financial
JSON256KiB and public JSON2MiB. No field/audit removal or cap increase is granted
by this proposal. G6's small descriptor/class-surface records are not a static
bound or a replacement for an actual financial whole-packet certificate.

## Proposed Execution Budget, Not Activated

| Resource | Proposed cap / admission condition |
|---|---|
| Wall / commands |45minutes wall from the next grant's recorded start;1800cumulative command seconds;900seconds/command; reserve at least60seconds for exit/cleanup. Keep every failure/cost, no automatic retry. |
| CPU / memory |One worker/build job/test/numeric thread; owned process-tree RSS<=2GiB; available RAM>=512MiB. |
| Scratch |Aggregate<=4GiB across both Cargo targets, import and pytest roots. Measure jointly, not each root separately. |
| Retained |New qualification receipts/logs/artifact<=16MiB; whole-phase nonraw<=96MiB including previous Packet A source evidence. No deletion of failures to fit. |
| Artifact / extraction |Exactly one new wheel<=4MiB; bounded unique safe members, one extension and expanded size<=64MiB. Preserve output even if an unexpected overflow stops qualification. |
| Entry disk |Free>=5GiB reserve +4GiB scratch headroom +16MiB retained forecast, at least9,680,453,632B, and>=10,000free inodes. Recheck before each launch. |
| During execution |Maintain>=5GiB free; stop before a measured guard breach. Do not kill unrelated services or drop data to force admission. |
| Financial work |Zero Python financial execute/session invocations; no proposals/optimizer/market runs. Internal Rust test fixtures are reported as tests, not public accounts. |

Entry inventory at20:51:11UTC:10,782,318,592B free,6,193,671free inodes,
5,379,121,152B RAM available. The disk requirement leaves1,101,864,960B beyond
the proposed peak allocation; it is not a reservation. A single classified inode
inventory found70,967,296B phase nonraw,192,135,168B retained raw archives and
scratch0, with no shared inode between raw/nonraw. An additional16MiB leaves
12,918,784B under the96MiB phase nonraw cap before small preparation documents.

The historical FX build took230.448329s, engine101.716344s and dependents
17.723377s; sampled scratch peak1,977,118,720B. These justify a bounded serial
proposal, not a current ETA or speedup claim. G3 is additional work with its own
unmeasured compile cost; two targets must fit the common4GiB cap. Cache entries
for55locked registry packages exist, and local metadata reports maturin1.15.0
and Python3.12.13. Cache presence is not an offline resolver/build PASS.

## Paths, Retention And Cleanup

Future create-only lane:
`.maturin/q121-16-5/attempt-001/packet-a-native-qualification-01`.
Future wheel directory:
`.maturin/q121-16-5/attempt-001/native-wheel-packet-a-v1`.
Keep the wheel, source/lock/interpreter/build-output seals, candidate identity,
full command logs/JUnit/node rosters/failures and cleanup under retained custody.
They are not disposable after success.

Only these future scratch roots are eligible for cleanup:

- `.maturin/q121-16-5/attempt-001/scratch/packet-a-native-cargo`
- `.maturin/q121-16-5/attempt-001/scratch/packet-a-native-ffi-tests`
- `.maturin/q121-16-5/attempt-001/scratch/packet-a-native-import`
- `.maturin/q121-16-5/attempt-001/scratch/packet-a-native-pytest`

They are ignored and absent at preparation; recheck all four for canonical
identity/non-symlink/absence at actual entry. Use the shared owner lock and
**host** PID/cwd/fd/maps checks before deleting only inactive reproducible scratch.
Reject unreviewed symlinks; do not follow them. A new cleanup issue is not
permission to relax the guard. Preserve source, Git, all historical/new artifacts,
scientific/private data, archived payloads, old PASS/FAILs, environments and the
offline cache. Fresh staging is required after cleanup; no broad cache sweep.

## Preparation Result And Next Decision

This round is metadata/docs only.1083prior pins and312Rust inputs verified;
55cache entries present, source witness roster reviewed independently, reviewer
closed. No Rust/compiler/maturin invocation, native import, pytest suite, account,
payload decode, staging, environment, scratch or cleanup deletion occurred.
One initial cache-inventory expression failed with a metadata-only `TypeError`;
the corrected read succeeded, both outcomes/costs are retained in machine facts.
It did not touch source, inputs or scientific evidence.

Preparation exit requires JSON/schema/arithmetic/link checks, matching protected
source/artifacts and an empty deletion inventory; see the
[metadata-only cleanup receipt](../../maintenance/Q121_PACKET_A_NATIVE_ADMISSION_CLEANUP.md).
The next approval requested is **G0--G7 under the proposed45m/1800s budget**,
conditional on all prior gates. It is not permission to run public financial
regressions/pilots or move to16.6. Keep G01--G03/native getter ownership and
default/accounting parity HELD until their actual public witnesses pass.
