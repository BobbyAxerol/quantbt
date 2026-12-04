# Numba Portfolio Work-Ledger Qualification

20 November 2026 UTC. **SOURCE_AND_ORIGINAL_WORK_MAPPING_PASS / BOUND_PUBLIC_OPEN**.
Baseline `fd0b64e`; [admission](NUMBA_PORTFOLIO_LEDGER_ADMISSION.md),
[machine result](numba_portfolio_ledger_result.json).
This is R04/16.7 source/cold qualification, not a new financial study.

## Implementation And Units

The existing capture now has `numba_portfolio_ledger_snapshot(scoring_unit=...)`.
It reconciles the independent source plan, strategy generations, physical
portfolio requests, failed/partial owners and reuse without another execution.
Shared generation/physical-task validation is reused by the existing units
ledger; backend owner types/raw layouts/accounting remain separate.

| Counter | Authority / Interpretation |
|---|---|
| Strategy evaluations | Actual source-generation dispatch, counted once across consumers |
| Commands | Original submitted nonzero leg changes, including rejected changes |
| Fills | Original committed signed-delta leg executions, not closed trades |
| Scored bars, explicit opt-in | Completed opening-exclusive portfolio execution-calendar steps feeding scoring |
| Callbacks / Rust FFI | NOT_APPLICABLE for this kernel; not a guessed zero Rust workload |

The opt-in unit is `numba_portfolio_opening_exclusive_calendar_steps_v1`.
It excludes opening writes, does not multiply by symbols and includes actual
liquidation/tail loop completions. It is not external Python return-reducer
work or equivalent to opening-inclusive/native reactive units. Default ledger
V1 keeps scored bars unavailable; explicit unit uses V2. Raw owner V1, financial
outputs, kernels, collector schemas and mathematical metrics are unchanged.

## Real Evidence Reused, Not Rerun

All 92 original portfolio attempts remain. Their 34 captured owners validate
against the unchanged frozen raw schema; 58 capture-off accounts remain
unmeasured, not zero. Original counts: 34 account starts/opening writes,
114 completed steps, 104 rebalances, 56 submitted leg changes, 43 committed
executions, six liquidation transitions and six tail steps.

The ten original public owners map individually to **25 submissions, 22
executions and 70 steps**, agreeing with every original independent per-row
golden. Equity sizing has three changes, not an assumed two-event round trip;
rejected legacy allocation has three submissions and zero executions. These
distinctions matter to cost accounting and are not closed-trade statistics.

Those ten packets did not save an independent source plan, so no whole ledger
is manufactured for them. Their original producer revisions stay unchanged.
The one previously cold-reconstructed public packet remains explicitly labelled
as such, not promoted to an original terminal return.

The affected units-ledger extraction is also checked against **all 1,022 saved
original routed plan/work/ledger triples**: exact current output equals each
original ledger. This preserves 870 complete captured-account rosters, seven
disabled captures and 145 held rejected-profile rosters. The original study
population remains 876 financial calls and 146 profile rejections. No account
was rerun; 12 additional cold source-reference cases match preserved baseline
output on valid/unsupported plans.

## Corrected Qualification Gaps

Independent review found and the final source fixes:

- Nonempty alias/cache generation links must be explicitly bound.
- Supplied alias execution keys/reused-attempt IDs must match their origin;
  absent optional fields remain valid.
- An incomplete disjoint unit invalidates its owned counters, not independent
  observed generation/account counts or legitimate N/A fields.

Three preserved-source counterexamples reproduce the old false coverage and
show current rejection/unavailable coverage. Financial/optimizer behavior is
not changed. One authored positive old fixture now declares its intended bound
generation explicitly; old PASS receipts are not rewritten.

Final current source tests: **56 new + 205 existing regression = 261 distinct
nodes**; eight harness guards and architecture PASS. Source-only namespaces and
a decorator-free raw-schema projection avoid importing/compiling the eager SDK;
these are not actual JIT/public-installed proofs. Four original FAILs remain:
stale fixture class identity, invalid predispatch raw-word fixture, eager-package
collection blocked by the guard, and my incorrect aggregate golden expectation.
All failures, intermediate source versions and costs are retained.

## Remaining Required Work

Current bound portfolio public/compiled qualification still needs a finite
admitted caller roster after these source gates. The original financial parity
and owner controls must be reused, not repeated merely for newer receipts.
No full-WFO/six-counter, performance or final installed-core claim is made here.

The separate read-only R07 inventory confirms that prepared owners, signal/
target persistent WFO, numeric R1 audit/scalar, scalar process pool and finite
package wrappers already have named scoped evidence. Their exact dependencies
still need the final join. Remaining distinct work includes uncovered direct
routes/intrabar composition, metric-executor/reactive/batch lifetimes, portfolio/
signal owners, financial-origin recovery, supported checkpoint cuts and archive/
cache reclamation. Do not turn the proposed 128+16 shape into a universal
144-cycle requirement or rerun every wrapper. This inventory is not itself a
runtime/lifetime certificate; use the
[registered owner map](REMAINING_RESET_CANCEL_SOAK_MAP.md) for admission.

Final host/protected-hash/cleanup receipts are required by the machine index.
Only ignored inactive source scratch is disposable. R04/R05/R07, 16.7/16.8 and
final artifacts remain OPEN; no CI/release, source/data/alpha/cache deletion,
default promotion, financial account, optimizer or native build in this lane.
