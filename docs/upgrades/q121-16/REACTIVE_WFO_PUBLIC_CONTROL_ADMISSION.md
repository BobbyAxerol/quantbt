# Reactive WFO: Matched Public Controls On The Exact Native Artifact

18 November 2026 UTC, baseline `8633f74`; existing Q121-16.7 completion authority,
not a new research phase or release grant. Prior turn PROGRESS: shared source
wiring/636 tests committed. Read the [phase](../../../upgrade/implement.md#q121-16-7),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan),
[completion contract](COMPLETION_EXECUTION_CONTRACT.md), source-capture report,
ownership/WFO ADRs and cleanup. Keep every original FAIL/unknown/INCONCLUSIVE.

## Fixed Inputs And Roster

Reuse the public synthetic fixture from `tests/test_phase76_reactive_wfo.py`:
180 UTC daily OHLCV/funding observations from 2024-01-01, next-open market entry
and exit after four bars, one unit, original fee/funding/slippage/economics.
Use its endpoint and Mode1/Mode4 config unchanged: 45D rolling IS, monthly OOS
from March, reset-flat accounts, two IS subperiods, seed17, 365 annualization.
Fixed params `direction=1.0`; `optuna_trials=0`, no param ranges, proposal,
model fit or threshold tuning. This is technical synthetic conformance, not
economic robustness, a replacement long study or an independent OOS claim.

Eight normal public calls: Mode1/Mode4 x scalar/process x capture off/on. Source
predicts four folds and 12/16 disjoint financial windows per Mode1/Mode4 call,
112 total. Off/on use identical source/recipe/params/account/horizon. Register
four further calls: scalar/process x off/on with a sentinel callback failure
on the first IS account. Expected total 116 native execution intents, hard cap
128, at most 12 public calls; no retries/replacements. Actual account starts
remain a separate native observation, never inferred from these intentions.

Start with the scalar Mode4 off/on pair after all preparation gates, measure
actual output and whole remaining cost before the other ten calls. Freeze all
request identities before the first financial call; no outcome-driven retuning.
New unknown failure persists all evidence and stops for cold diagnosis.
The exact intentional sentinel error is an expected negative witness, not an
unknown error or permission to retry an account.

## Artifact, Capture And Verification

Reuse one exact wheel, no rebuild: SHA256
`12f857650c8f7ed8ec3e65e5c559fd140425992019c3300cfd15decb22b2b4f9`, ELF
`2d2fe5ef8ca13b0f4edd86c1d0c429836c8b355de37d74329c34d834b7d461a3`.
Its metadata shows only 6,199,311 bytes of staged package members. Verify
build/source/RECORD, fresh staging, current core origin, exact ELF/handshake,
capabilities and one OS thread before accounts. Do not modify site-packages.

Instrument the existing original `consume_reactive_output` boundary solely to
debit before each original delegation and persist full native outputs before
adaptation/assertions. Preserve per-process append order and source PIDs;
parent/child are not double-counted executions. Save failed intent/available
capture/exception custody before assertions. Do not execute a second account,
retry consume, replace the kernel or edit raw output. Persist complete public
returns and source/reactive/plan snapshots before parity reduction/rendering.

Compare all native fields exactly except an explicit source-grounded root
performance-timing allowlist and the additional `physical_work` sidecar. Compare
The source-grounded timing list is `python_callback_ns`, `context_projection_ns`,
`command_ingest_ns`, `engine_ns`, `result_materialization_ns`,
`callback_plan_compile_ns` and `callback_lookup_ns`; only root keys are excluded.
all financial arrays, command/fill traces, score rows, selected params and fold
account paths unchanged; dtype/shape/float bits are not normalized. Source-native
counter identities/steps/commands/fills/callbacks remain disjoint, measured only
from their real owner. Reducer observations are not relabeled scored bars.
Intentional error witnesses preserve the sentinel cause and available prefixes;
unknown/censored work stays unknown. No speedup claim from this instrumented run.

Current precomputed/reuse/cold-OOS joins remain explicitly unqualified; these
controls must not change their disposition to whole-WFO PASS. Meta-mature,
remaining batch/selection routes and broader owner/performance qualification
remain required separately. Do not repeat completed alpha research studies.

## Admission And Resources

Main owns controller/worker/packets/tests; one delegated sidecar may author only
the pure encoded-payload oracle and its tests. Close writers before source seal.
Preparation: source/codec/oracle/negative tests and architecture before staging;
zero-account exact-wheel startup before financial launch. At most 600 source
command seconds, at most 120s/source command. Runtime at most 120s/public call,
1,200s commands total including source/failures, plus 180s final-custody allowance;
hard stop 13:00 UTC today. Fresh grant, no expired scope/deadline reset.

One financial worker/numeric thread, RSS at most 2 GiB including fork descendants;
source/cold at most 512 MiB, available RAM at least 512 MiB. Retained at most
8 MiB, scratch at most 8 MiB, combined at most 16 MiB, plus 8 MiB Git/publication
forecast. Reserve at least 5 GiB plus the whole remaining admitted allocation.
Native output cap remains 256 arrays/256 KiB JSON/4 MiB numeric bytes per leaf;
public local binary return at most 2 MiB, lossless retained before cap assertion.
Overflow/partial/error data are retained and stop; no truncation or hidden audit
loss. Measured pilot forecast must fit before the remaining roster.

Disposable inventory is only
`.maturin/q121-16-7/attempt-001/reactive-wfo-public-controls-01/scratch`.
Parent custody is source lane `reactive-wfo-source-01/final-protected-delta.json`;
preserve exact source/current-document preimages before changes. Host PID/cwd/
FD/maps, protected hash checks and explicit cleanup receipt before commit.
At most two full custody hash passes, 32 GiB/pass, no financial/price-body
application decode during cleanup. No new data/private alpha, environment,
native/core build, benchmark, network, CI, push or release.

## Premutation Capacity Correction

The first initialization assertion stopped before the lane directory, staging
or any account existed. At 11:22 UTC the filesystem had 5,397,757,952 free bytes:
the original 32 MiB forecast did not fit above the unchanged 5 GiB reserve.
Register a smaller 24 MiB peak before creating the lane: 8 MiB retained,
8 MiB scratch and 8 MiB publication/Git. Lossless compression and parent-linked
custody avoid repeating full manifests; staged native members require only
6,199,311 bytes. This is a prospective storage reduction, not a cap waiver,
deletion of evidence or accounting/output change. Preserve that prelaunch FAIL
in initialization; actual pilot sizes must support the remaining roster.
