# Q121-09 Canonical View Data

This is data/field certification, not Q121-15/16 chart rendering or a venue
matching certificate. Prices, lots, quote budgets and native money remain
different units. Join by exact IDs, never float timestamps or display aliases.

| View | Actual Source | Meaning / Mask |
|---|---|---|
| Source timeline | Immutable `OrderExecutionBundle.liquidity_bundle.events` held by the caller; observed proof retains the exact normalized request facts | Economic/source-activation, available, received, epoch/sequence, snapshot/reset/gap and ordered absolute/delta rows. This full audit input must never be embedded in a strategy callback. |
| Profile and units | Native `order_execution.liquidity` plus native order-instrument output | Schema/model/revision/fidelity, maximum depth per side, age, participation; price/quantity quantum from the declared instrument. Current provider rules are not historical venue certification. |
| Final book | `liquidity.level_keys/sides/values/valid` | Keys `(symbol,epoch,sequence)`, exact price/displayed/consumed/available/known-at. Validity is as-of age/depth/source eligibility. Zero payload is not evidence outside a false mask. |
| Modeled queue | `liquidity.queue_keys/sides/values/valid` | Own order/epoch/priority, price/remaining/external-ahead/own-ahead/time. No row means unestimated/unsupported, not zero ahead. Rows are a conservative model, not venue queue ranks. |
| Client source knowledge | `context.observations.known_liquidity_*` | Only delivered source size/price/availability, readonly buffers with validity masks. No consumed/available exchange overlay getter; unavailable/future quotes are never joined backwards. |
| Execution timeline | Existing `order_execution.report_*` and final `order_*` buffers | Actual per-level fills, actual role/fee currency, accepted demand, working and terminal remainder. Quote-demand counts cannot be summed as lot quantities. |
| Account and risk | Existing native currency account/carry/risk output | Only this owner supplies balances, positions, cashflow, valuation and collateral/risk. Missing canonical return panels do not become Sharpe/trade statistics. |
| Visited work | Named liquidity/queue counters | Source/level entries, actual depletion, prints/grants/external progress, gaps/resets. Score/compact retain counters but omit detailed book/queue arrays. |

Full source-event path data above is the already supplied immutable audit tape,
not a second native result history or replay engine. Final consumed-overlay
rows are final-state facts; do not present them as a fully sampled time path.
Full financial execution is never reconstructed by a renderer. Trace detail
omitted by retention is `OMITTED_BY_RETENTION`, not zero activity.

## Panels And Exact Oracle Bindings

- Completion/size: actual filled lots and terminal remainder versus accepted
  target, with parent/task IDs separate. `test_fok_*` and observed boundary
  receipts require no ghost FOK depletion and exact one-lot shortfall.
- Book/fills: source snapshot/update/gap/reset timeline plus actual executions;
  shade inaccessible/stale intervals. `test_gap_*`, `test_depth_cap_*` and the
  independent seeded overlay oracle bind D/C/A and source ordering.
- Queue/cancel: modeled external/own ahead, receipt versus actual boundaries;
  `test_cancel_effective_boundary_*`, amendments and qualified-print oracles
  bind cancellation priority and prevent reuse by later orders.
- Bar/synthetic: explicit end-of-bar ex-post participation, not invented intrabar
  history. Only pre-close eligible orders may use close capacity; masks/labels
  distinguish this from observed book and causal synthetic event tapes.
- Cost/fidelity: depth/spread/delay versus commission and missing opportunity.
  Actual fill prices already contain their depth/spread component. Do not charge
  flat slippage again. Additional impact is off; scenario bands are model
  uncertainty, not live confidence without an observed calibration cohort.

Research plots can consume these inputs/outputs at the cold reporting boundary.
No plot, DataFrame, per-bar Python report row, implicit audit replay or new
HTTP/portal surface is introduced in Q121-09.
