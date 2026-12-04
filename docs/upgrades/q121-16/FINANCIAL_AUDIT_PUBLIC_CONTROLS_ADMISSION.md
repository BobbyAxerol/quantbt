# Public Financial Audit Controls: Admission

22 November 2026 UTC; source baseline `34beab0`. Continuing Q121-16.7 EXM-04/06
under the [owner completion contract](COMPLETION_EXECUTION_CONTRACT.md).
Read [guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan),
[ownership](../../architecture/execution-plan.md) and
[cleanup](../../BUILD_TEST_CLEANUP.md). No new phase, default promotion or release.

## Scope And Gates

Use the exact qualified native0.4.4 wheel with SHA256
`842aa2c950f91881c421ea73874ff02b040d1c2e318eab3191e64524b3d61f50`,
API0.4/ABI0.5 and the explicit `financial_outcome_audit_v1` capability.
Fresh isolated staging, full RECORD/origin/handshake checks before any account.
No Rust/source economics change, producer build, optimizer, external data,
private alpha, CI or publication in this lane.

Twelve tiny public controls are registered before outcomes: legacy/audited
roundtrip and score retention; partial reduction/open residual; reversal;
recorded correction/fees; missing FX; static orders and matched no-op feedback;
carry funding; a retained execution failure; and a capture-capacity failure.
Builders, complete expected amounts/units, source-derived failure reasons and
request identities are frozen in the runtime plan before dispatch. Invalid or
unsupported fixtures must fail preparation, not silently become another case.
Each control can consume at most one financial invocation. No automatic retry
of a completed or interrupted account. Page/ownership reads never execute again.

Before finance: review closed writers; seal all harness/source/artifact inputs;
pure input, output-custody and negative tests; architecture; stage; then
zero-account constructors/handshake and exact request plan. Run serially only
after all prior gates PASS. Capture all original native facts and any original
exception/retained owner before adaptation/assertions. Public `full_report` and
`show_metrics` must agree where a public result exists. Expected invalid NAV,
failed execution and partial capture keep distinct dispositions, never zero NAV
or successful action completion. No account replay to recover a consumer error.

## Output And Resources

One financial/test worker and one numeric thread. Fresh maximum1800 command
seconds including failed attempts; controls<=120seconds each, source commands
<=180seconds; hard stop22November10:00UTC. Reserve360seconds for exit custody.
RSS512MiB source/cold,2GiB runtime; RAM available>=512MiB. Scratch<=256MiB;
retained<=96MiB plus16MiB publication. Disk>=5GiB plus the entire remaining
scratch/retained/publication forecast; inodes>=10000. This is a correctness
campaign, not a timing/speedup benchmark.

Existing native packet caps remain256arrays/256KiBheader/4MiB; financial JSON
256KiB and public JSON2MiB. Explicit audit methods are drained separately and
losslessly: <=256pages,4096rows total,<=256KiB per page and<=2MiB aggregate JSON.
No clipping, dropped field/audit or budget expansion after seeing outcomes.
Persist an oversized output/failure before stopping. These bounded measured
outputs are not a universal source-static bound. Page owner/generation, cursor,
declared total, exact section membership and horizon must reconcile. Missing
groups remain partial, not complete empty populations.

## Custody And Reporting

Lane `.maturin/q121-16-7/attempt-001/financial-audit-public-controls-01`.
Parent is the native qualification's authenticated final protected delta and
terminal. Save the genuine plan preimage before edits; source pin changes must
be explicitly reconciled, not waived. Final exit requires two full inherited
hash passes and host PID/FD/maps checks; unlink only exact ignored inactive
scratch, handling internal links without following them and preserving shared
hardlink evidence. Keep all source, logs, receipts/FAILs, exact distributions,
private data/alphas, active environment and required offline dependencies.

Persist qualified counts and actual invocations separately, complete cold
readback/account arithmetic, field/currency/fee/correction and ownership results,
actual resource cost and cleanup receipt before a local commit. Public audit
capture does not certify a financial executed-outcome producer, closed-action
win rate, family-factory V2 support, whole Q121-16.7/16.8 or venue calibration.
