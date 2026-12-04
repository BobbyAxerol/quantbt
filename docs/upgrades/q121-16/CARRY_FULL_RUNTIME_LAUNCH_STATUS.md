# Full Carry Runtime: Launch And Independent Source Progress

16 November 2026 UTC. **RUNNING / NOT_STUDY_OR_PHASE_PASS**.
[Prospective admission](CARRY_FULL_RUNTIME_ADMISSION.md),
[completion scope](COMPLETION_EXECUTION_CONTRACT.md).

## Actual Launch Gates

| Gate | Observed result |
|---|---|
| Current 114 preparation, source/native/dependencies/capacity | PASS; zero accounts, 22.783919 s plus 30 s conservative preparation booking |
| Fresh runtime seal | 7,977 pins, 2,069 source entries; SHA256 `698aa1e6cee9d92d93f18acb0230999563bba1f17a2f7402ebbf1c82411c58db` |
| Exact wheel staging | PASS, 36.405675 s, zero account slots; peak scratch 6,057,984 B |
| Origin/handshake public surface | PASS, 39.337736 s, zero account slots; peak scratch 6,062,080 B |
| Detached single controller | Host PID 444917, process start ticks 118713079; started 07:38 UTC, no automatic retry |
| Durable study entry | At most 4,121 financial slots, 128 attempts x 28 folds; original ledger, not slots/PID, determines actual starts |
| First retained origin | January 2022; all 128 attempts logged, 75 candidate records and 16 observer outcomes; not a 75-account or full-pool-forward claim |

Controller receipts live under
`.maturin/q121-16-7/attempt-001/carry-full-runtime-01`; admission/launch custody
is in `carry-runtime-admission-01`. The log has entered the second monthly
study. No study result, aggregate actual-work census, mature-meta qualification,
final account/replay or complete archive readback is asserted yet. No completed
optimizer, P-TA, P-EXEC or previous account was rerun for this launch.

Keep the full admitted method, 20 h study / 22 h command / 24 h wall ceilings,
6 GiB physical retention / 128 MiB scratch / 2 GiB RSS, one financial worker
and numeric thread. The 18.908802 h estimate includes separate complete account
readback and headroom; it is not a promised completion time or measured speedup.

### Allocation Cache Observation

The create-only zero-account admission receipt and background-launch custody
completed outside the study lane after its seal. At study entry the fresh
global scan gives 1,285,206,016 B minus 1,576,960 B own retention =
1,283,629,056 B other-lane allocation, **12,288 B above** the seal's cached
1,283,616,768 B. Four fixed small receipt/log members can contribute at most
16,384 B after seal; no source/artifact/account/evidence mutation occurred.
Retain this narrow operational variance under the completion recovery contract,
not an assertion that the old other-tree freeze was literally exact.

Do not edit the live seal. The actual fresh entry and physical-disk guard still
reserve the whole admitted peak, and even full 6 GiB own retention leaves over
800 MiB under the 8 GiB global cap. Reconcile the finite difference with an
independent fresh scan at closeout; unexpected other-tree growth remains a
failure, not permission to grow the cap. No other `.maturin` writer is admitted.

## Isolated Source Preparation, Not Active-Source Changes

To avoid changing sealed Carry dependencies, source work uses only the sparse
detached worktree `upgrade/local/q121-16-7-owner-followup`, under its
[separate admission](ISOLATED_OWNER_SOURCE_PREPARATION_ADMISSION.md).
Selected initial allocation was 73,564,160 B; reserve the full additional
160 MiB peak alongside the study and 5 GiB disk floor. No build or competing
native/financial/optimizer worker is allowed. Nothing is merged automatically.

Commit `303aced` in that detached worktree contains the status-aware Mode1
transport, not a public-factory execution: **39 fresh cold nodes PASS**,
1.967752 s, 71,258,112 B peak owned RSS, exact source subset unchanged and all
native/optimizer/financial/network denial lists empty. It preserves the full
closed legacy ledger and all six units/statuses, distinguishes measured zero
from N/A, keeps old arms unavailable and never promotes counter equality to
financial/roster/timing certification. Full public result/owner custody,
independent proposal-derived roster and runtime/profile remain required.

First generic-boundary collection FAIL (1.552930 s, zero nodes/accounts) is kept;
the narrow successor permits exactly seven detached modules and tests rejected
execution/optimizer imports. The exact first test source is recovered and
authenticated against its original SHA256, not overwritten. Host read-only
empty-scratch audit PASS: 152 PIDs / 144 protected files, no disposable scratch
existed, zero files/links removed and zero observed free-space change. The
active Carry lock is untouched. These are partial-source proofs, not full-tree
architecture/native/public qualification; the delegated target-WFO bypass
source author must finish before that broader source gate.

## Still Required

- Full Carry completion, selected score/audit accounting, actual-work/attempt
  reconciliation, report, exhaustive readback and host cleanup.
- Remaining actual-work owner families; independent Mode1 diagnostic and
  matched regression/affected measurements, with old INCONCLUSIVE results kept.
- [Reset/cancel/soak witnesses](REMAINING_RESET_CANCEL_SOAK_MAP.md), including
  genuine process RSS/FD/worker observations rather than a `tracemalloc` alias.
- Final 16.8 affected artifacts/installed consumers, 310 requirements / 96 work
  packages, docs/privacy/migration and local handoff. No CI/push/release.
