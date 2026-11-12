# N13 Capital-Direction Cold Oracle Successor Proposal

12 November 2026, Asia/Saigon. **PROPOSED_NOT_AUTHORIZED_NOT_EXECUTED.**
[Current report](FX_OWNER_SUCCESSOR_REPORT.md),
[facts](fx_owner_successor_result.json) and
[original registration](FX_OWNER_SUCCESSOR_REGISTRATION.md).

## Recommended Narrow Scope

1. Preserve frozen fixture/input `(0,-1,0,700)` and all original failures.
   It withdraws700counts from account0, rather than depositing700counts.
   Correct only the N13 oracle's cash/posting expectations to99300 and
   `[100000,99300]`; name/comment the flow as withdrawal, not deposit. Do not
   change the native input, clocks, error, fees, risk or production source.
2. Extract the N13 assertions into a shared cold checker, with pure independent
   deposit/withdrawal and negative/tamper tests. Use the stored prefix and
   partial packets for all rollback/state/authority assertions; no account
   replay, no reinterpretation of the old failed pytest receipt as PASS.
3. Reuse the23old+19newPASS cases only after exact source/input/output/wheel
   checks. Mark the new result as cold saved-packet qualification, separately
   from the original actual-native failure and from a new native pytest run.
4. Register fresh paths, source/argv, carried cost and cleanup. After pure/cold
   gates, fresh-stage the same wheel and run the previously unrun broad
   regression/architecture; no rerun of the42passed actual cases or Rust build.

## Resource And Scope Guards

Keep45/64new-control attempts; proposed additional new-control accounts0.
Carry final charged seconds from the current facts in the same1800sledger,
900s/command, one worker/thread, RSS2GiB, scratch512MiB, newlane16MiB,
whole-phase nonraw96MiB, diskreserve5GiB plus forecast/RAM512MiB. Legacy broad
regression invocation count remains separately NOT_INSTRUMENTED, not zero.
Seal inventory and perform host cleanup before exit. Failure retains evidence
and stops, with no automatic repair/retry.

No Rust/accounting/financial-input change, native rebuild, optimizer, market
pilot, payload decode, HTTP, CI/push/release or16.6. Six source cases/full-output
bounds remain HELD/UNKNOWN. This does not propose a whole-phase PASS.
