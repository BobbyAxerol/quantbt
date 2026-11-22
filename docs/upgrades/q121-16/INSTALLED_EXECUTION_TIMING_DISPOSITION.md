# Installed Execution Metadata Timing Disposition

Cold source diagnostic found one extra equality dimension in I03:
`metadata.execution_counters.native_step_ns` is accumulated from
`perf_counter_ns()` by `native_event_chronological_batch_runtime.py:69`.
2,417,923 versus2,426,139ns are independent observations, not accounting drift.
The full difference tree and both failed cold receipts are retained.

Prospective remaining cold gate: retain/check both non-negative integer timing
values, compare every other metadata value after exact declared-root mapping,
and compare all16other result fields/full reports/text. Do not claim bitwise
timing equality, full metadata byte equality or a speed result. Any additional
unexplained difference fails. Reuse I01/I02 cold pairs already qualified; inspect
I03/I04 from their saved outputs only. Four narrow tests plus the outstanding
cold/architecture/docs/distribution gates; zero account/optimizer/build/network.
All previous caps, source600seconds (including20seconds diagnostic allowance),
resource limits and23:25:29UTC hard stop stay unchanged.
