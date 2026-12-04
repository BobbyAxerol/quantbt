# Remaining Native Owners - Source And Offline Unit Admission

17 November 2026 UTC. Prospective implementation under the existing
[completion authority](COMPLETION_EXECUTION_CONTRACT.md), not a new phase.
Planning began at 13:18:28 UTC; hard stop 14:48:28 UTC, with 900 seconds
conservatively booked for planning/source reads. Q121-16.7 remains OPEN.

## Goal And Scope

Close the real producer gaps in the existing FullSession typed static/dynamic
execution and specialized intrabar owner. Connect those observations to the
existing immutable prepared evaluation and detached capture/parser contracts.
No new account engine, scheduler, endpoint or financial method. Preserve the
target probe v1, RNG, accounting, metric observations and all output retention.
Current wheel 796637c2 remains a historical artifact, not proof of changed Rust.

Read the [phase](../../../upgrade/implement.md#q121-16-7), guide
[03](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-03),
[09](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-09),
[15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
tests 42, architecture/ADR-RP-002/005 and cleanup runbook.

## Observation Contract

- Invocation-local optional observers; immutable snapshots, no shared mutable
  account/order/RNG and no observer-controlled financial branch.
- Separate GENERIC_EXECUTION and INTRABAR routes and metric-calendar units;
  opening observation is counted only where the real reducer observes it.
  Entered/completed progress is actual visited work, never requested tape size.
- FullSession typed static/dynamic loops share the existing account and fill
  commit authority. Commands are actual submitted command rows, not package
  proposals, rejected planning legs or source-tape counts. Actual fill commits
  and rejected submitted commands remain observable, independently of retention.
  Source review distinguishes liquidation authorities: FullSession liquidation
  zeros inventory/equity with a liquidation event but no canonical fill commit;
  it does not invent fills from nonzero positions. Intrabar has an explicit
  liquidation fill record and counts it. The different contracts stay visible.
- Intrabar commands are implicit native action submissions: eligible entry
  attempts (including quantity/margin rejection), technical/reversal/session/
  terminal exits and triggered protection. Session/calendar-suppressed signals
  and trailing recalculations are not submissions. Liquidation is an internal
  committed fill, not a strategy command. Entry and exit are distinct actions.
- Intrabar observations preserve its actual one-bar-delayed reduction and final
  observation; post-liquidation zero observations still count if visited.
- Errors preserve visited prefixes; no invented successful work or score zero.
  A reused/nonfresh probe rejects before account mutation. Reset cannot reuse
  old invocation counts. Existing target semantics remain unchanged.
- This source lane does not certify standalone interactive transactional probe
  transport, mid-execution cancellation or sustained process resource plateau.
  Those required controls remain in the existing remaining-owner/soak roster.

## Implementation And Tests

1. Preserve exact preimages before edits, source/hash inventory and the owner's
   unrelated plan hunk. Disjoint engine/intrabar work may use agents; seal only
   after all writers finish. Main owns shared contract and FFI/parser wiring.
2. Add narrow owner hooks and off/on tests with literal expected counters:
   static/dynamic/package, rejects, liquidation, truncated audit, delayed
   intrabar reduction, suppressed signals, reset/failure and frozen snapshots.
3. Pure/parser/architecture first; then offline Rust domain/engine/execution/
   native-event units with one worker/thread. Capture stdout/stderr/exit/JUnit
   or named Rust test logs, source identities, resources and every failure.
4. On failure retain it, write the exact in-scope successor/invalidation and
   run only affected or previously unqualified work. Never retry finance.
5. Report exact coverage and remaining artifact/public/soak obligations.

## Resources And Cleanup

One worker/thread; source RSS <=512 MiB, Rust compile/test RSS <=2 GiB.
Existing Rust conformance fixtures may create up to four internal worker
threads to test ownership; this is not parallel timing or Python finance.
New retained <=64 MiB, scratch <=1 GiB, disk >=5 GiB plus 1.25 GiB forecast,
RAM available >=512 MiB. Commands <=600 seconds source, <=900 seconds Rust;
combined commands <=1,200 seconds, plus the planning booking, within hard stop.
Initial free 8,093,761,536 bytes / 5,903,291 inodes. Recheck before compile.
No wheel build, Python native account, optimizer, study, benchmark, network,
CI/release, or phase promotion. Offline Rust tests are financial unit fixtures,
not production-market accounts or end-to-end public qualification.

Private lane: `.maturin/q121-16-7/attempt-001/remaining-native-owner-source-01`.
Disposable inventory is only its `scratch` (pytest/import/Cargo products).
Keep exact preimages, source seals, all logs/results, old wheels, data, evidence,
environment and offline dependency cache. Host PID/FD/maps checks and all
protected hash/preimage checks precede exact scratch cleanup; retained source
changes are explicit authorized transitions, never edits of old receipts.
Commit the coherent source/tests/report locally; no push. A native rebuild and
actual public/FFI controls require a subsequent source-frozen admission.
