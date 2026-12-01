# RI — OMA native risk, lifecycle and bounded public WFO readback

Steps 42, 44 and 57 verify archived OMA candidate `e1842fa3db298be0bd66700a4f2263d7ae8a71b7`.
The OMA lane retains Q121 /122 and the approved RI pin. This audit
uses existing local evidence on that tuple.

The exact Rust logs have 18 passing cases. The structural risk cache
matches the full report with 14 recomputations and one hit. The
recall control changes due outflow from 0 to 12. RI reconstructs
both isolated source mutations and compares the raw wallet failures.
The lost hold moves 14 quote units from reserved to available, for
982 available and zero held. Repeated fee posting produces 953
available and 16 held, with a 13-unit reduction in total quote.
Both original fee-mutation attempts retain the same measured output.
The first owner harness expected 955 and 14 and retains its nonpass.

All three OMA roles match their full callback-failure, recovery and
package traces over 32 cycles each, with five sampled descriptors
throughout. The staged callback command stays unpublished and the
already booked fill and balances survive. The sealed source checkpoint
continues with the same 10 RNG draws, 31 filled lots, 16 restored suffix
callbacks and NAV 20,000 in all three roles. This evidence qualifies
the named execution owner. Portable WFO provider, evaluator and
sampler continuation keeps its own gate.

The bounded Mode 1/4/5 outputs and work counts match across all ten
retained measurements on 366 synthetic bars and two trials. First
Mode 4 uses 3.119× the predecessor CPU. The repeat is 0.999×.
The process totals including setup measure 10.753 and 10.060 seconds.
The exact profile shows one `scipy.stats` import on first Mode 4 for
the candidate and zero there for the predecessor, which imports it
in setup. Endpoint/WFO and RI still need the representative matched
workload with declared budgets and retention. Independent review,
full BAR1M and the wider native evidence gates remain open.

RI rechecks 195 retained file pins with zero scratch and no
fresh account or independent execution. The first local verifier
used the Rust subtree to check an owner field that seals the root
tree. Its log is retained and the corrected verifier checks the root
plus all 12 individual Rust source digests.
[Machine receipt](ri-full-closure-p12-oma-risk-lifecycle-cost-readback-132.json) ·
[Prior OMA rollback readback](ri-full-closure-p12-oma-checkpoint-rollback-readback-130.md)
