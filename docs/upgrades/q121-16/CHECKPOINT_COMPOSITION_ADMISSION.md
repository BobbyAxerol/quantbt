# RC10 Supported Checkpoint Composition Admission

20 November 2026 UTC. **REGISTERED_NOT_RUN**. Baseline86a71c2 under
[continuing authority](COMPLETION_EXECUTION_CONTRACT.md),
[remaining owner map](REMAINING_RESET_CANCEL_SOAK_MAP.md#checkpoint-cancel-and-failed-output)
and [guide42.3](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#423-segmentationcheckpoint-equivalence-có-điều-kiện).
This remains16.7; no phase16.8, default, CI or release activation.

## Six Difficult Cuts And Exact Contract

|Cut |Actual supported composition |
|---|---|
|Before funding |Current FullSession integration, same immutable market/economics/caller bytes and suffix fills/fees/funding |
|After primary fill,before hedge feedback |CarrySession internal fork at10 after primary3/10 and before received12; no early hedge knowledge |
|Pending cancel |Internal fork at23 before effective24, including late hedge fill22/working and received commitments; original remaining primary demand survives |
|Accrued interest,before payment |Current CarrySession integration atDAY with accrued100000counts, pending redemption and later payment |
|Expiry,before settlement |Current option integration after official fixing21, before payment25; claim20quote and hedge remain |
|Before report flush |Ready committed FullSession plus an explicit bounded fixture caller codec containing pending normalized rows/publication cursor; not an active engine sink |

There is no new financial callback checkpoint/reset API, durable whole-program
serialization, automatic strategy/Ridge recovery or equity-only continuation.
Unsupported/tentative/poisoned/active-sink contracts must continue to reject.
Compare actual account/carry/postings/received/package/report state and suffix,
not terminal NAV alone. Fork must not mutate parent. Caller report chunks may
differ physically but normalized rows publish exactly once.

The package tape retains the certified tiny primary30000lots and final hedge
30000lots at0.0001BASE, residual27e-9BASE-seconds, original primary30%completion.
Actual fill10, feedback12, hedge16/late22/replacement28, cancel20/effective24
remain unchanged. No price/risk relaxation or future received facts.

## Reuse And Runtime Roster

Historical test definitions/PASS names alone do not establish current binary
dependencies. Build exactly one current engine library offline and compile one
external Rust test harness against the Cargo-emitted exact engine/domain Rlibs.
New test source is `tests/q12116/checkpoint_compositions.rs`, outside `rust/`:
the existing native wheel's full Rust-input manifest stays unchanged. No native
wheel rebuild or final installed-artifact claim is needed for test-only work.

The harness includes the existing immutable integration source in three named
modules; this is reuse of actual test bodies, not a second simulator. Compilation
of other test definitions is not their execution. Execute only ten sealed names:
five original FullSession safety/funding/clock/rejection witnesses, one accrued
interest/redemption witness, one option fixing/claim witness and three new
compositions. Full names and input/source hashes must be sealed before compile.
No optimizer, public financial account, old research study or completed Python
account is replayed. Internal Rust account executions are real tests, not zero
account work or a count inferred from suite totals.

## Gates And Resources

Complete disjoint writers first; then source/negative/architecture gates,
exact current416file Rust-manifest check, one offline engine producer,
structured Cargo-artifact validation and external rustc harness compilation.
Collect the real test listing, prove exact requested names, run each once with
one thread and save complete diagnostics before acceptance. Unknown failures
retain their output and stop; source-only successor must be documented before
requalification. No blind financial/account/optimizer retry.

New hard stop23:00UTC20November; source commands<=180s, compile<=900s/command,
individual test<=120s, cumulative1800command seconds including240custody plus
120planning/publication allowance. This is a new RC10 lane, not an extension or
reset of prior RC09/N04/N05 grants. One worker/numeric thread, sourceRSS512MiB/
compiler-testRSS2GiB, availableRAM>=512MiB, freeinodes>=10000. Scratch<=1GiB,
retained<=96MiB plus16MiBpublication/Git; disk>=5GiB plus whole remaining peak.
Retain exact test executable/Rlibs/logs/failures/source pins; no network,new
environment,dependency install,JIT,benchmark or native-wheel producer.

Cleanup only ignored inactive
`.maturin/q121-16-7/attempt-001/checkpoint-composition-01/scratch` after host
PID/FD/maps, exact inventory and two protected hash passes. Archive authored
test scratch and retain the exact compiler output/inputs needed for reproduction;
never delete source, scientific packets, data/alphas, environments or offline
dependencies. Pin both RC09 terminal receipt and its delta directly. No source
may change during a sealed command; preserve used preimages before successors.
Qualified scope, missing support, original FAILs and costs remain explicit.
