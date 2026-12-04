# Q121-03 Scheduler Semantics

This is a local runtime foundation, not venue or multi-currency execution
certification. The source is `quantbt_engine::session`, including its optional
`causal_clock` module. No second account, worker pool or financial loop exists.

## Existing Bar Contracts

The v2 next-bar-close and v3 next-open lifecycle ordering remains unchanged.
Existing target/static/IR/package fast paths still call FullSession's canonical
step. The new optional event clock is not silently activated for those routes.
Bar-derived fills remain modeled `BAR_CONDITIONAL_EXECUTION`, not observed
tick-causal intrabar feedback. Public callbacks run at completed-bar boundaries.

## Explicit Event Policy

`BoundaryFirstV1` is a modeled policy with its own version, not a universal
exchange rule. Source-sequence and explicit cause edges are eligibility
constraints before phase priority and numeric semantic-ID tie-breaks. Aliases,
venue spelling, worker IDs and batch arrival order are not priority keys.

The independent same-time boundary golden is funding, expiry, cancel-effective,
execution. Another golden requires primary fill, feedback, decision, hedge
arrival, hedge fill even when venue-name order would be the reverse. These are
ordering witnesses only; financial entitlement/posting rules belong to04+.

An owner admits a complete external prefix and seals its inclusive horizon.
External rows inside a sealed horizon are rejected. Causally generated events
require dispatched/known causes and a later logical microstep or timestamp.
Unknown causes, cycles, retrograde source/cause ordering, unsupported phases,
duplicate IDs/sequences and capacity/microstep overflow reject atomically.
Limits include dispatched metadata; no silent eviction loses duplicate/cause
history. The bounded ready-set scan is not a high-throughput L2 matcher claim.

## Commit And Continuation

Clock dispatch is not a financial commit. The existing session owns the clock
together with mutable execution state and the current-bar transaction snapshot.
Retry/abort can restore tentative same-bar work. Explicit commit publishes a
bar watermark; after that, output errors preserve fills instead of undoing them.
Future financial handlers must extend this integration and its coverage rows;
calling the foundation phase does not certify their postings or reservations.
