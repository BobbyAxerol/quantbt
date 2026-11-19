# Scoring Calendar Native And Exact-Wheel Admission

19 November 2026 UTC, baseline `269031f`, continuing Q121-16.7/R04 under the
[owner completion contract](COMPLETION_EXECUTION_CONTRACT.md). Follow the
[source contract/report](SCORING_CALENDAR_SOURCE_ADMISSION.md),
[source result](SCORING_CALENDAR_SOURCE_REPORT.md),
[guide15.I](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and existing cleanup/architecture/causality rules. This is not a phase transition.

## Exact Scope And Gates

1. Preserve exact current source/document preimages and parent custody before
   editing. Inspection confirms the authored physical-V1 assertion already checks
   absence of `receipt` correctly; no Rust change is needed. An initially suspected
   extra unwrap was not present. No runtime, schema, accounting or expectation
   amount changes. Preserve the original source-only receipt as originally scoped.
2. Pure-test the finite qualification harness and architecture before compilation.
   Authenticate unchanged producer sources and the preceding standalone-domain
   proof. Requalify806Python nodes with explicit test-file pins: inspection found
   the prior generic seal did not include those test sources. Do not invent their
   historical hashes or relabel the old receipt. Native integration tests remain
   explicitly unexecuted until the actual native library run. Freeze all writers.
3. Offline/locked serial test compilation for the domain, engine and native FFI
   crates. Select only compiler-authenticated library executables, retain them
   losslessly, collect full unique rosters, and execute each once with one test
   thread. Require all 11 domain calendar and nine FFI calendar tests. Full engine
   and FFI library rosters are executed, not substituted by historical counts.
   Link system libpython only into the FFI test binary, not the production wheel.
   Other compiled integration targets are not claimed executed.
4. Only after all units PASS, produce one default-release, offline/locked native
   wheel. Retain complete compiler logs, exact source/tool/dependency hashes and
   producer output seal. No automatic rebuild/retry on failure.
5. Fresh-stage this exact wheel using the existing candidate verifier; check
   RECORD/content/origin, compatible handshake and the new marker/getters/enable
   methods on both scalar/batch cores and outputs. This is zero-account surface
   qualification, not actual-loop, process, public-WFO or installed-core proof.
6. Publish truthful source/native invalidation and measured work/resource results;
   perform two host protected hash passes and exact inactive scratch cleanup.
   Keep wheels, exercised binaries, all FAILs, old accounts and environments.

No Python financial session/account/endpoint invocation, optimizer proposal,
learner fit, old study rerun, financial price decode, install into the primary
environment, network, benchmark, CI, push or release. Native unit account fixtures
are counted as library tests, not public-account qualification. Current R04,
whole-WFO/six-counter coverage and the broader goal remain open.

## Budget

Lane `.maturin/q121-16-7/attempt-001/scoring-calendar-native-01`; parent is the
source lane's final protected delta. Opening23:01UTC19November, hard stop
00:00UTC20November; 1,800 cumulative command seconds including180publication,
900seconds maximum compile/build command,180seconds metadata/test command.
One worker/numeric thread; source RSS512MiB, compiler/native RSS2GiB, RAM
available>=512MiB. Scratch<=3GiB, retained<=128MiB including16MiBpublication;
disk>=5GiB plus the whole remaining forecast, freeinodes>=10,000. Source analysis
<=16MiB; protected/hash/preimage streaming separately<=32GiB/pass. Register exact
sources, libpython/compiler inputs and cleanup inventory before execution.
On failure retain receipt/output/debit and stop, diagnose then register a bounded
successor under existing owner authority; never retry finance or relabel FAIL.

## Source-Identity Harness Successor

The initial pure gate has17PASS/1FAIL and zero compiler/account calls. The reuse
reader incorrectly indexed absolute keys in a seal that also contains relative
paths. Normalize aliases against the repository root, require identical hashes
for aliases and reject conflicts; do not weaken source identity. Retain exact
harness/admission preimages and the original failure. Reuse the17unaffected
assertions only after exact body/helper checks; execute the repaired reuse node
and two new alias controls, then continue compilation only after PASS. No Rust,
finance, budget, deadline or original receipt changes.

## Test-Source Custody Requalification

The alias successor exposed a second missing-key check before compilation:
historical source seals omit the Python test files. Preserve both pure failures
and the declined compile preflight (zero actual compiler/account starts). Pin all
nine actual source-test files explicitly in the new registration, distinguish
806historical executions from current hash-qualified proof, and run those806
source/cold nodes once under the new seal. Reuse only the17unaffected harness
nodes after exact assertion/helper comparisons; execute the three repaired/new
harness controls. Producer Rust/Python stays unchanged. All old costs and
00:00UTCdeadline/1,800second cap remain; no optimizer or account rerun.

## Libtest Log-Join Successor

Actual library runs PASS72domain/697engine/220FFI, including11+9calendar tests.
Cold verification fails only because two existing domain tests print libtest's
` - should panic` suffix while the compiler executable roster lists their base
names. Bind only the standard suffix to an exact roster name, keep all statuses
and reject unknown annotations/names, duplicates, missing or ignored nodes.
Retain the FAIL/log/preimages, test the affected five parser cases plus three
new controls, then audit the original three run logs without executing binaries
again. Reuse unaffected source/harness proof by exact body/dependency identity.
No Rust, binary, amount, default, resource/deadline or financial change; wheel
production remains gated on the repaired cold verifier PASS.
