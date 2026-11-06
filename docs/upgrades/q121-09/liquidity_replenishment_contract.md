# Q121-09 Liquidity Reconciliation Contract

**Status: OWNER_APPROVED / LOCAL_CONTRACT_GATES_PASS / FINAL_CLEANUP_PENDING.**
Owner approved the recommended shared-liquidity/sequence/gap/reset/model contract
on2026-11-06 Asia/Saigon. Versioned details below register its implementation
before outcomes; this approval is not a passing runtime oracle.
It elaborates W01/W03 of [phase09](../../../upgrade/implement.md#q121-09).
The [source inventory](source-integration-inventory.md) describes what exists.

## State And Units

One immutable source tape/spec is shared by independent runs. Each scenario/run
owns its mutable reconstruction, consumed overlay, queue state and source cursors
inside the existing execution session. Orders within a simulated venue/run share
those budgets. No mutable account/order/queue state crosses candidates.

For each `(venue, instrument-definition, side, canonical-price, source-epoch)`:

- `D`: nonnegative observed displayed quantity in exact lot counts.
- `C`: nonnegative simulated-consumption overlay, bounded by current `D`.
- `A = D - C`: eligible residual displayed capacity, before access/risk/order caps.

Financial cash, basis, fees, margin and reservation state remain in the existing
financial journal, not in `D/C/A`. Quantity and price scales are frozen by the
instrument definition. Unknown depth is not infinite capacity or observed zero.

## Recommended Versioned Overlay Policy

Versioned implementation policy: `displayed_overlay_clip_v1`; not a venue enum.

1. Normalize an eligible absolute update to `D_new`; a genuine delta first
   computes `D_new = D_old + delta` in exact arithmetic. Negative result is an
   integrity error, not an implicit zero or wrapped count.
2. Reconcile `C_new = min(C_old, D_new)` and `A_new = D_new - C_new`.
3. A committed simulated fill of `q <= A` increases `C` by `q`. A failed preview,
   FOK, financial commit or publication admission cannot consume any budget.
4. A repeated unchanged snapshot leaves `D/C/A` unchanged, even when delivered
   with a later legitimate sequence. Re-reading a source fact is not fresh size.
5. An observed removal to zero clips the overlay to zero; a later, genuine
   sequence-valid addition can supply new size. Preserve tombstone/sequence
   provenance so an old snapshot cannot masquerade as that addition.

This policy assumes new displayed increments are eligible replenishment, and
does not infer which historical cancellation/trade removed which counterfactual
unit. It is a declared approximation, not hidden-order reconstruction. A stricter
persistent-consumption-until-reset policy is a different possible model, with
more starvation; it must not be silently substituted after results are seen.

Independent small-book oracles will now register and exercise unchanged snapshots, increases,
decreases below the overlay, delete/re-add, partial fills and failed precommit.

## Identity, Sequence, Gaps And Reset

The provider adapter declares sequence scope, absolute/delta interpretation,
heartbeat convention and reset lineage. Never compare sequence IDs from different
instruments/channels as a global counter or invent `seq+1` for a feed that does
not promise it. Preserve source order and exact content hashes.

Same identity/content is idempotent. Same identity with changed content rejects;
changed data must be an authorized revision with invalidation provenance. New
identity with unchanged displayed size still cannot refill the consumed overlay.
These rules extend08 opportunity identity, not replace it with snapshot equality.

A gap/out-of-order conflict invalidates affected matching until an eligible
resync snapshot establishes a new declared source epoch. Do not forward-fill an
old valid book across that gap. Actual historical fills/account state are not
rewound or flattened when market data becomes invalid.

Proposed resync behavior: new certified epoch resets displayed overlay and
re-estimates modeled external queue; preserves working orders, pending cancel,
financial reservations and committed fills. Record this as an estimation reset,
not proof that counterfactual consumption vanished at the venue. An exact retry
of the same reset/epoch does not reset again. An ordinary snapshot cannot create
an epoch merely to restore capacity. Reset effects and affected claims are
explicit in audit output.

## Shared Book/Trade Consumption

Taker walking uses only accessible, fresh, eligible price levels and respects
the order limit before fees. Truncated depth leaves an honest unfilled remainder;
no synthetic continuation is added without an explicit different model.

Passive fills require eligible aggressor evidence, a declared queue estimate
and one global trade-print budget. A print cannot fund multiple own orders beyond
its total quantity. Updating displayed book size from the linked source message
is not a second fill event. Never subtract the same source trade twice as both
an independent synthetic trade and a replayed duplicate.

Book and print ordering follows actual source/causal metadata. If cross-stream
ordering is unresolved, mark the interval ambiguous and do not certify a
queue-dependent causal fill by choosing a convenient same-timestamp order.
Queue cancellation allocation is separately declared in
[queue/latency limits](queue_latency_limits.md).

## Atomicity And Financial Integration

A multi-level match plan is a bounded immutable proposal over the current
book/order/account generations. The financial owner previews all price-level
fills, per-fill basis changes, native fees, risk, reserve deltas and publication
capacity. Commit money and matching consumption together under the existing
transaction contract; stale preview/error cannot leave partial depletion.

Single-order FOK requires its whole accepted demand across eligible levels.
Independent FOKs are not an atomic spread/package. Price-level aggregation must
not change fee minima or directed rounding. The current explicit multi-price
basis guard is removed only after per-operation observation has actual proof.

## Causality, Reset And Reporting

Venue matching uses exchange-known events; client observations use declared
availability/receipt. The strategy must not read internal future tape, physical
unreceived fills or final bar volume through a book convenience getter.

Reset/reuse tests must compare fresh and reused scenarios, include exception
paths and retain source/model/data identities. RNG keys, where explicitly used,
depend on scenario/instrument/task/source-event identity, not worker order.

Canonical output keeps observed `D`, simulated `C`, eligible `A`, side/price/lot
units, source epoch/sequence/reset/gap, staleness/truncation/accessibility and
actual fill/reject/unfilled reason. Missing information stays masked, not zero.
No chart/report calculates an alternative cash account.

## Approval And Evidence Boundary

The recommended contract is owner-approved; any different scientific policy
still needs explicit version/review. Implementation, contract-conformance,
observed-data integration and empirical calibration are separate statuses.
The final [phase report](phase-report.md) is authoritative for source/artifact,
terminal cleanup and claim-specific scope. Local matching is not venue calibration.
