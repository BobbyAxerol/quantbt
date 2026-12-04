# Stage 2 Native Pilot Admission

Status: **OWNER_APPROVED_PREPARATION_THEN_EIGHT_IF_GATES_PASS**.
9 November 2026, Asia/Saigon. This is Q121-16.4, not Q121-16.5.

The owner approves actual-output oracle/writer/cold-consumer preparation and
exact restoration of the existing qualified wheel. Only after all preparation
gates pass may at most eight new sessions run: pair/cross-venue x base/adverse
x family/generic. The [four original full requests](STAGE2_PURE_REPORT.md) and
[complete decision provenance](STAGE2_PROVENANCE_FOLLOWUP.md) remain fixed.
Do not change core, recipe, sizing, source clocks, fees, rates, lot grids or
account ownership to make a pilot pass.

Follow the [phase plan](../../../upgrade/implement.md#q121-16-4), detailed guide
[account authority](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-04),
[carry](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-05),
[families](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-12),
[information rights](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-causality)
and [bounded tests](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan).
The machine authority is [stage2_native_admission.json](stage2_native_admission.json).

## Approved Cold-Recovery Amendment

The first pair/base/family session completed and persisted its full packet, but
the new cold oracle incorrectly required client receipt of an opportunity before
exchange execution. Actual fill at EXIT+1ms is after exchange availability at
EXIT but before quote client receipt at EXIT+2ms. The existing exchange/client
clock contract is unchanged. The original child and parent remain FAIL_RETAINED.

The owner separately approves [this exact recovery](stage2_native_recovery.json):
correct only the oracle locus check, add clock/negative tests, rerun current-source
preparation, and reconcile the saved packet with zero new financial sessions.
Only after independent full accounting and packet gates pass may the seven
unspent cases run. No rerun of the first case; no new grant of eight sessions.
The unchanged eight-session/1,200-second aggregate ceiling includes the original
failure, all successor commands, cleanup and a conservative five-second charge
for read-only diagnostic commands. Four request/spec/policy seals, source clocks,
core/Rust, wheel and economic parameters remain unchanged. A later failure again
stops the queue; no general exception or silent retry is authorized.

A separately pinned recovery receipt can authorize continuation only for the
named original packet and failed parent command. It never overwrites either
failure receipt and cannot excuse another case, altered packet or stale source.

The clock-only saved readback then failed at a separate cold lineage assumption:
carry event IDs are not financial operation/source IDs. The owner approves
[full cold-consumer reconciliation V2](stage2_native_recovery_v2.json), including
actual-buffer lineage/schema corrections with unchanged accounting checks and
new tests. It preserves the original authority and failed readback, uses a new
create-only reconciliation command, and still permits only the seven unspent
cases after full accounting PASS. No account rerun, financial/core change,
tolerance relaxation, additional session allowance or budget reset is granted.

## Preparation Gates

1. Freeze source and the complete affected test roster; pure tests load contracts
   without eager native/runtime imports. No tests may create financial sessions.
2. Reconstruct the four requests/specs/policy setups from retained sources and
   match their previous canonical seals. Preserve old finance/pure receipts,
   all original/successor Stage 1 evidence and exact wheel/candidate hashes.
3. Bind actual-shaped carry/order/package/history buffers to the independent
   loan and two-wallet arithmetic. Show intermediate assets, principal, accrued
   interest, payments, fees, reserves and common-mark NAV. A hand fixture is
   not itself actual-native accounting or matching evidence.
4. Retain every requested numeric/header/reason/policy field losslessly before
   audit. Validate writer/cold consumer and the full output/resource forecast;
   the 37,597,816-byte numeric-history bound excludes other semantic groups.
5. Restore only the exact qualified wheel into the registered absent staging
   root, verify member hashes and module origins. No rebuild or site-packages edit.

## Finance And Stop Rules

Each finance command may create exactly one fresh native session, with a
create-only intent spent before account creation. Use the same fresh strategy
and request through each facade; callbacks emit only bounded actual-feedback
exit intents. Native owns all financial mutations. Record callback work and
persist finance before oracle/rendering so a failed report does not require a
new financial run.

A new financial, accounting, output or guard failure retains all evidence and
stops the queue. No automatic retry, replacement session, changed request or
silent omitted case. Readback may inspect already saved results without
creating another account. No positive-PnL requirement and no retune for activity.

## Budget And Cleanup

One worker/numeric thread, RSS <=2 GiB, total scratch <=64 MiB, retained entire
Q121-16.4 <=128 MiB, incremental forecast <=48 MiB, free disk >=5 GiB +512 MiB,
available RAM >=512 MiB. Per financial run <=120 seconds; aggregate <=1,200
seconds includes preparation, failures, cold readback and cleanup. The prior
pure grant/cost is preserved separately; old native session ledgers are not
reset or reused as new slots. No build, HTTP, optimizer, dependency, CI, push,
release or phase transition.

Use only [registered scratch roots](STAGE2_NATIVE_INVENTORY.md). After terminal
owners, verify host PID/FD/maps/cwd and protected hashes, then remove only those
ignored inactive paths. Keep raw data, wheel/candidate, source and all outputs/
receipts, including failures. Record observed free bytes/inodes and exact limits
of any acceptance claim. Long campaign support and the other families remain
outside this short pilot grant.
