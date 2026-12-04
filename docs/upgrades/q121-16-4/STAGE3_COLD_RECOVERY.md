# Stage 3 Approved Cold Mapping Recovery

Date: 10 November 2026, Asia/Saigon.
Status: **OWNER_APPROVED_COLD_FIX_THEN_SEVEN_ONLY_IF_PASS**.

The owner approves the narrow immutable-history correction described in the
[checkpoint](STAGE3_NATIVE_REPORT.md), with original financial failure receipts
preserved. [Machine authority](stage3_native_recovery.json) pins the failed
parent, child, original packet/blobs and first session intent, and binds the
[original admission](STAGE3_NATIVE_ADMISSION.md). No financial account retry.

## Scope And Gates

1. Accept read-only Mapping inputs in the calendar cold row helper; retain all
   numeric, shape, mask, clock, source and accounting checks. Do not make native
   observations writable or change core/Rust/recipe/tolerance/artifacts.
2. Add integrated immutable-history regression, including packet decoding and
   negative count/clock/mask cases. Run the complete affected pure roster on
   the final source, then preflight the four original full request seals.
3. Restore only the same certified wheel. Reconcile the original saved account
   in a fail-sticky cold process, with zero native imports or sessions. Audit
   every NAV observation, original fills/fees/postings, received-policy facts
   and actual command lineage. Keep the original FAIL receipts unchanged;
   write a separate source-pinned PASS only if every check succeeds.
4. Only after that PASS run the seven unspent cases, each once. Full final
   readback must compare all eight accounts, all numeric/product sidecars,
   received-policy/reason data and family/generic accounting.

Any new financial failure stops the queue. A cold failure does not authorize
broader accounting/oracle changes or another account. Keep every failed
receipt, do not infer a PASS from raw saved NAV or relax a monetary tolerance.

## Unchanged Budget And Cleanup

Maximum eight cumulative native sessions, 120 seconds/run, 1,200 seconds total
including all old and new work/failed commands/readbacks/cleanup. The new
read-only admission diagnosis adds a conservative five-second charge; it does
not replace old costs. One worker/thread, RSS 2 GiB, scratch 64 MiB, whole-phase
retained 128 MiB, original output increment 32 MiB; disk reserve 5 GiB plus
512 MiB forecast, available RAM at least 512 MiB. No network/build/optimizer.

The [same cleanup inventory](STAGE3_NATIVE_INVENTORY.md) applies: only registered
inactive test scratch and exact-wheel extraction, after host PID/FD/maps/cwd
checks and protected hashes. Keep data, exact artifacts and every packet/log.
No environment/service action, push/CI/release or transition to Q121-16.5.
Calendar remains pre-expiry; no through-expiry/three-cycle/observed-liquidity or
economic-edge claim is enabled by these short hybrid conformance pilots.
