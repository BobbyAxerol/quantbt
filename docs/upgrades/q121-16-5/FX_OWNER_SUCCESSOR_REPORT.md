# FX Owner Capture Successor Report

12 November 2026, Asia/Saigon. **Encoder repair PASS; qualification stops at
N13 oracle failure. Q121-16.5 remains OPEN.**
[Registration](FX_OWNER_SUCCESSOR_REGISTRATION.md),
[machine facts](fx_owner_successor_result.json),
[cleanup](../../maintenance/Q121_16_5_FX_OWNER_SUCCESSOR_CLEANUP.md) and
[next narrow proposal](FX_N13_COLD_ORACLE_SUCCESSOR_PROPOSAL.md).

## What Changed

Only the synthetic qualification harness/test capture changed. The explicit
`invoke_owner` path records opaque constructor return/type and a pending
financial-result obligation without touching legacy getters. The owner test
then stores its actual terminal result and repeated owned buffers before
assertions. Ordinary financial encoding retains arrays/maps and getter errors;
unsupported empty objects now raise rather than silently record empty fields.
No constructor input, expected amount, timing, native code or accounting changed.

Cold approved-diff comparison verifies unchanged snapshot/directory functions,
the exact bounded invocation/encoder changes and all23retained JSON packets.
Published915fc57facts, source/input/output/JUnit and predecessor pins authenticate
reuse. Old missing owner output remains missing; it was not reconstructed or
promoted. The new owner runs once, under a fresh context and scratch roots.

## Executed Evidence

| Gate | Actual outcome |
|---|---|
| Source seal |1376inputs; original1164pins and production/Rust inventories unchanged |
| Pure harness/ownership |50PASS,0fail/error/skip |
| Native-denied collection |43cases:24public+19package;0native imports/account calls |
| Exact wheel staging/loaded identity |PASS, same retained0.4.4wheel/API0.4/ABI0.5/FXschema1 |
| Remaining actual public/package |19PASS,1FAIL: ownerPASS+18packagePASS; N13fails |
| Prior public evidence |23PASS reused cold, not rerun |
| Combined named roster |42unique casesPASS out of43registered;1N13FAIL retained |
| Broad regression/architecture execution |NOT_RUN_PREDECESSOR_FAILED |
| Host cleanup |PASS,147PIDs/1460protected files,0busy/mismatch |

The new21attempts returned20outputs and1expected exception/partial packet.
Previous24attempts remain charged:45/64cumulative new-control attempts. These
are invocation counts, not fills or independent test counts. Legacy regression
invocations were not instrumented and regression did not run in this successor.
Opaque owner construction itself does not count as terminal/accounting success.

Owner decisions were received at4,5,31,49. Actual repeated terminal NAV1000.96,
quote89996counts/base1, FX getter schema and independent read-only buffers pass.
Legacy reset/checkpoint correctly reject financial owners; positive public
checkpoint/fork/reset support remains unclaimed.

The18package PASS cases cover delayed old positive/missing receive authority,
new restore, no-op direct/derived authority, native/client full-risk updates,
displayUSD/riskEUR denominator dependencies and direct-share tombstones. These
tiny synthetic controls do not certify every parent/package combination.

## N13: Exact Failure And Cold Diagnosis

At `test_fxnative165_packages.py:232`, the oracle expects100700quote counts,
but both saved committed-prefix and failed-event partial have99300. The frozen
fixture calls its operation `deposit` while submitting capital payload
`(0,-1,0,700)`: account0to external, currency0,700counts. Existing ingress maps
`-1`to no account, and the capital engine spends from `from` before crediting
`to`. Thus the correct arithmetic for this unchanged input is:

`100000 - 700 = 99300`, not `100000 + 700 = 100700`.

Saved capital flow is `[500,5,0,-1,0,700]`; posting counts are
`[100000,99300]`. This independently explains the mismatch without changing raw
data, expected values, source or running another account.

The expected scheduling error was reached at operation10020. Prefix is
COMPLETE; partial is INCOMPLETE. Both retain one accepted operation, last
committed operation500, and identical balance keys/counts, posting metadata/
counts, capital flows, FX validity IDs/metadata and carry trace. These are cold
comparisons of saved facts, **not a retroactive PASS for the failing test**.
The remaining original assertions were not reached after the first failure.

No new core accounting defect is demonstrated by this mismatch. The oracle's
capital direction must be corrected under a separate approved scope; do not
swap the fixture into a deposit to manufacture its old expected number.

## Resources, Custody And Limits

Five execution commands total14.549554s; peak sampled owned RSS249016320B
(about237.5MiB), scratch6520832B. The operational ledger after cleanup is
454.838547s, including438.255989s carried from both preceding generations.
Cold verification, final metadata/static checks and the conservative external
metadata charge are added in the machine facts; the total budget remains1800s.
No matched speedup claim follows from these tiny test timings.

Host cleanup removes only the two registered owner import/pytest roots;
observed free-space increase6815744B, scratch0, post-cleanup free12325482496B.
All old/new packets, partials, errors, logs/JUnit, source and exact wheel remain.
No service/environment/private data/alpha/offline cache was removed. Reviewer
closed; no child command remains running.

Six source/model descriptors and actual full-output/error bounds remain HELD/
UNKNOWN. This proves source-core plus one local exact native wheel, not an
installed core wheel, CPython/OS fleet, observed calibration or public PyPI
consumer. No Rust rebuild/retest, pilot, retained market/checkpoint decode,
HTTP, optimizer,16.6,CI,push or release occurred.
