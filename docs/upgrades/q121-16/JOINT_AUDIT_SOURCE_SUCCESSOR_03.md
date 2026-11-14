# Joint Audit Source - Reach The Intended Aggregate Overflow

Source02has46freshPASS/oneFAIL plus26unchangedPASS reused; no native/account.
The raw-overflow test supplied an8000Barray against a3000Baggregate cap, so
the earlier per-array guard correctly rejected it before any segment existed.
It did not reach the late-overflow branch its assertions intended to test.

Change only that fixture to a2560Barray, retaining the3000Baggregate cap and
512Bchunks. The array fits individually, while segment metadata accumulates
past the same cap after retaining earlier segments. Keep exact overflow and
failure-custody assertions. Production/codec/caps are unchanged.

Preserve source02test/harness bytes and all FAILs/cost. Source03verifies the
shared test AST excluding this one function and reuses the72current valid
nodes; run the corrected and unexecuted nodes, then architecture. Keep the
source01deadline and600scommand allowance including both failed attempts.
No native/build/account until all source gatesPASS; no horizon/audit reduction.
