# Actual-Fill Bracket Native Qualification

21 November 2026; source baseline `ad8aca0` plus the exact capability-test fixture
successor. Status: NATIVE_ARTIFACT_QUALIFIED_PENDING_CUSTODY; not public-account
acceptance or whole-phase completion. Follow the
[admission](FILL_ANCHORED_BRACKET_NATIVE_ADMISSION.md),
[source report](FILL_ANCHORED_BRACKET_SOURCE_REPORT.md) and
[contract](../../contracts/fill_anchored_bracket.md).

## Current Evidence

| Library | Current unfiltered PASS | New witness subset |
|---|---:|---:|
| Engine |793|33|
| Execution |166|0|
| FFI |254|2|

All35 new native witnesses passed inside these rosters; do not add them to the
1,213 current-unit total. Full engine coverage includes legacy protection and
transaction tests, not just the new resolver. Compiler-authenticated binaries,
their complete rosters and logs are preserved losslessly. Integration binaries
emitted by `cargo --tests` but not executed are not additional PASS claims.

One default offline release wheel0.4.4 was produced from final native source:
`885cbbdf150d344d5b4e8dc75cf6b0cb1cfdff193dce726a799c95084ecd7ebd`.
Producer/output seal, RECORD, loaded ELF origin, version0.4.4/API0.4/ABI0.5,
exact24-capability descriptor and callable detached state surface PASS.
Cold readback of all current exercised binary archives and unit logs PASS.
There were zero Python financial/session calls, optimizer runs or JIT work.

## Retained Failures

The first FFI roster had253PASS/1FAIL: an old signal-work test required exactly23
financial capabilities. Only its expected count24 plus explicit new-capability
membership changed. The first binary/log/FAIL is retained; the successor full
254-node run is current qualification, not254new definitions. Engine/execution
were not rerun after that unrelated FFI test change.

A retention writer then stopped at an existing first-roster filename. Its
completed successor archive was cold-verified and the missing successor roster
created under a compile-qualified name, with no recompile or unit execution at
recovery. A surface oracle also incorrectly appended the new capability rather
than placing it after `order_algorithms_v1`; exact-order validation was repaired,
not weakened to a set comparison. No rebuild/account was used for either cold
recovery. See the [bounded successors](FILL_ANCHORED_BRACKET_NATIVE_FIXTURE_SUCCESSOR.md).

The first publisher test also stopped because it compared mutable post-study
document annotations as if they were the immutable unit result. Its successor
keeps exact library/binary/log/source identity checks and independently permits
only genuine preimaged publication documents; the original FAIL remains.

11 distinct current harness tests and architecture PASS. Earlier harness
executions and all four FAIL receipts/costs remain in the ledger. Build took
226.175420seconds, observed tree RSS1,199,960,064B and scratch peak626,204,672B.
All command time through initial cold qualification443.644645seconds;
publication/cleanup costs are additional, not hidden from the final index.

## Remaining Work

This establishes the native implementation and artifact boundary, not actual
public partial-parent fills/accounting. Next finite controls must join the
actual native fill prefix to activation, frozen levels, later quotas, pending
children, cash/positions/costs and the public report. They need output admission
and independent arithmetic before account execution. Source tests cannot stand
in for that proof; no completed optimizer/research account is to be rerun.

Broader P0-P3, generic/financial asynchronous closed-action authority, remaining
performance/WFO/resource qualification and16.8remain open. Historical evidence
keeps its exact binary/dependency identity. This is not an OKX/Binance attached
order lifecycle certificate, live OMS, default promotion, CI or release.

Final [index](fill_anchored_bracket_native_result.json) and
[cleanup](../../maintenance/Q121_16_7_FILL_ANCHORED_BRACKET_NATIVE_CLEANUP.md)
require two complete inherited hash passes and host PID/FD/maps checks. The
exact wheel and compressed exercised binaries remain; next native use requires
fresh exact staging after cleanup.
