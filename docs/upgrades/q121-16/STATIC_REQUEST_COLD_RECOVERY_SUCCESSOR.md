# Static Request Ownership - Cold Recovery, Counter Gap Retained

20 November 2026 UTC. All three original native ownership lifetimes completed
and saved their full report and checkpoint journals before the oracle failed.
Each has ten reference samples of four, a cache-clear sample of three, a
released wrapper and distinct initial/successor request and runner identities.
All native execution-boundary/run counters exposed before close are zero;
closed diagnostics omit run_count. There is no financial account execution.

The failing assertion is the harness constructor counter, not a reference
observation: module-based classification did not identify the actual PyO3
constructor calls, so its raw value is zero despite six saved runner owners.
The existing guard therefore cannot qualify constructor-call interception.
Do not relabel that raw zero as a measured physical zero or replace it with six.

## Prospective Recovery

Under the [completion contract](COMPLETION_EXECUTION_CONTRACT.md), perform only
cold recovery. Preserve the full original report, FAIL, source preimages, all
costs and the six prepared-owner lifetimes. Add a separate checker for this
specific captured-instrumentation failure. It must independently validate the
reference/cache/reset/identity/native-diagnostic/weak-release observations,
and explicitly return constructor-call count null/UNAVAILABLE. Six means saved
runner owners (two per profile), not an intercepted FFI count. Original raw
counter fields stay zero and unchanged. No additional native import, runner,
account, reset, lookup or financial retry is authorized by this recovery.

The zero-execution conclusion uses original native boundary counters, saved
pre-close run counts and the sealed no-execute source/AST proof, not the broken
C-call classification. The required constructor-intercept gate remains
NOT_QUALIFIED. Only the Python request-reference question receives a scoped
answer; this is not full admission, soak, physical-work or native-Arc PASS.

Run affected checker/adversarial tests, cold-read the complete saved report,
then architecture, full host custody and exact scratch cleanup. Do not replay
the 432 lookups or historical 147 financial calls. Preserve both original
surface and ownership FAIL receipts; successful cold reconciliation is a new
receipt, not their replacement. Existing 600-second command cap, 04:50 UTC
hard stop, output/RSS/disk caps and no CI/release authority are unchanged.
