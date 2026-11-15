# Mode1 Fixed-Request Scorer And Final-Account Diagnosis

15 November2026UTC. Authority: [completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[16.7](../../../upgrade/implement.md#q121-16-7), and detailed
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15).
First main read09:52:54UTC; hardstop10:52:54UTC. This is prospective diagnosis,
not renewal of any expired helper/benchmark/study grant.

## Frozen Work And Meaning

Use the pinned original public Mode1 factory:4096daily BTC bars, its original
account/funding/fee/slippage config, global365D rolling/semi-yearly schedule,
native prepared batch off, scalar endpoint scoring on, reuse off and meta off.
Do not call its optimizer closure. Fix amplitude0.4/period20 before outcomes.
Build the original four folds without optimization. Profile exactly the first
fold IS scorer, first fold forward scorer and an independent full4096-bar
signal-notional final account in each arm: six original account invocations.
The final account uses this fixed signal over the full calendar, not the
historical selected/stitched signal. Therefore these are representative
fixed-request diagnostics, NOT an exact replay of historical60score rows,
NOT WFO outcome evidence and NOT qualified timing samples.

Arms: B0 retained published core1.2.0/native0.4.3 wheels; CURRENT pinned current
core source1.2.1 with the already-qualified native0.4.4 wheel SHA
`e18239bc0f8637ba60c0805f7254e8cc9b73f4c94570ca2149a44807e4145903`.
Do not call CURRENT historical B2. Verify wheel RECORDs, exact package members,
native build/source identity and isolated import origins before accounts.
Record profiler call counts/times, scorer phase counters and complete scalar
reports/final numeric account arrays before assertions; compare money/metrics
between arms. Keep preparation, engine and capture times separate. No inference
of original fill/command/bar work counters from positions or requested lengths.
Full account results use the existing lossless array/header packet codec and
readback:256arrays/256KiBheader/4MiB, with explicit synthetic-fixture/actual-target
provenance, not an invented FinancialReplayOutputCore. No arrays are expanded
into an oversized financial JSON, no field is omitted to fit. Profiling tables
are separate nonfinancial diagnostic evidence within the retained allowance.

## Gates, Custody And Resources

Finish all writers; seal source/tests/admission/factory/artifacts first. Run
zero-account pure and architecture gates, stage/zero-account identity gates,
then each arm's three fixed accounts, then cold cross-arm reconciliation.
Persist a per-account intent before dispatch, result/failure and complete
profile before assertions. Any new failure stops this lane; no account retry,
optimizer, production patch, Rust build, network, CI or release in this grant.
An authenticated direct-target request-core delegate meters attempts before the
FFI dispatch, including setup, and denies optimizer dispatch. Delegation passes
the exact original prepared owner/arguments/results; caught denials cannot
disable it or qualify. These instrumented costs are not latency samples. Each
worker requires its live admitted command and inherited owner descriptor;
CURRENT files must match sealed source, not a newly trusted source inventory.

Lane `.maturin/q121-16-7/attempt-001/mode1-scorer-profile-01`.
Commands<=900s combined, <=180s each, one worker/numeric thread. Source/cold
RSS<=512MiB; account workers<=2GiB; scratch<=192MiB, retained<=32MiB,
disk>=5GiB plus remaining224MiB forecast, >=10000inodes, RAMavailable>=512MiB.
Cleanup inventory: only this lane's four scratch roots (cargo/ffi-tests/import/
pytest). Host PID/FD/maps checks must prove inactive; preserve all source,
wheels, raw outputs/profiles/failures/logs/receipts/env/offline dependencies.
No completed original study/account/timing sample is rerun. Existing latency
thresholds and all INCONCLUSIVE receipts remain unchanged. Required legacy
counters, current Carry whole-study, soak and16.8 remain open.
