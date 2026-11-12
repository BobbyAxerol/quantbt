# N13 Cold Oracle Successor Report

12 November 2026, Asia/Saigon. **N13 cold qualification PASS; broad regression
PARTIAL with a retained harness guard failure. Q121-16.5 remains OPEN.**
[Registration](FX_N13_SUCCESSOR_REGISTRATION.md),
[machine facts](fx_n13_successor_result.json),
[cleanup](../../maintenance/Q121_16_5_FX_N13_SUCCESSOR_CLEANUP.md) and
[next guard proposal](FX_REGRESSION_GUARD_SUCCESSOR_PROPOSAL.md).

## Scope And Change

The frozen capital payload remains `(0,-1,0,700)`:700quote counts leave
account0for an external destination. The fixture variable is renamed from
deposit to withdrawal; input, fee, margin, clocks and native code do not change.
The N13 assertions now use one shared cold/live encoded-packet checker.

Its independent arithmetic expects100000-700=99300, with posting counts
`[100000,99300]`. It checks exact balances, source/operation/clock metadata,
capital flow, accepted prior operation, retained FX IDs/clocks/trace, zero new
orders/fills and valid physical/known package residuals. Factor tolerance stays
1e-12; money has no tolerance. Deposit controls independently expect100700.
Jointly corrupting prefix and partial cannot pass by equality alone.

## Executed Gates

| Gate | Actual outcome |
|---|---|
| Source seal |1380inputs; original1164pins/production+Rust inventories unchanged |
| Pure contracts |248PASS,0fail/error/skip; includes197independent N13 oracle cases |
| Cold N13 |PASS on five authenticated saved JSON packets;0native imports/new-control accounts |
| Exact wheel stage/identity |PASS, same native0.4.4wheel/API0.4/ABI0.5/FXschema1 |
| Broad regression |2816collected;2709PASS,1harnessFAIL,106NOT_RUN |
| Architecture execution |NOT_RUN_PREDECESSOR_FAILED |
| Host cleanup |PASS,145PIDs/1416protected files,0busy/mismatch |

The42actual FX control PASS witnesses are reused, not rerun. N13 adds a **new
cold assertion qualification of actual saved outputs**, not a new native pytest
PASS. The old N13FAIL and all earlier failures remain immutable; the missing
historical owner output is not reconstructed. Bounded-control attempts remain
45/64, with0additional bounded-control accounts. Broad legacy regression invokes
native cases separately; its account-call count is NOT_INSTRUMENTED, not zero.

## N13 Saved-Packet Proof

Committed7253813facts/source/JUnit/result pins authenticate the prefix request
at19and failed-event request at30. Their capital operation remains500at
economic/available5, amount700. Prefix returned normally; the second call
raised the registered generated-order causal-batch error with a saved partial.
The independent snapshot equals both separately captured results.

The full shared checker passes: prefixCOMPLETE/partialINCOMPLETE, failure10020,
one accepted operation and last committed500, cash99300/base1, exact posting
and capital-flow rows, unchanged positive FX authority10010and carry trace.
Both native/client package physical and known residuals remain1.0; no generated
order/fill survives. No account, alpha, optimizer or policy was rerun.

This certifies exposed financial/FX/package behavior. Positive public financial
checkpoint/fork/reset and internal emission/version-map equality are not exposed
by this interface and remain separately limited; the cold proof does not invent
those fields or replace the historical Rust witnesses.

## Regression Failure: Directory Traversal Misclassified

The first failure is
`test_fxoutput_ledger.py::test_golden_separate_principal_and_fee_preserve_all_posting_ordinals`.
Its synthetic packet writer uses the existing descriptor-based safe directory
walk in `campaign164_store.directory`: `os.open(part, O_DIRECTORY|O_NOFOLLOW,
dir_fd=fd)`. The audit event supplies `('.maturin',None,720896)`, but the current
consumer resolves that relative name against cwd rather than its directory FD
and blocks it as an old retained payload access.

The rejection happens while traversing to this run's registered pytest scratch,
before the ledger assertions or payload write. This is an identified harness
guard/integration failure, not evidence of a financial mismatch or an attempted
read of historical market payloads. No actual unauthorized market read was
demonstrated. Source, inputs and expected financial values were not changed in
response; execution stopped without retry. Architecture did not run afterwards.

2709unique regression cases have complete PASS reports. Of107remaining cases,
one failed at the guard and106were not run. They belong to the existing cold
ledger/output-bound/guard test files. A successor must authenticate/reuse those
2709PASS nodes and execute only the remaining107, not rerun native accounts or
change economics. The guard must retain file-read denial, not allow all of
`.maturin` merely to make the test green.

## Resources And Custody

Five execution commands total54.365784s; the regression command took46.416221s
(pytest42.62s). Peak sampled owned RSS876396544B, scratch9457664B. Neither
resource nor time cap caused the stop. Cleanup's cumulative ledger542.319002s
includes485.817691s carried from earlier rounds; final cold/static/metadata
charges are recorded separately in the machine facts under the same1800s cap.

Only `scratch/fx-n13-import` and `scratch/fx-n13-pytest` were removed after host
PID/cwd/FD/maps/owner checks. Observed free-space gain9990144B, scratch0;
post-cleanup free12305846272B. All historical/current failures, logs/JUnit,
source/request/result pins, exact wheel and private data/envs remain. Reviewer
closed; no services stopped and no running child command remains.

Six source/model cases and actual full-output/error bounds remainHELD/UNKNOWN.
Local source-core/exact-native qualification does not certify installed core
wheels, fleet CPython/OS, observed calibration or public PyPI. No Rust rebuild/
retest, market pilot, retained market/checkpoint decode, HTTP, optimizer,16.6,
CI,push or release occurred.
