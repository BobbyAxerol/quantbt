# Shared-Account Successor Admission

Date: 10 November 2026 UTC. Status: **OWNER_APPROVED_PREPARATION_THEN_FOUR_IF_GATES_PASS**.
Phase **Q121-16.4 remains open**. The owner explicitly approves the
[historical proposal](STAGE3_SHARED_SUCCESSOR_PROPOSAL.md); that proposal and
all failed receipts keep their historical status.

## Scope And Gates

Exactly four fresh `portfolio` accounts: base/adverse x family/generic, using
the original request/spec/policy/market bytes. Five original Stage 3 intents
are readonly; a separate create-only successor ledger admits four, cumulative
at most nine. The prior shared behavior FAIL does not acquire missing fills.
No automatic financial retry, core/Rust/recipe/fee/risk/clock changes, build,
network, optimizer, dependencies, service action, CI, push, release or16.5.

Before finance: current-source pure tests including immutable history, negative
accounting/clock/writer checks; exact original request/source verification;
cold audit and lossless rewrite/read of retained packets; frozen current source;
exact qualified wheel/Rust/RECORD/member hash and loaded origin. Stage only the
new pending-dust wheel in the registered new target, never overwrite the sealed
candidate or modify site-packages. Current adapters are bound separately from
historical qualification receipts; no false all-source equality claim.

Finance is saved before text/rendering. Each new intent is sealed before the
one public simulate call. Require independent whole-history wallet/postings,
NAV, fee, loan/interest, holdings/reservation, policy and command audits; actual
base ETH/BTC lifecycle and adverse partial/cancel/residual dispositions; complete
family/generic numeric, scalar, reason and policy parity. Positive PnL is not a
gate. Any new error preserves evidence and stops, without financial retry.

## Budget And Cleanup Inventory

- One worker/numeric thread, owned RSS<=2GiB, scratch<=64MiB.
- <=120s/finance run; <=1200s aggregate guarded preparation/finance/cold/cleanup,
  including failures; conservative external metadata/read charge30s included.
- Whole16.4 retained<=128MiB; incremental retained forecast16MiB.
- Disk reserve>=5GiB plus512MiB forecast; RAM available>=512MiB; free inodes>=10,000.
- Retained lane: `.maturin/q121-16-4/attempt-001/stage3-shared-successor/`.
- Only reproducible cleanup roots: `scratch/shared-successor-pytest` and
  `scratch/shared-successor-import` beneath that same attempt root.
- Preserve every source/data/artifact/env, all five old intents and every old/new
  packet/receipt/log/JUnit. Freeze source during guarded commands. Cleanup needs
  host PID/FD/maps/cwd checks and protected-hash reconciliation; absent staging
  after cleanup requires a later approved exact restoration, not installed fallback.

The initial read-only inventory found about12.59GiB disk and6.63GiB available
RAM; the guard rechecks actual bytes/inodes/RSS/retention before and during each
command. This is a bounded real-price/modeled-execution local pilot, not observed
liquidity calibration, broad family acceptance, installed-core or release proof.

Machine owner: [admission](stage3_shared_successor_admission.json).
Historical source/native qualification: [report](STAGE3_DUST_NATIVE_REPORT.md).
