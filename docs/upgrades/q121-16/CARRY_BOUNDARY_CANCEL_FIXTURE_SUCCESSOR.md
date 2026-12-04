# Carry Source Boundary - Typed Cancel Fixture Recovery

The first new suite retained34PASS, then rejected a test fixture before callback
dispatch: its cancel command incorrectly supplied place-only fields. The real
`OrderExecutionCommand` guard correctly rejects these fields. No native/account
ran, and the financial multi-TP ingress correction is unaffected.

Change only that fixture to `command_id=1, action="cancel", order_id=1`, keeping
the actual typed constructor/guard, original exception identity and staged-
command assertions. Preserve the original FAIL/source preimage/cost. Requalify
the two parametrized nodes of this changed function plus remaining nodes;
reuse34unchangedPASS after exact source/dependency verification. No production,
matching, risk, accounting or estimator change. Same600-second command cap,
04:12UTC hard stop and all resource/output limits. After PASS continue only
the registered source import/regression/architecture/custody gates.
