# Pending-Dust Rust And Native Qualification Admission

Date: 10 November 2026. Phase: **Q121-16.4**, not16.5.
Status: OWNER_APPROVED_PREPARE_AND_EXECUTE_WHEN_GATES_PASS.

The owner approves Rust tests, a new exact local native build and native
qualification for source commit`ae396bb`. This follows the preserved
[source report](STAGE3_DUST_SOURCE_REPORT.md) and
[narrow design](STAGE3_PENDING_DUST_DESIGN.md). No market pilot, optimizer,
network, CI, push, release or publication is admitted. The five original
financial pilot intents and failed shared packet remain unchanged.

## Scope And Sequential Gates

1. Freeze Rust inputs and run all`quantbt-engine`library/integration tests
   offline/locked, including33new pending classifiers/preflight witnesses.
   Retain failure logs; source-only expectations are not presumed correct.
2. Add bounded public synthetic matcher witnesses for the proved zero shape:
   ordinary/depth repricing, shared pending demand, resource/cancel and current
   fee/rule preflight. Compare integer balances/fees/quantity/events to literal
   independent expectations, not just final NAV. Existing account, risk,
   order, depth, algorithm/package regressions remain mandatory.
3. Build offline non-profiling release native0.4.4 into a **new** artifact
   directory, preserving observation-V2 and all earlier exact artifacts.
   Bind wheel and extension hashes to the successful build/source pins.
4. Stage exact wheel members in a clean private target, verify RECORD/module
   origin/hash/capabilities, then run public tests against that target with no
   installed-native fallback. Source core1.2.1 remains under review; this is not
   a clean installed-core/release certificate.
5. Cold-check resulting synthetic witnesses and source/artifact custody,
   docs/architecture/whitespace; verify host owners then remove only registered
   inactive scratch. Preserve artifacts, logs/JUnit, receipts and all failures.

Only same-contract narrow source/test corrections are allowed after a retained
failure and explicit diagnosis; no automated retry or weakened accounting,
tolerance, fee/margin, capacity, recipe or test assertion. Structural issues
outside this contract stop for review. Any new build after a source correction
gets a new immutable command receipt, not an overwritten PASS.

## Budget And Initial Inventory

One build/financial-test worker, one numeric/Rust-test thread; owned RSS<=2GiB,
scratch<=4GiB, whole-phase retained<=128MiB; incremental retained forecast32MiB.
Disk reserve>=5GiB plus conservative4GiB scratch/build forecast before launch,
available RAM>=512MiB and free inodes>=10,000. Command timeout<=900seconds;
new qualification commands<=1,800seconds aggregate including failed attempts.
These are ceilings, not promises or benchmark targets. Historical budget
303.895158seconds remains separately visible and is not reset; the new grant
does not replenish the old pilot's eight-session counter.

Initial disk13,553,905,664bytes/free inodes6,209,111; RAM available7,174,500,352bytes.
Whole-phase evidence/artifacts approximately98MiB; existing`rust/target`487MiB
is not a cleanup target or a newly measured build-speed baseline. Recheck all
limits at each launch. Use offline cached dependencies and the existing venv;
no environment replacement or package installation in site-packages.

## Exact Inventory

Retained lane: `.maturin/q121-16-4/attempt-001/pending-dust-native/`.
New wheel directory: `.maturin/q121-16-4/attempt-001/native-wheel-pending-dust/`.
New candidate receipt: `.maturin/q121-16-4/attempt-001/native-candidate-pending-dust.json`.
Registered reproducible cleanup roots only:

- `.maturin/q121-16-4/attempt-001/scratch/pending-dust-cargo`
- `.maturin/q121-16-4/attempt-001/scratch/pending-dust-import`
- `.maturin/q121-16-4/attempt-001/scratch/pending-dust-pytest`

No deletion is needed before launch: these roots are new; existing old staging
is absent. Cleanup must use host PID/FD/maps/cwd checks and preserve current
source, raw data, original artifacts/receipts, exact new wheel and all logs.
Report actual disk deltas, not directory-size-based recovery claims.

## Claim Boundary

Native tests use small public synthetic financial fixtures; they are not new
real-market campaign pilots and cannot rehabilitate the failed shared packet.
Full shared base/adverse family/generic acceptance still needs **four fresh
accounts** under a separately approved successor grant after qualification.
The package factor/adverse pending-submission diagnostic remains fail-closed;
this admission does not broaden its semantics or claim full-guide PASS.
