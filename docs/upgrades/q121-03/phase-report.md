# Q121-03 Runtime Foundation Report

**Checkpoint:** 2026-11-06, Asia/Saigon.
**Status:** `CORRECTNESS_QUALIFIED_COST_REVIEW_REQUIRED`.
Implementation and local correctness qualification are complete for the named
foundation scope. Two fixed-control latency budgets are **NOT_MET**; this is not
an unconditional phase PASS or approval to promote a capability. No Q121-04,
push, remote workflow, version bump or publication has run.

## Implementation And Domain Boundaries

| Work | Completed foundation | Explicit boundary |
|---|---|---|
| W01 | Versioned causal clock owned by the existing `FullSession`; source/cause order, economic/availability/receive time, actor watermarks, bounded generated microsteps and sealed external prefixes | Metadata scheduling is not a second matching/accounting engine. New financial handlers remain Q121-04..11. |
| W02 | Scenario-local runtime, immutable shared market, independent account/orders/liquidity, reset epochs and stale-token isolation | No sharing of mutable strategy/model state between candidates. |
| W03 | Owned immutable generic visible-row and numeric batch arrays; copy/pickle sealing; staged-batch validation and exception discard | Ordinary individual business rejects do not imply all-or-none execution. |
| W04 | Typed failure/poison state, cancellation/deadline safe boundaries, contained unwind, committed/uncertain watermarks and truthful legacy diagnostics | Output/provider failure after commit preserves financial facts and forbids dirty retry; real OS OOM survival is not claimed. |
| W05 | Actual PyO3 0.29 ownership/borrow/detach map and bounded callback re-entry/cancel tests | No global account lock or arbitrary Python parallelism claim. |
| W06 | Opaque in-process session checkpoint, explicit caller-codec bytes, exact market/economics/schema checks and existing tentative transaction reuse | No portable pickle, arbitrary Python strategy or whole-WFO crash recovery. Driver reducers/RNG/state require an explicit codec; unsupported handoffs fail closed. |

Callback arrays previously allowed mutation/escaped writable copies, and some
late failures could lose truthful completion status. The fixes preserve existing
fills, fees, funding, sizing, endpoint forms and default v2-close/v3-next-open
contracts. The optional clock does not silently replace those execution clocks.
OHLC execution remains **BAR_CONDITIONAL_EXECUTION**, not observed tick causality.

The [coverage matrix](acceptance_coverage_matrix.json) identifies the foundation
slice of every grouped guide requirement and its downstream owner. Passing a
sparse metadata trace does not certify interest accrual, debt, claims, reserves,
settlement, package-parent risk or later financial correction postings.

## Correctness Evidence

| Command group | Actual result | Source interpretation |
|---|---|---|
| Pure Rust engine/domain/execution/batch/portfolio/package/IR | **182 passed** | Final Rust source; offline locked build/test, one test thread |
| Final targeted Python/native/contracts/transaction/ACC | **818 passed, 0 skipped** | Exact v3 native candidate plus source before the final small row-construction optimization |
| Final snapshot/callback/PERF-03 delta | **39 passed, 0 skipped** | Final Python source, including four additional dtype cases after that optimization |
| Broader native/reactive/sparse/WFO regression | **468 passed, 2 historical skips** | Earlier source checkpoint; later safety deltas covered above, not falsely called a full rerun on final bytes |
| Architecture, public API inventory, documentation anchors and whitespace | **PASS** | Final readback recorded in the plan |

Python sets overlap and must not be added as independent cases/studies. The two
historical skips concern the old randomized-routing/version-mismatch fixtures;
they remain NOT_RUN, not PASS. The retained Hypothesis 6.168.3 tooling is within
`pyproject.toml` bounds but differs from the exact 6.164.0 lock. A name-restricted,
RECORD-verified loader reuses it without installation or exposing a whole old
site-packages directory. This is local qualification, not the final locked
CPython 3.11..3.13 release matrix.

Independent tiny oracles verify ordering `[20,21,22,1]`, causal hedge ordering
`[1,2,3,4,5]`, and quote equity `20000 - 0.08 fee - 0.20 funding = 19999.72`.
One-shot and in-process resumed output agree exactly; the Decimal arithmetic
comparison allows only `1e-10` quote units. A required sink failure retains the
last committed bar instead of rolling back or publishing a successful score.
See the [actual runtime witness](event_order_golden_traces/runtime-witness.json)
and [causal-prefix summary](causal_prefix_results.json).

