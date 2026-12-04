# Reactive Ledger - Historical Fixture And Prelaunch Recovery

The first new ledger suite passed. Regression retained 217 PASS, then stopped
because an existing close-order test asks `git show` for the exact historical
`3e65ebc:src/quantbt/optimization/work_capture.py`. The source-only guard correctly
forbids spawning Git. Use the already retained, byte-identical historical
reference from the preceding calendar-source lane only for that exact command
and argument mapping. Keep subprocess/native/financial guards for everything
else; no production or test-body change. Check the reference against Git once
in preparation and pin it before continuation.

The controller also attempted cold read before regression had terminated;
the runtime-owner lock rejected it before the child was started. Keep its
entry/rust pins and a separate prelaunch failure receipt. This is an operational
failure, not a cold or financial PASS. Charge a conservative additional second
for this controller attempt; no native/account was invoked.

Preserve both original failures. Reuse the exact 217 PASS node identities only
after verifying their source/dependency pins unchanged. Run the failed fixture
and remaining regression nodes in one new source successor; then cold read in
its own new entry, strictly after the preceding command has terminated.
No reset of the 600-second command budget, 03:52 UTC hard stop or other caps.
No account, optimizer, native import, fork, build, benchmark or default change.
