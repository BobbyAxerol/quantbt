# Frozen Snapshot Extraction Compatibility Admission

21 November 2026 UTC. **REGISTERED_NOT_RUN**, baseline `05d43bf`.
Q121-16.7/R07 under the [completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[plan](../../../upgrade/implement.md#q121-16-7),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-42).
Parent is the completed expected-failure terminal/delta. Five document and seven
Rust source/test preimages were genuinely captured before edits.

## Contract And Exact Scope

Locked PyO3 0.29 currently supplies implicit owned `FromPyObject` for Clone
pyclasses. Preserve that compatibility with explicit `from_py_object` on five
frozen snapshots: signal/target WFO, actual-work batch, financial actual work
and financial bar-controller work. Three share immutable Arc payloads; two
copy scalar snapshot values. Existing explicit `skip_from_py_object` classes,
mutable captures/runtime owners, field schemas, Python methods and defaults
remain unchanged. Do not confuse Rust extraction with Python copy/pickle.

Only the five pyclass annotations may change production Rust behavior, to an
equivalent explicit extraction implementation. Add focused tests in the existing
signal/batch test files and appended cfg(test) blocks in the two scalar files.
No accounting, orders, price/risk/margin, clocks, RNG, metric, sampler or Ridge
changes. No new endpoint/capability/schema or package-version bump.

Tests must directly exercise owned/shared-borrow extraction, three Arc pointer
identities/refcounts/final Weak release, scalar/optional-field independence,
wrong dictionary/wrapper rejection and actual output/getter compatibility.
Use authored snapshot/probe fixtures, not another account/optimizer study.
Keep all original test bodies unchanged. Independent review and exact preimage
comparison must establish the limited production delta before compilation.

## Gated Execution

1. Pure source/negative/invalidation tests and architecture; all writers closed.
2. Offline current FFI test compilation, libpython linkage only for the test
   executable; preserve the exact compiler-derived binary/hash.
3. Five named extraction witnesses, then full affected FFI library regression.
   Rust unit fixtures may execute internal engines; do not report test totals
   as accounts or claim zero internal finance from a Python-account count.
4. One offline default release wheel only after tests PASS; seal outputs, verify
   RECORD/build linkage/origin/API0.4/ABI0.5/native0.4.4 and existing class/capability
   surfaces. No financial execute/session method from Python.
5. Complete report/docs/source invalidation, host PID/FD/maps, two protected hash
   passes, exact archived compiler/staging scratch cleanup and local commit.

Old exact wheels/receipts remain historical, not rewritten as new-binary PASS.
Accounting-source invariance permits scoped evidence reuse, not blanket final
installed or performance qualification. Later16.8 owns the complete pair.

## Budget And Custody

One worker/numeric thread; source RSS<=512MiB, compiler/native<=2GiB; scratch
<=4GiB, new retained<=256MiB plus16MiB publication/Git. Preserve exact wheel and
test executable; no truncation or evidence deletion to fit. Keep RAM available
>=512MiB, 10,000 free inodes and disk>=5GiB plus the entire remaining peak.
Command cap3,600seconds including120metadata/360final custody; source commands
<=180seconds, compile/build<=900seconds each. The inherited command controller's
stricter1,800second admission also applies where reached. Hardstop03:30UTC on
21November, no deadline/budget reset after failure.

Only ignored inactive `snapshot-clone-policy-01/scratch` is disposable after
archive/readback and owner checks. Source/data/alphas/all original packets,
FAILs/logs/artifacts, primary environments and offline dependency cache remain.
No Python financial account, optimizer, model fit, JIT, network, CI/push/release,
scope waiver or default promotion. New errors stop and require documented
narrow recovery under the owner's existing auto-approval.

## Final Publication Admission

After native/cold PASS, add and source-test the publisher before mutation.
Genuine baseline preimages authorize only the five document/seven Rust paths.
Preserve/read back the exact exercised test executable archive and wheel;
inventory/hash reproducible compiler/staging files rather than archive all
Cargo intermediates. Host PID/FD/maps, ignored/internal-link checks and two
full inherited protected hash passes precede the terminal receipt. Publication
retains the existing360second/512MiB cap and charges every failure/command.
This does not change production, finance, output/resource caps or deadlines.
Whole-workspace Rust format is not certified by this lane and remains required
before the final16.8source/artifact handoff.
