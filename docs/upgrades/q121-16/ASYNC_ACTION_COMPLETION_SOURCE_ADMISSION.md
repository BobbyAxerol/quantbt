# Async Action Completion: Source Admission

22 November 2026 UTC; baseline `9564691`. Approved EXM-04/05 inside
Q121-16.7 and the continuing completion contract. This is source/cold work,
not financial execution, a native build, a new research study or release.

## Finding And Registered Contract

The existing `ActionRoster` is a complete authoritative synchronous roster.
Its reducer closes an action when every member outcome is closed. It has no
separate authority for asynchronous orders, debt, claims or settlement. Do not
pass a partial asynchronous roster through that legacy contract.

Add `ActionRosterV2`, preserving the fields and identity of legacy rosters,
with a mandatory immutable `ActionCompletionV1`. The latter binds source,
request, result, observation cutoff, economic terminal time/sequence, available
time, complete membership and pending obligations. It is a reporting witness,
not an account engine, a signature or an automatic native-source certificate.

- Complete membership is required for population statistics. Incomplete
  membership makes the entire closed-action population unavailable, not zero.
- `open` remains open even when all currently known outcomes are flat/closed.
  Its realized member PnL/shared adjustment is retained outside closed wins.
  Whole-action unrealized PnL requires an explicit finite valuation and witness
  in the completion observation. Flat legs do not prove a zero debt/claim mark;
  without that authority report unrealized unavailable, not zero.
- `closed` requires a complete roster, no pending obligations, explicit
  completion witness and every member closed no later than terminal time.
  Availability cannot exceed the declared observation cutoff. Never infer
  completion from flat inventory, package execution success or cancel alone.
- Closure ordering/scope uses authoritative action completion, not the last
  leg close when a later settlement terminates the action. Costs are summed
  once under the existing allocation witness; no fee/funding double deduction.
- Result/cutoff binding, exact integer clocks, duplicate membership, malformed
  metadata and future completion fail closed. Legacy synchronous behavior and
  its JSON/input identities remain unchanged. Optimizer metrics are unchanged.

The first deliverable is this shared typed/reducer contract and meaningful
literal/negative/compatibility tests. Automatic generic/financial/native action
production remains OPEN until its own actual authority is exported and joined;
helper tests do not certify those routes or final installed artifacts.

## Test And Resource Admission

Literal controls: closed legs with a pending order/debt/claim; delayed settlement
closure and scope ordering; unsealed membership; foreign result/cutoff; missing
costs; signed funding; once-only shared costs; mixed open/closed actions;
duplicate member ownership; immutable metadata and legacy identity. Reuse
existing ledger/oracle/overflow and synchronous campaign source tests by exact
source where valid. Any disabled-JIT test is source parity, not nopython proof.

Fresh source lane: start 02:40 UTC, hard stop 04:42 UTC; <=600 command seconds,
<=180 seconds/command, one worker/thread, RSS<=512 MiB. Scratch<=64 MiB,
retained<=48 MiB plus 8 MiB publication; keep available RAM>=512 MiB and disk
>=5 GiB plus remaining 120 MiB peak; >=10,000 free inodes. Retain all FAILs,
pre-edit images, full JUnit/collection/progress and command costs. No native,
account, optimizer, JIT compile, network, CI or publication.

Before source edits capture genuine original source/document images. Freeze
after all writers stop; run pure/negative and architecture gates. On failure
save diagnostics first and prospectively register only affected/unrun recovery.
Close with two inherited hash checks, host PID/FD/maps checks, removal of exact
ignored inactive scratch only, cleanup receipt and a local commit. Source
changes invalidate affected final core/installed proofs, not native economics.
