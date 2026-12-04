# Rejection Ledger: Typed Fixture Successor

23 November 2026 UTC, same source-only grant/hard stop 18:43:09.
The first green run retained 142 PASS / 3 FAIL. All three failures are invalid
negative fixtures rejected by CapturedSpan before the reducer: COMPLETE or
PARTIAL cannot carry an exception; FAILED requires an exception type.

Preserve the failed fixture bytes, XML/log/receipt and all cost. Change only
the six-case new negative test to assert the exact first ingress rejection
for those three invalid objects; the other three still check unavailable
ledger totals. Do not change production, constructor guards or matchers.
Invalidate all six cases in that changed function, reuse the other 139
unchanged PASS nodes, and run those six plus the remaining affected pure
capture/native-schema/reducer suites and architecture. No financial/native
execution/import, staging/build, budget/deadline reset, CI or release.
