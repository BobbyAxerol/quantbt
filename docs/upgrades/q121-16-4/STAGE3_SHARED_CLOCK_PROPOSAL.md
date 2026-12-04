# Proposed Adverse Source-Clock Successor

Status: **PROPOSED_NOT_APPROVED_NOT_RUN**. Still Q121-16.4, not16.5.
See [retained failure and base proof](STAGE3_SHARED_SUCCESSOR_REPORT.md).

## Requested Narrow Scope

Correct only the modeled source sequence of shared adverse opportunity40001
from40001to30000, placing it after the two entry opportunities and before
exit30001. Keep event/liquidity IDs, all economic/available/received times,
microsteps, market prices/lot capacity, fees, risk, locked cash, budgets, debt,
policy and exact candidate native wheel unchanged. No core/Rust fix or rebuild.
This changes the adverse request identity and must be sealed as a new version;
do not overwrite the old input, failed intent, packet or receipt.

Before new finance, add full external source-order admission to the affected
pilot builder/preflight, duplicate/conflict/retrograde negatives and prefix/
request-diff checks proving only the approved sequence changed. Reuse the two
base accounts by exact identity; do not rerun them or any optimizer. Restore
only the same wheel after new scratch/source/RECORD admission.

Then request at most **two new adverse accounts**, family/generic, under a new
create-only two-slot ledger. Current original5+successor3=8; if both new calls
execute, cumulative Stage3=**10**, not9. The prior unused fourth slot does not
erase the failed third attempt or authorize retry. Require complete accounting,
received commands, legitimate cash rejection, late-fill/cancel clocks, residuals
and full facade parity. Stop on new error; no automatic retry or positive-PnL gate.

## Proposed Budget / Exit

One worker/thread,RSS<=2GiB,scratch<=64MiB;<=120s/run and<=600s new aggregate
including tests/failures/restore/cold/cleanup;whole16.4retained<=128MiB,new retained
forecast8MiB,diskreserve>=5GiB+512MiB,RAMavailable>=512MiB,inodes>=10,000.
Admit only after fresh forecast/inventory; old grant costs stay explicit.
Register only new reproducible pytest/import roots, host-verified cleanup and
protected pins; preserve source/data/artifacts/envs/all failed evidence.

No network/build/optimizer/dependency/service action, CI/push/release or16.5.
After this bounded exit, wider Q121-16.4 data/activity/lifecycle limits still need
their own disposition; do not claim all-guide acceptance from two short pilots.
