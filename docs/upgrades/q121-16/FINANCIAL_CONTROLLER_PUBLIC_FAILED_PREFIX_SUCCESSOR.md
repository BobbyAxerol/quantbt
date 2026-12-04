# Failed-Prefix Cold Oracle Successor

20 November 2026 UTC. All eight accounts have executed once. A08 stopped at
the preregistered received400lots, preserving cash997.9688USD, realizedPnL-2USD
and fees0.0312USD. Its complete packet/error/source/counters are retained.

The admission incorrectly expected terminal NAV997.9688 and no failed event.
This was an oracle/admission error: existing `feedback_financial.rs::result`
supplies no valuation for a failed callback and returns INCOMPLETE; existing
`orders/control.rs::fail_order_callback` retains last_decision_event and poisons
the owner. Do not change that policy or native output to satisfy the fixture.

Correct only independent cold expectations: NAV must be null/statusINCOMPLETE;
cash997.9688 is a cash-only reference, not certified NAV. Require the positive
original failed-event ID to agree across original full packet and source getter.
Its exact scheduler-ID derivation is not independently witnessed here. Range
completion stays1, residual400 is not flattened, uncertainty remains null.
Preserve the original FAIL, old numeric-NAV expectation/preimages and all costs.

Four new negative tests reject invented terminal valuation, promoted completion,
wrong cash and flattened residual. Requalify affected source/harness tests then
cold-audit original A08; no new accounts/native calls/optimizer/build. Existing
seven successful financial cases and immutable inputs remain intact. All caps
and hard deadline stay unchanged under prospective completion authority.
