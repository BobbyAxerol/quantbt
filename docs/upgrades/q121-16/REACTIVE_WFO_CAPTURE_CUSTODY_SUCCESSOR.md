# Reactive WFO: Invalid Finite Number Custody

18 November 2026 UTC. Initial source gate: 312 PASS/one FAIL, zero native or
financial execution. Keep JUnit/log/receipt, original source preimages and all
35.467061519 seconds. This is an identified source-custody defect, not evidence
that a floating-point native counter is valid.

Allow exact finite Python floats in the bounded raw JSON detacher, so a bad
`execution_crossings=1.0` or `commands=1.0` can be retained before validation.
Do not coerce to integer, normalize booleans, accept nonfinite floats or relax
the typed counter/envelope validators. Their existing negative assertions must
still reject those payloads and preserve the original exception/capture error.

Reseal a versioned successor. The collector change invalidates its source tests;
run the complete affected source roster plus architecture, retaining/reporting
the old 312 PASS separately rather than adding them to unique totals. Same
600-second source budget/180-second final allowance, caps and 13:00 UTC stop;
no optimizer/account retry, native load/build/network/CI/release.
