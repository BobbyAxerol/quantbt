# Public Outcome Projection Source Closure

18 November 2026 UTC. Baseline `ecc3261`.
**SCOPED_PYTHON_PROJECTION_PASS / FINAL_CORE_ARTIFACT_AND_OTHER_GATES_OPEN**.
[Admission](OUTCOME_PROJECTION_SOURCE_ADMISSION.md),
[machine index](outcome_projection_source_result.json),
[plan](../../../upgrade/implement.md#q121-16-7).

## Corrected

| Surface | Original Evidence | Current Behavior |
|---|---|---|
| Rust audit to common `Fill` | Four synthetic audit projections retained campaign/cycle/level in `fills_report`, but every `Fill.metadata` omitted them. | Copies supplied command metadata into a new outer fill mapping; native backend/bar/liquidity provenance overrides caller collisions. No inferred campaign or closed trade. |
| Intrabar reference endpoint | Four actual long/short intrabar/open-gap liquidations returned common `liquidated=False`, `liquidation_bar=-1` despite oracle/metadata recording true and bar1/2. Two calm controls agreed. | Projects the oracle's true/false disposition and exact bar, including false/-1. No second execution. |

Production edits are three adapter-expression changes and two constructor
arguments. Rust source, execution clock, fills, cost/accounting predicates,
objective/sampler/Ridge and metric estimators were not changed. This is an
output correctness fix, **not a performance-only change or blanket promise that
arbitrary downstream code inspecting corrected metadata behaves identically**.

Existing `full_report` defaults are not migrated to closed-trade metrics by
this change. A fill carrying an action label is not proof of action completion,
net cost allocation, settled obligations or complete population coverage.
Missing labels remain absent. Outer dictionaries are detached; recursive
immutability/copying of arbitrary user metadata is not newly promised.

## Actual Evidence

- Original controls: six public reference executions plus four synthetic audit
  projections, eight counterexamples and two calm agreements retained.
- New source suite: **13 PASS**, including external/ordinal IDs, local/absolute
  bar offsets, reserved provenance, no-metadata, compact retention, outer-mapping
  independence and six actual endpoint liquidation/calm cases.
- Focused existing regressions: **25 PASS** (reference market-tape/intrabar and
  generic fill-event-order projection). Architecture PASS.
- Actual reference accounts: **16** (6 original, 6 invalidated control reruns,
  4 required regression executions). Public endpoint returns: **13**; synthetic
  audit projections: **11**. Full capture includes 40 source/result packets,
  not 40 accounts. There are zero native imports/calls, JIT, optimizer/model fit,
  builds, network or CI/release, and no failed-account retry.

All results were saved before assertions. Cold readback independently checks
the complete object hashes, original versus corrected six common reference
financial paths and four matched synthetic projection financial paths. Raw
reference liquidation/fills/accounting remain identical; only common terminal
disposition and available fill metadata change. The original counterexample
packets retain their old incorrect projections and are not recertified.

Evidence root:
`.maturin/q121-16-7/attempt-001/outcome-projection-source-01/`.
Seals, exact source/document preimages, JUnit/logs, captures/census and
publication/cold/cleanup/custody receipts remain retained. This is source and
interpreted public-reference proof, not a new live/native Rust execution test.

## Dependency And Remaining Work

The Python core source manifest changes; affected final wheel/sdist/installed
consumers require 16.8 requalification. The native accounting library source
does not change, so this lane does not rebuild it. Existing native-library
receipts keep their dependency scope; unrelated old scientific studies are
not rerun. A future installed public result test must bind the final core and
the appropriate native artifact, rather than citing this synthetic adapter test.

P0--P3 execution-clock/bracket/venue proposal remains separate. The eight V3
next-open risk-order counterexamples are not fixed by these output changes.
Closed-outcome producer/cost/episode identity and default-report migration,
complete physical/scored-work telemetry, performance/Carry/owner lifetimes and
final 16.8 coverage remain OPEN. No full EXM/phase/guide/release PASS.

## Resources And Cleanup

One worker/thread; all four guarded source commands total
23.623618859 seconds, max sampled tree RSS178,769,920 bytes. These are test
costs, not speedup/whole-task measurements. Host-visible cleanup and final
protected-file readback are required before commit; their actual counters and
filesystem changes are recorded in the machine index. Disposable inventory is
only the exact inactive lane scratch; all source/artifacts/data/alphas/envs/
offline cache and original/failed evidence are protected. No broad cache purge.

The first cold audit failed because its harness joined audit inputs by capture
ordinal instead of external-ID namespace and bar offset. A cold-only successor
joins exact identities and retains all comparisons; all 40 packets are reused,
no account rerun. Preserve the original finalizer/seal, error and conservative
15-second debit. Successor seal was written, but its receipt write hit the old
exclusive filename; this second publication failure and 0.071341545-second cost
are also retained, not relabeled PASS. Cold qualification independently verifies
the successor's exact self-seal. No production/test/guard relaxation or cap reset.
