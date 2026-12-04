# Isolated Mode1 Return Custody And Source Roster

16 November 2026 UTC. **SCOPED_COLD_PASS / NATIVE_AND_PUBLIC_PENDING**.
[Admission](ISOLATED_OWNER_SOURCE_PREPARATION_ADMISSION.md),
[machine index](isolated_mode1_custody_roster_result.json),
[cleanup](../../maintenance/Q121_16_7_MODE1_CUSTODY_ROSTER_CLEANUP.md).
This extends, rather than replaces, the earlier
[isolated source report](ISOLATED_OWNER_SOURCE_REPORT.md).

## Implemented Scope

Detached worktree commit `7aef873`, not merged into the active checkout:

- `mode1167_custody.py` observes the original legacy delegate exactly once,
  retaining its original request/task binding and opaque return before later
  bridge bookkeeping. It preserves the original return/exception, bounds the
  owner slots, rejects nested/foreign ownership and restores its hook.
  Persistence failure remains a post-call failure, not a fabricated native
  execution failure. No native getter, account replay or serializer is used.
- `mode1167_roster.py` derives the frozen Mode1 source-task expectation from
  the original full attempt/candidate records and resolved configuration.
  Sixteen attempts are distinct from appended post-selection records;
  duplicate proposals do not become scoring tasks. For U unique attempts and
  S shortlisted candidates, expected tasks are `4U + 8S + 1`, at most 129.
  The familiar 61-task example is not hardcoded as the expected result.

The independent roster compares original planner identities, not native-derived
expected values. Matching source tasks does not certify account starts, scored
observations, financial results or performance. Caller-supplied equal hashes
are not authenticated by equality alone; the exact two factory source hashes
were separately checked, while actual public-table integration remains pending.
Global Mode1 is retrospective/OOS-participating selection, not causal OOS.

## Executed Evidence

121 new cold nodes PASS, including original-error/KeyboardInterrupt custody,
post-return bookkeeping/writer failure, capacity/thread/nesting guards,
proposal-dependent rosters, ties, duplicates, provenance and planner mismatches.
All native, financial, optimizer and runtime-I/O denial lists are empty.
The prior 2,193 source pins are unchanged: 167 earlier nodes remain valid,
giving **288 current unique cold nodes**, not 288 new executions.
Architecture PASS without increasing a threshold. Rust remains uncompiled.

New test gate: 17.470423 s wall including guards, peak owned RSS 89,247,744 B.
Architecture/host audit: 16.941611 s. Cumulative source charge is
219.222158/300 s, including the conservative preparation/agent/read bookings;
the original 09:42 UTC stop was not reset. No finance/native/build/network ran.

## Custody And Remaining Gates

Host audit checked 159 PIDs and 3,326 protected files. No scratch existed;
zero files/links were removed. Final free space was 11,344,220,160 B with
6,056,963 available inodes. Observed free change -1,564,672 B occurred while
Carry wrote its archive and is not attributed to cleanup.
Worktree allocation was 80,834,560 B, including 7,053,312 B proof allocation;
these inclusive sizes must not be added as independent disk demand.
The original Carry seal and all pinned source/artifact inputs were revalidated,
without touching its runtime lock, PID, configuration or wheel.

Still required: reference-aware whole-public/research graph custody, full
original native/scalar outputs, actual public census, unified legacy-owner
coverage, native parity/reset/cancel/soak and matched Mode1 measurements.
The running Carry study and final16.8 artifacts/consumers are separate gates.
No phase/goal completion, performance improvement or release claim is made.
