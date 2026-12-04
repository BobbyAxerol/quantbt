# N04 - Exact Request-Stream Encoding Optimization

One measured hotspot, not a methodology or correctness repair. The fixed
carry-IS13 profile attributes 11.988/16.692 profiled seconds to five existing
request-identity traversals. All five calls, including before/after callback
and scorer provenance checks, remain. No request identity/version/field/order,
account, source clock, Ridge, sampler, fee, risk gate or default changes.

Only per-call encoded immutable atom bytes (<=4096 entries, <=256 bytes each)
and frozen dataclass layout/key prefixes are reused. No result/subtree digest,
global/cross-request cache, private scoring bypass or new witness authority.
The same complete byte stream enters SHA256; signed zero, UTF8, tagged scalar
types, all fields/revisions, alias occurrences and rejection/cycle behavior
must match the original independent encoder exactly. Memory is released when
the function returns; no candidate/account/RNG state is retained.

Before financial ablation: collect/run independent stream/hash/rejection tests,
including actual tiny core requests, plus unchanged transport/isolation/stats
and custody controls; run architecture on the new source. Then perform one
descriptive hash-only comparison on the exact carry-IS0 prepared request:
one disclosed warmup and five alternating measurements per encoder, original
versus candidate, with every hash equal. This is no financial execution and
not the public20-pair performance gate. Retain all timings, no trimming.

Only after all gates PASS, admit control11 `carry-is-0-opt1`: same fixed params,
market, window, request economics and score outputs as saved carry-IS0, but a
distinct source-performance qualification, not a retry/outcome experiment.
Persist full returned account first, compare native economics and every declared
score/accounting field bit-exact against the retained baseline, then report
unprofiled end-to-end partitions. Controls1-10 are never rerun. Slot12 remains
unopened; no extra financial run is implicit in pure/microbenchmark work.

Preserve B1 source snapshot/old entry; refresh a new B2 entry only after source
parity passes. The common17-workload harness keeps the original fixture
lifetime within each warm process; each `case.call` creates its own declared
strategy/account, and five cold samples use fresh processes. A draft fresh-
fixture-per-sample implementation was corrected before any benchmark account
because it could change compilation/preparation costs. Its old unit receipts
remain historical; updated source tests run before the benchmark.

All work consumes N04 six-hour/21600-second,224MiB retained and global budgets.
No Rust/native rebuild. No speedup or long-study admission is assumed before
measurements; if forecast still does not fit, hold that study without lowering
trials or horizon. Benchmark WFO fixtures are a separate requested workload:
84 calls x16 slots x5 modes =6720 benchmark proposals if all complete, in
addition to the7168 two-full-study maximum; count both, including warmups.
