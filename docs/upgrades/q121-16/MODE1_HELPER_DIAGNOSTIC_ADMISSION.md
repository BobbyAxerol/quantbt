# Mode1 - Zero-Account Helper Diagnostic

15 November 2026, UTC. Authority: [completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[16.7](../../../upgrade/implement.md#q121-16-7),
[source review](MODE1_SOURCE_REVIEW.md) and detailed guide15.A-I.
First main read05:48:26UTC; hardstop06:18:26UTC, without resetting other lanes.

## Fixed Scope Before Outcomes

Authenticate `v1.2.0` preprocessor/calendar Git blobs against the retained B0
file hashes in `night-n04-010/arms-final.json`. Authenticate current versions
against the seal and report differences from retained B2, if any. No old
environment restoration, native import, account, optimizer or completed timing
sample rerun. Extract only the named helper AST bodies and their explicit
numeric dependencies; never import an old package/facade or execute its engine.

Use the retained `_market(4096, frequency="1D")` factory body with its source
hash, exact UTC timestamps/rates; materialize input hashes before measurement.
Test full4096 rows and first365 rows as a representative short calendar, not
an assertion about actual scorer-window multiplicity. Per size compare:
`prepare_funding` for BTC, `make_funding_mask`, and `_readonly` for float64.
Scalar-sealing inputs are freshly allocated outside timing; returned numeric
values must agree. Stronger current bytes-backed immutability remains required,
so old setflags-only behavior is not a valid optimization substitute.

Three warmups/arm, then20alternating-order pairs per cell, no adaptive repeats.
Save all raw helper times plus medians/deltas, without a qualification CI/gate
or whole-study speedup claim. Profile exactly one separate current helper call
per cell, outside timing samples. Keep full outputs/digests and input identity;
no extrapolation to80ms without actual call multiplicities. This diagnostic
only tests whether a reachable helper-cost hypothesis deserves deeper profiling.

## Gates And Budget

Seal code/tests/blobs/historical evidence first. Cold pure gates -> helper
diagnostic -> architecture -> host cleanup, first failure retained, no automatic
retry. Native/financial import and runtime-IO denial remain active. New source
command budget<=300s combined, <=120s/command, one worker/numeric thread,
RSS<=512MiB, scratch<=32MiB, retained<=8MiB, disk>=5GiB+40MiB,
RAM available>=512MiB. Lane `mode1-helper-diagnostic-01`; cleanup only its
ignored synthetic pytest roots. No production patch, build, finance, optimizer,
qualified benchmark/CI/release. Preserve source/evidence/artifacts/env/cache.
