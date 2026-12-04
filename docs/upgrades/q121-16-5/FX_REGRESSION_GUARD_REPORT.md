# FX Regression Guard Successor Report

12 November 2026, Asia/Saigon. **Approved narrow successor PASS. Q121-16.5
remains OPEN; six source cases/full-output bounds are not promoted.**
[Registration](FX_REGRESSION_GUARD_REGISTRATION.md),
[machine facts](fx_regression_guard_result.json) and
[cleanup](../../maintenance/Q121_16_5_FX_REGRESSION_GUARD_CLEANUP.md).

## What Changed

Only the qualification retained-read guard and successor harness changed.
Descriptor-relative `os.open` is resolved from its actual directory FD, with
ContextVar attribution isolated by thread and restored after success/error.
The audit comparison handles CPython-added CLOEXEC and does not assign unrelated
nested opens to the pending request. File-descriptor open events also retain
their actual path attribution.

Only directory/no-follow traversal needed to reach the registered lane/staging/
pytest roots is admitted through ancestors. Ancestor files, sibling/old payloads,
path escapes, followed symlinks and network remain denied. Final O_NOFOLLOW
symlink attempts fail in the OS without exposing data; parent aliases remain
rejected. Source/environment access outside retained scope is unchanged. This
is a CPython harness control, not a general-purpose OS security sandbox.

The consumer now requires a command permitted by its explicit context and an
exact sealed107-node collection before execution. No financial input, amount,
assertion, codec, account engine, production/Rust code, timing or RNG changed.

## Evidence And Coverage

| Gate | Actual outcome |
|---|---|
| Source |1383pins;1164original pins and production/Rust inventories unchanged |
| Pure harness/ownership |80PASS,0fail/error/skip;28scoped-read guard cases included |
| Actual installed-hook controls |9fresh serial child processes included in28; synthetic files only |
| Exact wheel stage/identity |PASS, same retained native0.4.4/API0.4/ABI0.5/FXschema1 |
| Remaining regression |107newPASS, exact roster,0guard denial/fail/error/skip |
| Prior regression |2709complete setup/call/teardownPASS authenticated and reused |
| Combined regression |2816unique PASS witnesses,0overlap/0missing |
| Architecture |PASS, unchanged ownership/import/size thresholds |
| Host cleanup |PASS,145PIDs/1418protected files,0busy/mismatch |

The combined2816result is a source/artifact-bound **reused witness chain**, not
a fresh full-suite rerun or2816new executions. The earlier guard failure stays
FAIL in its old receipt; the corresponding case now has a separate newPASS.
No skips, shortened assertions or source/financial changes were used to pass.

Guard controls exercise the real installed hook with packet-store directory/
FD roundtrip, built-in and descriptor-relative I/O, ancestor/sibling payload
denial, byte/Path names, no-follow/symlink behavior, source/environment access,
socket denial, thread-local attribution and reset after an open error.

42actual FX control PASS witnesses and N13cold saved-packet qualification
remain reused, not rerun. The197unchanged N13pure cases are also reused. All
old failures and the historical missing owner terminal output remain intact.
Bounded-control attempts stay45/64, additional bounded-control accounts0.
Earlier broad native-regression account calls remain NOT_INSTRUMENTED, not zero.

## Source, Artifact And Timing

Committedf597a40facts/JUnit/reports authenticate the full original2816-node
roster and2709completePASS nodes. The seal selects exactly the unfinished107
nodes in original order from the cold ledger/output-bound/guard files. The
consumer refuses collection drift before a test can execute. Final cold
reconciliation verifies disjointness and exact original-roster coverage.

The same wheel SHA256 is retained:
`e54cdfb1a48be6706f91890d3afc1c1eea70111a2a15faeacbe3ac596a0c16fa`.
Fresh RECORD/source/staging/loaded-module proofs pass; core source1.2.1and
native0.4.4/API0.4/ABI0.5/FXschema1 match. Historical580engine+82dependent
tests (16FX included in580) remain reused, not run again.

Five command executions total15.818066s; the107-case regression command took
7.600547s including custody/launch overhead. Peak sampled owned RSS250085376B,
scratch9007104B. These are bounded qualification costs, **not a matched product
performance benchmark or speedup claim**. One numeric thread and all resource
caps were preserved.

Cleanup's operational ledger591.441535s carries573.534881s from preceding
rounds, including failures. Final cold/static/metadata costs are added in the
machine facts under the same1800sbudget; no reset or retroactive cap change.

## Cleanup And Remaining Scope

Only the two registered guard import/pytest roots were removed after host
PID/cwd/FD/maps and owner-lock checks. Observed free-space gain11636736B,
scratch0, post-cleanup free12300197888B. All source/Git, PASS/FAIL receipts,
packets/partials/logs/JUnit, exact wheel, private data/alphas, environments and
offline cache remain. Worker closed; no services stopped or child jobs left.

This closes the approved guard/regression/architecture task, not whole-phase
acceptance. Six real-source/model cases remainHELD; actual full-output/error
bounds stayUNKNOWN_HOLD. Positive public financial checkpoint/fork/reset and
private package emission/version maps remain unclaimed. Current proof is local
source-core plus one exact native wheel, not installed-core/fleet/observed
calibration/public-PyPI qualification. Pilot/decode need their own admission.
No Rust build/retest, optimizer, market pilot, retained market/normalized/derived
checkpoint decode, HTTP, CI, push/release or16.6 occurred.
