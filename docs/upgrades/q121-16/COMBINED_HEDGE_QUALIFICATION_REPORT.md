# Combined Hedge Report And Deadline Qualification

23 November 2026 UTC. **PASS for the three registered financial controls;
Q121-16.8 remains open.** The original final-reducer FAIL is retained and
reconciled by a cold-only successor, not relabeled as a successful original run.

[Admission](COMBINED_HEDGE_QUALIFICATION_ADMISSION.md),
[cold recovery](COMBINED_HEDGE_COLD_RECOVERY.md),
[machine index](combined_hedge_qualification_result.json),
[phase](../../../upgrade/implement.md#q121-16-8) and
[guide requirements](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-16).

## What Ran

Exactly three independent native account owners and three public `simulate`
calls: H10 baseline, H10 exact logical retry, and H12 hedge-liquidity shortage.
Nine original fills total. Zero account replays, optimizer proposals, ML fits,
builds, network calls, CI or release actions. Native per-step transactions are
not being counted as only three FFI calls.

| Control | Original fills | Fee | Ending wallet and position | NAV | Exposure integral |
|---|---:|---|---|---:|---|
|H10 baseline |4 |4 counts =0.04 QUOTE |Net QUOTE19,699.96; BASE3; position-3BASE |19,999.96 |27 BASE-seconds |
|H10 retry |4, not5 |Same0.04, not a second charge |Exactly the same financial state |19,999.96 |27 BASE-seconds |
|H12 deadline |1 |Zero in this fixture |QUOTE70; BASE3; no hedge position |100.00 |270e-9 BASE-seconds |

Wallet means available+reserved+locked+receivable minus principal, interest
and payable, not merely available cash. H10 retains the unfilled primary:
original/current1,000lots, filled300, leaves/working700. Each lot is0.01BASE.
The primary is30% complete; zero residual is the actual filled3BASE hedged by
-3BASE, not a claim that the whole primary completed.

## HDA-10: Late Fill And Duplicate Cumulative Report

The primary physically fills3BASE at10s, but the callback still knows zero at11s.
At12s it receives the fill and submits a300-lot hedge. That hedge fills200lots
at16s; cancel is requested at20s and becomes effective at24s. A50-lot fill at22s
is therefore a real late fill during cancel-pending. The remaining50-lot
replacement is submitted at26s and fills at28s. Final knowledge catches up at30s.

The retry uses the same logical report ID/revision/cumulative sequence,
incremental financial operation and fee identity, changing only transport
identity/microstep. Both runs have identical eleven received decisions and four
commands, logical fill/report IDs and all report clocks, positions, costs,
postings, reservations and ending account values. No double hedge or double fee.

The initially overstrict reducer also compared dispatch provenance byte-for-byte.
One extra input correctly changes `carry_visited`28 to29 and later terminal
ordinals `[0,72,96]` to `[0,76,100]`. Source defines the ordinal as dispatched
count times4 for this no-liquidity profile. The cold successor requires exactly
those source-derived differences; it does not skip an arbitrary metadata tree,
normalize clocks or change raw packets. The first five ID columns and all
physical/report/terminal clocks and validity masks remain exact.

## HDA-12: Shortage, Deadline And No Rollback

The H12 clock is deliberately nanoseconds, not seconds of venue observation.
Only the primary3BASE fills at10ns. No hedge liquidity exists through100ns;
actual unhedged duration is90ns and its integral is3*90e-9 BASE-seconds.
The declared90ns deadline stops the package and emits cancellation requests
for the still-working primary and replacement hedge. They physically cancel
after the declared4ns latency. The primary fill is not rolled back.

`PACKAGE_DEADLINE`, stopped=true and quantity/lifecycle incomplete are retained.
The stopped actor's cached leg dispositions remain `WORKING`; physical terminal
order codes and working/pending quantities independently show cancellation and
zero remaining working/pending demand. These are distinct state views, not
contradictory success flags. No successful emergency hedge, automatic flatten,
invented `ABANDONED` field or zero-risk result is asserted.

Before execution the named successor froze the hedge upper band at13ticks,
ceil125% of the10tick prefix price. The previous1,000tick band would require
up to300QUOTE hedge IM against only100QUOTE. The new pure preflight checks
70QUOTE pending-primary budget plus3.9QUOTE hedge IM, without relaxing the
margin predicate, adding capital or changing actual prices/fees/policy.
This is a prospective corrected fixture, not same-input parity with the old band.

## Verification And Complete Outputs

- **69 distinct finite checks:**11 source boundaries,46 independent helper
  controls,6 qualified capture/ownership tests and6 saved-packet mutation
  negatives. The original41 helper checks are included in46, not added again.
- Full-comparator negatives alter fill economic clock, terminal received clock,
  pre-receipt known quantity, fee count, an unregistered native field and terminal
  ordinal. Each is rejected at its registered first divergence.
- Architecture, documentation anchors, full capture hashes and source/origin
  gates PASS. The independent read-only review found no blocking issue for this
  fixed roster. Its clock-mutation coverage warning was followed by the actual
  six cold negatives. The ordinal-zero helper remains fixture-specific.
- Fifteen complete request/result/native/metadata graph capsules were saved
  before assertions. Maximum financial/public return JSON45,352bytes; maximum
  native header34,347bytes,134arrays and5,212array bytes. No truncation,
  omitted native getter or audit removal was needed.
- Callback evidence includes the complete decision/action histories. It is not
  a serialized strategy checkpoint or a proof of arbitrary strategy-state reset.

The exact core3d7fce69/native315fd984 artifacts were freshly installed outside
the checkout. Both RECORDs and457 current Rust pins were verified. The earlier
core differs from current source only in two changed and one new APF module;
none was loaded. Identity covered247 production origins; each financial route
covered248, with pre/post current-source checks on every loaded core file.
This qualifies these financial routes, **not the newly added APF capital-risk
view or a final all-current core artifact**. That producer/consumer work remains.

Execution timings and RSS are retained in the index, not used to claim a speedup.
The three control worker commands each took about5.8-6.1seconds including
bootstrap/capture/oracle; observed maximum worker RSS186,691,584bytes.
The allowance remains32MiB retained,256MiB scratch/target, source600s,
runtime900s, whole2,400s and the original90minute deadline, including prior FAILs.
Terminal host custody is required by the machine index before this lane is final;
it verifies protected hashes twice and removes only the inactive registered target
and installer/test scratch. Artifacts, source, complete packets and FAILs remain.

## Scope And Next Work

These are named current-source witnesses for HDA-10/HDA-12, not universal venue
or hedge correctness. H10 uses caller-recorded modeled facts; H12 uses synthetic
opportunities. Neither certifies observed queue/latency, venue calibration or
economic alpha superiority. Flat-price arithmetic is a correctness control.

ATM-10 package-parent cancellation/replacement composition is still unexposed
and open; canceling a child or reaching a deadline is not a substitute.
The combined HTF/timezone/closure/warmup/staleness witness, final manifest/route
reconciliation, affected APF artifact/installed qualification and acceptance
handoff remain open. No whole-guide PASS or release authorization follows.