No optimizer, alpha economics or venue-data calibration runs were needed.

## Matched Fixed-Control Costs

Installed B0 core 1.2.0/native 0.4.3 versus source plus exact v3 local extension:
100,000 bars, three warmups/arm, 20 alternating measured pairs, one numeric
thread, `single_pass`, `native_trace`, minimal output, identical account/commands.
Import identities, financial hashes and callback counts are retained. There is
no financial/callback difference on any of the three controls.

| Public control | B0 p50 ms | Candidate p50 ms | p50 change | p95 change | RSS high-water change | Budget |
|---|---:|---:|---:|---:|---:|---|
| Generic callback | 14232.550 | 15996.966 | **+12.40%** | +11.78% | +2.21% | **NOT_MET** |
| Numeric every-bar callback | 318.008 | 304.358 | -4.29% | -19.34% | +1.66% | PASS |
| Static commands | 206.474 | 223.072 | **+8.04%** | +1.88% | +2.58% | **NOT_MET** |

Original targets remain p50 <= +5%, p95 <= +10%, RSS <= +10%. The process RSS
is a cumulative high-water mark across sequential workloads, not isolated peak
allocation per kernel. These are bounded controls, not all-workload/WFO or
cross-platform speed claims. The generic counter records 4,000,040 bytes of
visible market snapshots per run, including context preparation; B0 did not
provide the corrected ownership contract. Endpoint timing alone does not prove
how much of either regression belongs to copying, guards or host noise.

**Open review `Q12103-COST-01`:** keep both misses visible. No thresholds were
raised and no universal no-regression claim is made. Decide on a bounded
performance-only follow-up or explicitly accept the disclosed safety cost
before unconditional phase closure; do not carry it forward as an invisible
PASS. New source work would require fresh affected proof and retained receipts.
[Full samples and summary](evidence/fixed-control-cost.json).

## Provenance And Failure Reconciliation

The final Rust manifest digest is
`b4def6da71397e7f8e3d31c729b2cc05d293d36146d76c7d05043af17b756123`.
The final local wheel SHA-256 is
`7c4e301f0d8ff21ca68af58c24d7096b1b3aa91507efdf5af27e20d9dd568965`;
extension SHA-256 is
`b6e57e026437d9d06a9e9f6a20955b5bcca2018e285eef5e26a438f11253c7ee`.
Its development filename remains 0.4.3, isolated from site-packages. It is
**not** the approved future release pair 1.2.1/0.4.4 or a published artifact
certificate. [Exact candidate identity](evidence/native-candidate.json).

Original failed receipts stay failed: real writable-view repros; an incomplete
offline test-library loader; stale inventory/test expectation and Arrow-owned
background thread fixture issues; a concurrently changed source-pin attempt;
and two benchmark admission mistakes. The slow benchmark mistakenly selected
`replay_certified`; only its verified owned process group was stopped. The
corrected final pair explicitly selects `single_pass` in **both** arms. No old
failure, late guard finding or financial output was erased to manufacture PASS.
The [machine report](phase-report.json) lists the retained command receipts.

## Resources And Handoff

No new environment or dependency installation; build/test owners were serial,
offline and thread-bounded. The final benchmark used about 649 MiB observed
process-tree peak RSS. The final native build's child high-water was about
673 MiB; namespace tree sampling is separately reported and not mistaken for
the full compiler peak.

[Host-verified cleanup](evidence/cleanup.json) examined 160 PIDs, found no scratch
owners, removed the seven registered scratch trees and rechecked **797 protected
files with zero differences**. Actual free-space gain was **335,970,304 bytes**
(320.41 MiB); free space afterward was **16,268,533,760 bytes** (15.15 GiB).
Source, exact wheels, logs/JUnit, passing/failed receipts, offline dependencies,
private data and unrelated services remain. Candidate imports were removed;
rerun requires fresh extraction from the retained exact wheel.

**No known unresolved in-scope correctness defect.** Cost review above remains
open. Later-domain capabilities and final installed/public qualification are
explicit dependencies, not certified by this foundation phase. Q121-04 still
requires separate owner approval after this review.
