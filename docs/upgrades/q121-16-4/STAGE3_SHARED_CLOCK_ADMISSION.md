# Adverse Source-Clock Admission

Date: 10 November 2026 UTC. Status: **OWNER_APPROVED_PREPARATION_THEN_TWO_IF_GATES_PASS**.
This accepts the [historical proposal](STAGE3_SHARED_CLOCK_PROPOSAL.md); do not
rewrite its old status or any failed receipt. Q121-16.4 remains open, not16.5.

## Scope And Required Gates

Versioned research input `modeled_source_sequence_v2` changes exactly adverse
opportunity40001's `source_sequence`:40001->30000. Keep event/liquidity IDs,
prices/lot capacity, all economic/available/received/microstep clocks, currencies,
fees/risk/debt/locked cash, policy/spec/decisions and native wheel unchanged.
Retain the old sealed input byte-for-byte; do not silently repair its receipt.

Before native calls: tests for single-field request diff, unchanged prefix/base,
all external source monotonicity, duplicate/conflicting identities/sequences and
retrograde clocks; complete immutable/writer/accounting regression; re-audit
the two saved base accounts without executing them. Seal corrected request/spec/
policy/source identities. Restore only the same qualified pending-dust native
wheel with unchanged Rust/core, RECORD/member hashes and loaded origin.

Exactly two fresh adverse accounts: family then generic, separate create-only
ledger. Historical5+previous3=8 remain readonly; cumulative maximum10. No reset,
automatic retry, base rerun, optimizer, core/Rust/build/network/dependency/service
action, CI/push/release or16.5. Store finance before rendering; stop on new error.
Independently reconcile every snapshot, postings, money, fees, nontarget opening
inventory, principal/interest, reservations, received commands, partial/race fills
and true residuals; legitimate cash rejection must remain visible. Full facade
parity is separate from accounting; positive PnL is not a gate.

## Budget And Cleanup Inventory

One worker/numeric thread;RSS<=2GiB,scratch<=64MiB;<=120s/financial call and<=600s
new aggregate including tests/failures/restore/cold/cleanup. Conservative external
read/docs/metadata30s included; old grant costs retained separately. Whole16.4
retained<=128MiB,new retained forecast8MiB;diskreserve>=5GiB+512MiBforecast,
RAMavailable>=512MiB,freeinodes>=10,000. Live recheck before and during commands.

Retained lane: `.maturin/q121-16-4/attempt-001/stage3-shared-clock/`.
Only new reproducible cleanup roots below that attempt:
`scratch/shared-clock-pytest` and `scratch/shared-clock-import`. Start with these
absent; keep current venv and offline cache. Host PID/FD/maps/cwd checks before
deletion; preserve source/Git/private data/public packs, old/new artifacts,
all financial packets/logs/JUnit/failure receipts and environments. Freeze source
during commands; terminal cleanup receipt and protected hashes required.

Exit is bounded shared-account acceptance only, not all-guide16.4, observed
venue calibration, long-regime economics, installed-core/PyPI or release proof.
Other data/activity/lifecycle limitations remain explicit.

Machine contract: [admission](stage3_shared_clock_admission.json).
