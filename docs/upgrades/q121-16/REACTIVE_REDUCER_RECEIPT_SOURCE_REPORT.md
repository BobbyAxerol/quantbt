# Reactive Reducer Receipt Source Progress

18 November 2026 UTC. Baseline `015ef79`.
**INTERNAL_PRODUCER_UNITS_PASS / EXTERNAL_TRANSPORT_AND_WHOLE_LEDGER_OPEN**.
[Admission](REACTIVE_REDUCER_RECEIPT_SOURCE_ADMISSION.md),
[index](reactive_reducer_receipt_source_result.json),
[plan](../../../upgrade/implement.md#q121-16-7).

## Implemented And Measured

The original native `ReactiveOnlineScoreV1` now optionally records:
- Entered/completed account-mark reductions at `observe`, not requested bars.
- Finite accepted bar and daily return samples at their actual ingestion sites.
- Finalization attempts and selected population/sample count after terminal-day
  flush. A first mark is not silently converted into a daily return.
- Explicit invalid telemetry on overflow, late enable, duplicate finalization,
  incomplete reduction and observation after finalization. Numeric score and
  original financial exceptions retain their prior behavior.

Receipt state is mirrored to the existing shared capture owner before an
observation error propagates and after original finalization. Error harvesting
does not call finish. The final implementation updates the receipt under the
existing completion lock, not a third mutex acquisition per mark. Capture-off
adds no locks or heap allocation, but an inline optional receipt enlarges the
reducer state and introduces branches: **no zero-overhead or speedup claim**.

Example proved by actual compiled reducer units: **5 account marks produce
5 accepted bar samples but only 2 selected daily return samples**. The terminal
day flush produces the second daily sample. Counting marks minus one would be
wrong for this fixture.

## Qualification Scope

| Evidence | Result | Not Proved |
|---|---|---|
| Exact retained standalone Rust unit binary | **12 PASS**, zero failed/ignored/filtered | Full PyO3/native execution or installed public routes |
| Original source versus current capture-off/on | All 21 score fields equal: 18 f64 fields by bits and 3 integer fields, four registered clock spans with six marks each | Arbitrary market strategy equivalence or timing performance |
| Native crate `cargo check --offline --locked --tests` | PASS on current post-review source | Execution of its Python/account integration tests |
| Shared owner integrations | One existing real-dispatch test extended; two direct custody/scoring-disabled tests authored and type-checked | These three integration witnesses are **NOT_RUN**, not PASS |
| Architecture | PASS | Whole-work-ledger, public API or release acceptance |

The first ten standalone units and first native type-check PASS are retained
for the pre-review source. The current twelve-unit binary and second native
type-check supersede them where dependencies changed; no accounts or optimizer
were rerun. Independent review identified the extra lock and missing actual
reducer duplicate/after-finalization tests; both were addressed before closure.

Original compile FAIL (nested macro in comparison harness), a following list
prelaunch failure, and rejected atomic patch are retained with source preimages
and explicit successor. The list failure cost is 0.322810631 seconds in addition
to guarded receipts. Successful predecessor guards now prevent this sequence.
No weakening of bit comparisons, caps, estimator or capture checks.

## Deliberately Still Open

This is a necessary internal producer increment, **not an externally usable
scoring receipt yet**. Current V1 JSON/validator/capability remain exact and
`scored_bars=None` stays unchanged. No new wheel capability was advertised.

Next required implementation is versioned getter/schema and detached custody
through scalar/process/batch/WFO, including output-drop/failure prefixes,
original-score reuse and explicit old-wheel rejection. Qualify a named
scoring-calendar mapping before feeding `scored_bars` into the six-counter
ledger. Native marks cannot stand in for the separate Python original-result
observer's metric reductions; that owner requires its own measurement.

Execute the shared-owner integration witnesses and affected native/public/
installed controls, then join the independently declared complete task roster.
Full physical/scored-work authority, Mode1/performance/Carry/owner soak and
16.8 remain OPEN. P0--P3 clock proposal and closed-trade reporting are separate;
this work neither fixes those issues nor changes prior INCONCLUSIVE results.

## Resources And Custody

No wheel, Python financial/FFI/JIT/optimizer/model-fit/network/private-alpha/
CI/release. Rust compiled scoring units did execute; this is not zero native
machine code. One worker/thread; exact exercised binaries, rosters, source
preimages, logs and all FAILs retained. Offline native type-check is not a wheel
producer. The machine index records all guarded costs and source/readback/
host-cleanup counters. Remove only the registered inactive compiler scratch;
preserve all source, account evidence, artifacts, environments and offline cache.

Current type-check retains six warning headers from unchanged source: two
engine private-interface warnings and four PyO3 automatic-FromPyObject
deprecations. They are not suppressed or described as zero warnings. Public/
installed qualification and warning disposition remain part of final closure.
