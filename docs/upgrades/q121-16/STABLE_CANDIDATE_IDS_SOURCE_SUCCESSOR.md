# Stable Candidate IDs: Isolated Source Successor

16 November 2026 UTC. Within the existing 07:42--09:42 source admission and
300 s cumulative command budget; no new account/build/time/resource allowance.
The active Carry checkout/wheel remains frozen and is not patched.

Cold AST execution of the original `_candidate_ids` helper reproduced:
`9007199254740993 -> 9007199254740992`,
`9223372036854775809 -> 9223372036854775808`, and
`18446744073709551615 -> 0` with a cast warning. Exact source SHA256
`23d3841095bdc11fdab53cbae8b2309e1b2150905ed81e0ef82c9e61372830e8`;
proof retained in the isolated worktree's `candidate-id-diagnosis-01`.
No native/account/JIT/optimizer was executed. Current studies use small IDs;
this finding does not imply their saved identities changed.

Prospective narrow fix: avoid floating conversion of integral IDs, retain
lossless owned C-contiguous `uint64` output, reject booleans/fractional/nonfinite/
out-of-range IDs, preserve previously valid integral numeric inputs, and test
mixed sequences before NumPy promotion. Keep default IDs, uniqueness/shape,
order, source/native binding and all financial/method semantics. No separate
engine or dependency. Source files only in the isolated worktree.

Add boundary/parity/ownership tests for the real helper body and a saved old
body on the unaffected small-input contract. Check the exact current helper
and new target capture together cold, then architecture and host scratch/hash
audit. Prior 39/72 nodes remain historical scoped evidence; reuse only unchanged
tested bodies/dependencies, not a blanket current-source stamp. Native binary,
whole-public WFO and performance qualification remain deferred until the active
Carry queue finishes. Preserve all proofs/FAILs/commits, not rerun optimizer.

The authored bridge fixture now accepts its candidate roster as an input so the
real normalizer and exact audit adapter can be checked together at large IDs.
This fixture change invalidates the earlier 72-node cold roster: execute those
nodes again with the new numeric cases, keep the earlier receipt/cost, and do
not count the repeats as independent experiments. The 39 unrelated Mode1 nodes
may still reuse their exact unchanged body/dependency proof. No finance rerun.
