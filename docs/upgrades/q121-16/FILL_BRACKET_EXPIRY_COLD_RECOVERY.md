# Expiry Versus Policy-Termination Cold Recovery

21 November 2026. E01completed its account and full packet/report/history capture
before an overly strong oracle assertion failed. The saved native-report-applied
frontier5already passed G02: stop6Expired, TP4working and reserved, pending stop10.
Subsequent same-clock retries hit the registered action budget, giving
`MAXIMUM_ACTIONS`; the existing `stop()` then requests cancellation of all live
children. TP's request still has GTD100, but it is explicitly Canceled at5by the
policy, not Expired100. NAV2000and all source clocks/amounts remain as admitted.

Sources: `orders/algorithms_v1/execution.rs::place_child` reserves bounded action
capacity then calls `stop(MAXIMUM_ACTIONS,MaximumActions)`; `state.rs::stop`
requests cancellation of live children. Existing expiry-budget unit tests assert
this behavior. Thus the original expected terminal reason was not justified by
the registered contract. Preserve FAIL, exact packet, diagnostic and all costs.

Correct only the cold oracle: still require the first expiry5boundary, unchanged
stopGTD5on every retry, TPGTD100at every captured request and horizon100. Require
an explicit TPcancel command/time plus MAXIMUM_ACTIONS evidence for the earlier
Canceled terminal. Reject coupled expiry, missing policy reason, missing cancel,
shifted TPdeadline and moved stop expiry. No runtime/accounting/recipe/tolerance
or cap change. Add negative pure fixtures, then cold-audit the saved E01once;
create a separate recovery receipt, never overwrite its failed supervisor or
replay its account. Fresh source/artifact identity before only E02/E03finance.

Keep original source/current tests and requalify the small suite; an existing
input manifest is verified byte-for-byte, not overwritten on source recovery.
All limits/costs/19:00UTC deadline remain; three total account slots, no build,
optimizer, CI/release or automatic financial retry. Stop again on new failure.
