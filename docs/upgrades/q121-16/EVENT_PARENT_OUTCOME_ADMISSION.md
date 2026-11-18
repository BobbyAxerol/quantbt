# Late Parent Outcome Authority

18 November 2026 UTC. Baseline `110a7fc`; under the continuing
[completion contract](COMPLETION_EXECUTION_CONTRACT.md),
[16.7/EXM-02](../../../upgrade/implement.md#q121-16-7),
[execution clock](../../contracts/v1_1_execution_clock.md),
[guide15](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-15)
and [guide42](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#v14-testplan).

## Frozen Decision Contract

At the child's effective placement, resolve its parent reference to the latest
accepted revision/alias binding. `ON_PARENT_FIRST_FILL` requires a positive
actual fill; `ON_PARENT_FULL_FILL` requires completion of that revision's
accepted demand/leaves, not the legacy terminal `FILLED` label. A clipped
3-of-10 legacy fill proves first, not full. An accepted amendment governs
subsequent demand; a replacement starts new facts and rebinds inherited aliases.

Eligible late children activate at their own effective bar, never retroactively
at the parent's earlier fill. A known terminal accepted parent without the
required outcome rejects the new attachment with explicit reject code7,
`PARENT_OUTCOME_NOT_ELIGIBLE`. Unknown/future parents remain visibly waiting.
Preserve the legacy disposition of already-waiting full-fill children after a
clipped terminal parent; do not silently mark them fully protected. Self/circular
attachment to the child's prospective alias set is rejected, not guessed.
Activation events identify the resolved physical parent's primary ID; the
submitted alias remains in the child command. Existing clocks/prices/fees/
funding/margin/quantity rules and reduce-only checks remain authoritative.

Maintain compact `ever_filled`, `full_fill_reached`, `terminal` facts and primary
ID independent of optional reporting retention. Do not retain whole terminal
order/strategy graphs just to answer a later child. Facts belong to one session,
never share mutable state across candidates; reset/release removes them.
History cost is O(accepted revisions/IDs), explicitly **not active-order-only**.
Rust uses the existing10,000,000total-order bound, not an invented unlimited
credit/order model; Python uses finite input/runtime command budgets.

Per-bar Rust retry/abort must undo only changes in that bar; no full historical
map/vector clone per bar. Full committed in-process checkpoints may copy the
compact facts explicitly and must restore them. Counters/capacities make the
new owner visible. Future facts/alias replacement or a rolled-back fill cannot
authorize an earlier child. A waiting GTD child expires before matching just
like any pending working order; current static active-only expiry is included
in the original-route diagnosis and correction.

## Implementation Boundaries

One focused Rust parent-fact store, one Python compact outcome/alias owner,
and the existing static array state/session owners; no new account engine or
endpoint. Use existing accepted quantities and replacement chains. Add a raw
`native_event_parent_outcomes_v1` capability and canonical late-attachment
capability; old wheels must not silently claim the new behavior. Parent-dependent
requests require it before native mutation. Keep API0.4/core ABI0.5 and approved
candidate core1.2.1/native0.4.4. Source changes alone are not native qualification.

Historical stop-limit ambiguity remains separate required work: preserve current
per-fill zero when appropriate; later add distinct monotone history/bar custody,
not enum OR or rewriting all fills as ambiguous. Intrabar-parent protection
chronology, generic TP/SL policy and closed-trade metrics remain open as well.

## Required Proof

Before patch, retain fixed original static/reactive controls for late full/first
attachment, clipped demand, waiting expiry and chained aliases. Then test
long/short, V2/V3, audit/minimal/score, amend/replace, partial versus full,
unknown/terminal parent, cancellation, expiry, reset and missing facts. Full
public objects are persisted before assertions for **all three** financial
entry methods (`run_orders`, `run_order_commands`, `run_strategy`). Count calls
separately from physical starts. No completed optimizer/account is rerun merely
for a receipt. Rust unit witnesses cover facts, aliases, retry/abort/commit,
checkpoint, integers beyond2^53, reset/capacity and existing partial liquidity;
they are authored here, not compiled/executed or called PASS.

Two disjoint source workers may implement Rust storage and integration while
the parent handles Python/static. No test/native/build command while writers
are active. Seal after reviewing all writers. Run interpreted source/cold/
negative/architecture/generator checks; native imports and JIT are denied.
Compiled Rust/Numba/exact-wheel/installed proof requires later admission.

## Resource And Cleanup Contract

Fresh `.maturin/q121-16-7/attempt-001/event-parent-outcome-source-01`;
three-hour wall from initialization, source commands<=1,200s cumulative with
failures/closeout, <=120s/command. One test worker/numeric thread, RSS<=512MiB,
availableRAM>=512MiB, retained<=96MiB, scratch<=64MiB, publication<=8MiB; keep
5GiB plus whole168MiB forecast and >=10,000free inodes. At most512Python public
financial invocations,0native/JIT/build/optimizer/network/private alpha/CI/release.

Capture every existing changed-source/generated-document preimage against the
previous matching-frontier final custody **before edits**. Preserve owner plan
hunk, all FAILs, exact artifacts and science. Cleanup only exact inactive scratch
after host PID/cwd/maps/FD checks and full protected hash readback. Parent facts
and checkpoint source debt must be reported explicitly; no phase/release PASS
from helper tests or an unbuilt capability declaration.

## Rust Storage Interface

`ParentOutcomeStoreV1::new(max_records)` owns primary-ID and flag vectors plus
alias->revision mapping. `register(primary_id, aliases)->Result<Option<usize>>`,
`lookup(alias)->Option<ParentOutcomeFactsV1>`,
`observe_fill(Option<usize>, full)->Result`, `mark_terminal(Option<usize>)->Result`.
Facts expose `primary_id`, `ever_filled`, `full_fill_reached`, `terminal`.
`begin/retry/commit/abort` journal changes, retry keeps the transaction open.
`snapshot/restore_snapshot` are explicit committed full copies. `clear` and
`release_excess_capacity` handle reset ownership; counts/capacities are available.
No allocation failure, stale revision or nested transaction is silently ignored.
