# Public Capture Source: Typed Fixture Successor

20 November 2026 UTC. Same [admission](ORDER_AMBIGUITY_PUBLIC_SOURCE_ADMISSION.md),
no reset of900commandseconds or16:30UTC deadline. The first fixture successor
has53PASS/oneFAIL: its new request-preflight test omitted the required
keyword-only `profile` for `RustFullRunner.run_tape_typed`. The TypeError occurs
before the method and therefore does not test sidecar invalidation.

Add `profile="score"` only for that typed method. No production, matcher,
native/request/account or expected financial value changes. Retain both FAILs,
all PASSs and exact test preimages. Conservatively requalify the changed consumer
test file and the still-unreached harness; reuse other files only by exact hash.
No compiler/native/account/JIT/build/optimizer/CIrelease.
