# FX Native Qualification Admission

12 November 2026, Asia/Saigon.
**PREPARED_ONLY / EXECUTION_NOT_AUTHORIZED / Q121-16.5_OPEN.**
Owner approves preparing this admission, not running Cargo, builds, staging,
native imports or accounts. Market pilots and derived-checkpoint decode remain
separate grants. No Q121-16.6, network, optimizer, CI, push or release.

## Goal And Source Boundary

Qualify `financial_fx_invalidation_v1` on exact core1.2.1/native0.4.4,
API0.4/coreABI0.5, using the existing financial request/carry/account authority.
Baseline runtime source is local commit `bde7438`. See
[source report](FX_OUTPUT_SOURCE_REPORT.md),
[frozen semantics](FX_INVALIDATION_AND_OUTPUT_DESIGN.md),
[acceptance roster](FX_NATIVE_ACCEPTANCE_PLAN.md),
[inventory](fx_native_admission_result.json) and
[phase/linked guides](../../../upgrade/implement.md#q121-16-5).

393pure cases/9subtests are historical current-source evidence, not Rust or
native acceptance.16new Rust functions remain NOT_RUN. The old exact wheel
`b9615a853a8345dc1ce0794e1a940658942fb6af46303a00e01782198b19ae0b`
remains protected historical evidence; it lacks this new source qualification.
Version0.4.4 alone must never select that old artifact for the new feature.
This preparation reads source/plain metadata and cache/file identities only;
it does not open/decode raw, normalized, checkpoint or account payloads.

## Preparation Budget And Inventory

Current approval covers source/plain-JSON/stat inventory and documentation
checks only: <=90s cumulative verifier/check commands, one metadata worker,
RSS<=512MiB, new metadata<=2MiB, whole phase nonraw<=96MiB, free disk>=5GiB
+512MiB and available RAM>=512MiB. No Cargo, compiler or maturin invocation,
native import, pytest, account, archive/wheel extraction or payload read.
Offline cache presence is checked by filename/stat, not crate execution or
archive decoding. Hash source/build inputs and plain receipts only.

Create-only retained preparation lane:
`.maturin/q121-16-5/attempt-001/fx-native-admission-01`.
No disposable scratch, staging, environment or owned background worker is
created. Cleanup is metadata-only with zero planned deletions; close the
read-only reviewer and verify source/historical file identities at exit.
Do not claim host-wide inactivity, encoded-payload integrity or reclaimed
space from this limited inventory. See
[preparation exit](../../maintenance/Q121_16_5_FX_NATIVE_ADMISSION_CLEANUP.md).

## Execution Sequence

| Gate | Required work after a separate execution approval | Stop condition |
|---|---|---|
| G0 Registration | Implement/seal the narrow qualification context and synthetic public tests against this roster; reuse owner/resource/RECORD primitives, not old16.4paths/globals. Pure-test launcher state, inherited context, wrong source/artifact, output seal and failure custody before Cargo. | Missing harness, changed source, incomplete roster or unapproved operation blocks launch. |
| G1 Offline Rust | Run engine tests once, including all16named FX witnesses, then six dependent crates. Explicit1test thread/build job; no ignored/missing new witness or nonzero test exit may pass. | Compile/test failure retains intent/log; no automatic retry or build continuation. |
| G2 Build And Seal | Fresh offline/locked non-profiling release, default feature set, current interpreter. Seal wheel SHA256 and complete Rust/lock/build inputs in the build-completion receipt. | Output absent/multiple/reused/changed, unknown feature flags, failed source or budget check blocks staging. |
| G3 Exact Wheel | Bounded RECORD/METADATA/member checks; fresh isolated target outside site-packages. Verify actual loaded extension path/hash, core origin/version, descriptor/API/ABI, FX capability/schema and read-only getters before any synthetic account. | Wrong origin/extension/hash/capability fails; no installed/old-wheel/Python fallback. |
| G4 FX Public Controls | Execute the registered synthetic compiled/public controls, including actual queued feedback and retention/history/ownership. Save available output before assertions, charge all calls/failures. | Helper-only coverage does not pass a public/transport row; missing output or skipped row blocks. |
| G5 Regression | Existing financial/carry/product/risk/order/liquidity/algorithm/package/family/funding-clock suites, plus current pure transport/oracle/output tests as needed. Known99,200carry and premium risk-price/fee controls remain literal. | No tolerance/oracle/fee/margin/clock relaxation, skip-to-green or scope substitution. |
| G6 Cold Exit | Independently reconcile named results, source/lock/wheel/RECORD/loaded identity, resources, diagnostics and ownership. Host-verified cleanup even on failure. | Qualification only passes when source, artifact, tests and operational custody all reconcile. |

G0 is planned implementation, **not an existing runnable Q121-16.5 harness**.
The current `riskprice164` context and `dust164_candidate` contain historical
lane/source assumptions; invoking them with new paths is not a valid successor.
Implement explicit validated context/parameters in the execution grant, retain
the old defaults and test them. Do not mutate globals to evade source checks.
Before execution, replace any planned target with its real path/hash/roster,
seal it, and check that no runtime source changed after `bde7438` except an
owner-approved correction. A new production issue stops and is reported first.

## Proposed Commands, Not Executed

The bounded controller must own these child commands and persist their entry,
source pins, exact argv/environment, terminal outcome and remaining budget.
Only commands from the sealed roster may run; no free-form shell or auto retry.

```text
cargo test --offline --locked --manifest-path rust/Cargo.toml -p quantbt-engine -- --test-threads=1
cargo test --offline --locked --manifest-path rust/Cargo.toml -p quantbt-domain -p quantbt-execution -p quantbt-strategy-ir -p quantbt-batch -p quantbt-portfolio -p quantbt-package -- --test-threads=1
/root/bobby/pool_alpha/.venv/bin/python -m maturin build --offline --locked --release --manifest-path rust/native_event/Cargo.toml --interpreter /root/bobby/pool_alpha/.venv/bin/python --out .maturin/q121-16-5/attempt-001/native-wheel-fx-v1
```

Run the whole engine suite once; do not first replay the16functions separately
and then count them twice. Verify those16actual names/results inside the engine
output. Historical564/82test counts are context, not a promise of the current
count. Do not run `cargo test -p quantbt-native` as a substitute for the loaded
PyO3 extension proof. Python targets/rosters and exact staging/identity commands
are bound in G0 before launch; no nonexistent command is advertised as ready.

Reuse one fresh `CARGO_TARGET_DIR` across these commands, one worker/job/thread,
`CARGO_INCREMENTAL=0`, `CARGO_NET_OFFLINE=true`, matching`PYO3_PYTHON`, empty
Rust flags/encoded flags/rustdoc flags and scrubbed conflicting Q121/QuantBT/
Python/pytest settings. Preserve native default features; reject profiling,
all-features or silent no-default-features. Set all numeric pools to1. Record
the actual toolchain and environment whitelist; no credentials in receipts.
Source/lock/cache presence is not proof the offline resolver/build will pass.

## Proposed Execution Budget

These caps are **submitted for the next approval**, not activated here.

| Resource | Limit / condition |
|---|---|
| Runtime | <=900s/command and <=1800s total, including failed attempts, preparation, metadata and cleanup |
| CPU | One financial/qualification worker, one build job, one Rust test/numeric thread; no background queue |
| Memory | Owned process-tree RSS<=2GiB; RAM available>=512MiB |
| Temporary disk | Aggregate scratch<=4GiB; no environment rebuild or dependency download |
| Disk entry | Free>=5GiB reserve +4GiB scratch headroom +16MiB new retained forecast |
| During execution | Preserve>=5GiB free,>=10,000free inodes; stop before a measured guard breach |
| Retention | New qualification lane<=16MiB; whole16.5nonraw<=96MiB, including all previous lanes |
| Artifact budget | Exactly one new wheel<=4MiB; sealed wheel is retained, not disposable scratch |
| Expanded wheel | <=64MiB, unique safe members, one extension, complete RECORD coverage |
| Test outputs | Keep logs/JUnit/trace/counters/pins/failures; no truncation/deletion to make limits green |

At preparation inventory: disk12,451,356,672B, free inodes6,203,956,
availableRAM7,726,112,768B. Recheck immediately before every command; these
numbers are not a reservation. Historical build221.217327s, engine100.872073s,
dependent17.412065s and scratch peak1,951,571,968B justify a bounded serial
attempt, not an ETA guarantee or speedup claim. The proposed4GiBheadroom is
deliberately above that old measured peak; no fast/cached build is assumed.
Prior read556.990146440/600s, decode debit1,806,944,841B and source commands/
static44.627628s remain in their own historical ledgers, never reset.

## Paths And Cleanup Inventory

Future retained lane:
`.maturin/q121-16-5/attempt-001/fx-native-qualification-01`.
Wheel directory: `.maturin/q121-16-5/attempt-001/native-wheel-fx-v1`.
Candidate receipt: `.maturin/q121-16-5/attempt-001/native-candidate-fx-v1.json`.

Only these future disposable roots are registered:

- `.maturin/q121-16-5/attempt-001/scratch/fx-native-cargo`
- `.maturin/q121-16-5/attempt-001/scratch/fx-native-import`
- `.maturin/q121-16-5/attempt-001/scratch/fx-native-pytest`

All must initially be absent, canonical/ignored and not symlinks. Do not create
them during admission preparation. Later use host PID/cwd/FD/maps checks and the
existing shared owner lock before removing only these inactive reproducible
roots. Preserve source/Git, all old/new wheels/receipts/logs/JUnit, failed
packets/data/checkpoints/private alphas, active envs and offline dependency
cache. Cleaned staging requires fresh verified installation, never blind reuse.
No broad Docker/cache/git cleanup, process killing or data deletion is granted.

## Interpretation And Exit

Preparation metadata check completed in0.594321s, peakRSS23,752,704B:
1,164current source pins unchanged,305Rust/build inputs sealed (including
Cargo.lock/native pyproject/README),55locked registry packages present in
archive and extracted cache. No compiler/maturin/native command was executed.
540historical file stat identities matched; encoded payloads were not opened.
Fresh execution/staging/scratch paths are absent and ignored. At that capture,
free disk12,437,794,816B, availableRAM7,842,340,864B and phase nonraw33,558,528B.
See machine inventory for exact clocks, hashes and terminal static-check receipt.

Native qualification includes bounded **synthetic conformance test accounts**,
not the six real-source market pilots. Their input/call roster and caps must be
registered before execution; legacy-suite calls are charged/reported separately,
not misrepresented as a handful of new account calls. No long economic study.

Even a future PASS here would leave actual full-output bounds, derived
cause/key/density/source-fill joins, observed task/fill support and calibration
separately gated. Source descriptors remainHELD; strict observed admission0/6.
No4MiBcap raise, output truncation, invented source sequence, alternate FX/
accounting engine, or inferred phase/full-guide/release PASS.

Preparation exit: current pins/artifact metadata and resource inventory,
closed read-only reviewer, docs/architecture/static checks, explicit zero new
Rust/native/build/account/decode work and a metadata-only cleanup receipt.
The next requested approval is G0implementation followed by G1..G6 only when
its gates pass, within the submitted caps. Pilot/decode remain separate.
