# Q121-16.7 Actual-Work Capture: First Source Admission

Registered 2026-11-15 04:24 UTC under the continuing owner completion contract.
This is an incremental implementation lane, not closure of the six-counter or
full-study performance gate. The immediately preceding goal turn was a status
reconciliation only; no new runtime evidence was produced in that turn.

## Scope And Units

Implement a run-local, opt-in capture lifecycle in a focused optimization
module. Wire actual WFO strategy dispatch and financial-window preparation /
execution / measurement boundaries. Record dispatch before delegation, retain
raising and cancelled calls, and expose detached immutable snapshots. One
generation shared by full IS and shards remains one generation record, not one
per consuming account. No counter is inferred from successful returned rows.

The capture schema is separate from the existing immutable WorkLedger V1.
Generation and logical-window records are not financial invocation leaves.
Unprepared requests retain a null request identity; a complete request digest
is bound only after preparation using the existing financial-component
request-identity authority. This is that scorer's original identity, not a
new claim that callback lifecycle or transport negotiation is fully covered.
Preparation, execution and metric failures remain distinct. Exception text,
tracebacks, strategies and mutable/native owners are not retained in metadata.

This first patch does not certify fill/command/scored-bar producers, cache
alias reconciliation or a complete physical WFO leaf roster. Their native
owner/export and remaining bridge integrations are mandatory follow-up work.
No empty capture or measured Python dispatch count makes those counters PASS.
Context ownership rejects nested captures and cross-thread/task mutation;
snapshots must survive scope release and later runs without mutable sharing.
The diagnostic record buffer has an explicit maximum of 100,000 records;
overflow fails before the next dispatch without truncating the retained prefix.
Qualified whole-study capture still needs per-owner aggregate counters and
bounded lineage draining rather than one retained row per callback forever.
The caller supplies the exact producer source-manifest digest; an arbitrary
package version is not an automatically authenticated producer revision.

## Test And Resource Admission

- Source editing and cold tests only: no native import/account, optimizer,
  benchmark, data decoding, build, installed consumer, network, CI or release.
- Wall allowance 60 minutes from this registration; hard stop 05:24 UTC.
  Commands at most 600 seconds combined, at most 180 seconds each, including
  failures, architecture and cleanup. No elapsed grant is silently renewed.
- One test worker / numeric thread, RSS at most 512 MiB; scratch at most
  64 MiB, retained evidence at most 16 MiB, entry forecast 80 MiB. Keep at least
  5 GiB plus forecast disk free and 512 MiB RAM available.
- Fresh lane `.maturin/q121-16-7/attempt-001/capture-source-01`; pins include
  all source, runtime harness, test, architecture and dependency inputs.
  Pure tests exercise the actual dispatcher/runtime method bodies with typed
  test doubles, not an account engine or a claim of installed execution.
- Required tests: disabled parity, failed/cancelled generation, prepared
  generation, immutable/copy/pickle snapshots, nested/thread/task ownership,
  prepare failure without fabricated SHA, execution versus measurement failure,
  callback suppression at closing and no cross-run accumulation.
- Run architecture after pure PASS. On failure preserve logs/results/debit,
  diagnose and register a bounded successor before the affected continuation.
- Cleanup only the registered ignored inactive synthetic pytest scratch after
  host PID/FD/maps checks and protected source/log/artifact hash verification.
  Preserve the active environment, all earlier evidence and dependency cache.

## Source Invalidation And Exit

Affected Python source/consumer proofs require requalification in 16.8. Rust,
financial economics, sampler/Ridge, clocks and retained historical receipts do
not change. Exit is qualified Python capture support and an explicit remaining
owner/wiring inventory, not 16.7 PASS. Final required end state remains the
complete owner-qualified lineage, current Carry study, performance and soak.
