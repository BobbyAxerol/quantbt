# Portfolio Source - Exact Bar-Loop Matcher Recovery

17November2026UTC, before continuation. First pure gate21PASS/1FAIL, zero
JIT/financial/native/build. Accounting/other-engine AST parity already passed.
The new source test walked nested symbol loops and incorrectly required their
`continue` to finish a calendar bar. Those do not exit the outer `i` loop.

Change only the source assertion to examine the four direct outer-loop exits;
each must retain its exact completion call and the normal end-of-loop call.
Do not alter kernel/counters/expected finance. Preserve FAIL and21PASS, verify
unchanged passed test bodies/dependencies against preimages and deselect those
exact nodes; run both corrected parameter cases and every remaining node.
Resume source gating, architecture/cleanup only, no JIT/native/finance/build.
Fresh successor seal retains original21:00UTChard stop,600s cumulative commands,
all resource/output caps and all previous costs. No automatic runtime launch.

Before successor execution, independent read-only review found a real owner
validation gap: positive leg activity with zero rebalance evaluations was not
rejected. Tighten ONLY the raw validator: no submitted/executed leg words or
associated overflow/integrity flags when rebalance is observed zero. Add five
negative fixtures. No kernel/accounting/recipe change. Because this changes a
dependency of the initial raw tests, rerun the complete relevant cold roster
rather than claiming21reused current PASS. Keep the initial21PASS/FAIL historical;
the prepared node-reuse helper is not executed. All costs/caps/deadline unchanged.

Pre-execution fixture review additionally sets submitted=1when testing an
executed=1/zero-rebalance contradiction, so the intended rebalance guard is
reached rather than the earlier fills<=submissions guard. Matcher is not widened.
Unused second registration/source preimage retained; third seal precedes the
first successor test command. This is not another failed test or account retry.
