# Q121-16.7 R06 - Financial Window And Callback Boundary Admission

20 November 2026 UTC, baseline `fa3869b`. Authority:
[completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[16.7 plan](../../../upgrade/implement.md#q121-16-7),
[guide 15.I](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15),
[Carry applicability](CARRY_APPLICABILITY_REPORT.md). R06 has a completed
28x128 study and four retained accounts; none will be executed again here.

## Exact Scope

1. Reproduce the current financial-window ingress gap without executing a
   builder/account: inherited `multi_tp` is accepted but never consumed by the
   financial window or provider. Preserve source and the reproducer result.
2. Reject only `FinancialWfoWindowV1.multi_tp is not None` before construction
   reaches a provider. Default `None`, params, calendar, clocks and economics
   remain unchanged. No native or legacy-bracket implementation changes.
3. Qualify fresh public source imports/registry initialization and default
   handling through construction, dataclass replacement, slice, preparation
   and continuous stitching. Verify legacy pre-fee metadata round-trip remains
   legacy, with chronological/post-fee contracts explicit-only.
4. Exercise the real permitted-callback wrapper and dispatch function with
   synthetic contexts: before first action, permitted interval, closing and
   adjacent policy gaps; exactly-once callback counts; original exception and
   already staged prefix preservation; no hidden order cancellation/reset.
5. Test descriptor/schema/capability refusal with detached fake readers, and
   registry/member fingerprints from current source. This is NOT an installed
   exact-native handshake or current-artifact accounting certificate.
6. Run only source/cold regressions, architecture, docs and protected cleanup;
   commit the coherent source/test/report change immediately.

## Budget And Evidence

Prospective wall at most 60 minutes, hard stop 04:12 UTC; cumulative commands
at most 600 seconds including failed commands, preparation and publication,
120 seconds/command. One worker/numeric thread, RSS at most 512 MiB. Retained
new lane at most 32 MiB, scratch at most 64 MiB, RAM available at least 512 MiB,
10,000 free inodes and free disk at least 5 GiB plus 96 MiB remaining forecast.
Native imports/calls/accounts/optimizer/fits/build/network/CI/release: zero.

Use the current interpreter, no new environment or cache reset. Block native
imports and financial execution; fake callback delegation and request building
are not financial execution. A new failure is retained and diagnosed before
any documented source-only successor. No deadline/budget reset or automatic
account retry. No proof is created for the original lost public return/work.

Cleanup inventory is only
`.maturin/q121-16-7/attempt-001/carry-boundary-source-01/scratch`.
Protect every source, original dataset/alpha/account, failed receipt, artifact,
current environment and offline dependency. Host PID/FD checks and two protected
hash passes precede exit. Parent custody is
`reactive-work-ledger-source-01/publication/final-protected-delta.json`.
Final native/installed/affected accounting remains a separate mandatory gate;
this source work does not close all R06/16.7/16.8 or P0--P3.
