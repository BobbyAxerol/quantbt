# Native Work: Unconfigured Submission Domain

2026-11-15 05:18UTC, original06:12:20UTC/1800s combined caps unchanged.
Owner04 completed all pending engine targets and FFI:623distinct engine tests
and21FFI tests currently prove that source, with90coldPASS and originalFAILs kept.

Final source review identifies one additional applicability edge: direct Rust
submit_order_commands on an account without any input Order actions records
the attempted elements but its input-only order_contract flag stays false.
The call is rejected, yet its real submission must not be labeled N/A.
Set order_contract when the existing submission observer is entered, including
an empty rejected API batch. No account/order/clock, predicate or counter-unit
change. Add a literal no-Order-input negative case.

Successor native-work-owner-05 reuses90unchanged cold nodes, requalifies the
affected engine/FFI closure on the shared owned compile cache, and performs host
cleanup. Earlier RustPASS remain historical, not counted twice as final tests.
Keep original failures, all costs and caps; no wheel/public finance/study/CI.
