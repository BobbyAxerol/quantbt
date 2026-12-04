# Q121-04 Account Financial Foundation Closeout

Date: **2026-11-06, Asia/Saigon**. Status: **PHASE_REVIEW_READY**.
Scope: local financial conformance only; no capability/default/version promotion.
Production source is pinned by the command manifests and local commit `40026e4`.
[Machine-readable report](phase-report.json) and
[reconciliation receipt](account_reconciliation_report.json) retain exact identities.

## What Changed

| Work package | Implemented and tested |
|---|---|
| W01: native postings | Available/reserved/locked assets, principal, interest, receivables/payables, actual linear/premium positions, supplied fees and capital. Integer native-quantum counts; exact signed rounding and source/revision identity. |
| W02: valuation | Whole economic NAV and collateral-adjusted value separate; missing/stale/unknown FX or marks are unavailable, not zero. Currency spendable/borrow capacity separate from wealth. |
| W03: transactions | Read-only preview, owner/generation-bound commit, touched-key delta journal, parent/package/currency reservations and funded partial remainders. Precommit faults discard; postcommit failures retain facts and poison retry. |
| W04: replay | One Rust-owned authority for supplied financial facts. Recorded facts retain modeled admission discrepancies; proposals enforce the declared cash/credit/reservation contract. Corrections restate financial facts, not historical decisions. |
| W05: capital | Scope-tagged deposits/withdrawals/transfers; pending source-owned claims, partial credit/refund and partition-local spending. Physical account output, not fabricated sleeves or independently summed account curves. |
| W06: cache/output | Component-keyed valuation cache versus full recomputation; score/compact/audit financial equality, typed owned read-only SoA buffers, source IDs and committed watermark. |

The focused Rust modules live under the existing `account/native_currency`
substrate. Linear position changes reuse the existing pure position-delta law.
Python has typed request packing only; there is no second production ledger,
matching loop or per-event Python replay. Each run selects one financial authority.

## Numerical Results

These values are asserted against the actual native result or each native prefix,
not inferred from final equity alone. The four independent Decimal packs contain
**12 cases and 50 ordered events**; generated controls add **64 prefixes across
three retention modes**, not 192 independent economic studies.

| Witness | Expected and asserted native result |
|---|---|
| Borrow100 from NAV1000, no cost | Owned1100, principal100, NAV1000: borrowed principal creates no income. |
| Accrue2.50, partial/full interest payment, principal repayment | NAV997.50 after accrual and every later payment; expense is recognized once. |
| Foreign assets/debt/claim and FX | NAV167.80 ->169.75 ->184.75; collecting the already-marked claim or paying recognized debt leaves184.75 unchanged. |
| Buy2BASE, output fee0.002BASE | Net actual inventory1.998BASE, not2 and not another quote-currency fee. |
| Linear multiplier10, scale/reduce/reverse | Independent cohort-depletion oracle and native average-cost path reconcile at each prefix; final NAV1095. |
| Capital across A/B | Aggregate1000 ->1150; external150, investment PnL0. AccountA650 + accountB500 =1150; their external flows50+100=150. |
| Source-owned transfer claim | A100/B0 -> A70cash+30claim/B0, aggregate100. Credit10 -> A90/B10, remainder20; refund20 preserves aggregate100. Destination cannot spend an uncredited claim. |
| Receipt500, base debt400, actual hedge-100 | Fixed-ratio whole-value finite-difference delta0. Hedge-500 leaves delta-400; haircut does not alter economic delta. |
| Quote debt100 and spot1 at100 | NAV0 but base delta+1, not1-100; an independent10QUOTE cash holding has FX derivative10QUOTE. |
| Three conversions, 1% actual output-currency fees |100A ->198B ->588.06C ->97.0299A; exact native counts97,029,900 at quantum1e-6. Supplied finite quotes and rounding are disclosed. |
| Mixed supplied packet | Borrow/spot/linear/premium facts keep NAV1000; claim accrual raises1005, payment stays1005, fee1 leaves1004. Spot+20 and actual hedge-20 leave1004 at the stressed mark. |

Counts, IDs, ordering and state deltas use no tolerance. Analytical reporting
values use abs1e-9 + rel1e-12 in the named reporting unit. Spot/premium products
round once on the **signed** cash posting, including floor/ceiling. Tiny exact
products are not prematurely rounded at the decimal ingress scale. Linear basis
analytics retain the existing f64 law with an explicit booking boundary.

## Tests And Review

| Final gate | Result | Evidence |
|---|---|---|
| Actual native financial/oracle/retention tests | **58 PASS, 0 skip**,2.20s pytest | [receipt](evidence/native-qualified.json) |
| Pure Rust, seven affected crates | **211 PASS**,34.03s command | [receipt](evidence/rust-final-004.json) |
| Legacy contracts, linear replay, reactive accounting, portfolio/package/options and Q121-03 safety regression | **566 PASS, 0 skip**,82.09s pytest | [receipt](evidence/regression-final.json) |
| Architecture and generated public API inventory | PASS, no exceptions/threshold changes | Final readback in unified plan |
| Guide/plan/document links and JSON/whitespace/privacy | PASS | Final readback in unified plan |

The two Python sets are distinct final invocations. Rust includes the new
account tests and older regressions; do not add repeated historical invocations
as independent tests. Final build and all final Rust gates pin the same Rust
manifest SHA256 `7e89d61461828b55f157e4c81c94561e5c4df2e66ff3f7ba1d2d072cac1fd998`.

Independent review found concrete defects in source-revision deduplication,
correction/resource exhaustion, fee consumption and later-release/void handling.
Red-before/green-after receipts remain. Signed floor/ceiling and small-product
controls also caught and closed real bugs. The review's no-open-finding result
covers the reviewed correction/fee slice, not a full independent review of later
transfer additions; those have explicit native oracle/failure tests. The final
Q121-16 independent review remains separate.

Retained failed receipts are `correction-before-fix`, `fee-correction-before-fix`,
`signed-rounding-before-fix` and `rust-final-003`. The last is a harness invocation
using a nonexistent crate name; the corrected seven-crate invocation is
`rust-final-004`. None of these historical failures was rewritten as PASS.

## Measured Cost

Registered fixed workload:10,000 supplied operations/run,16 accounts x16
currencies,313 valuation calls/run,3 warmups +20 alternating paired repetitions,
one CPU thread, score output. Full and cached modes have identical state,
10,000 postings, NAV25,602.40 and zero retained posting-audit rows.

| Mode | p50 | p95 |
|---|---:|---:|
| Full recomputation |164.612ms |234.919ms |
| Component cache |113.825ms |173.640ms |

On this fixed workload the cached p50 is **1.446x faster** than full recompute.
There are69,904 component hits and10,224 recomputations. Raw timings, including
slow outliers, are in [the benchmark](evidence/fixed-account-cost.json). This is
not public WFO/callback speedup, an old-versus-new endpoint comparison or a
universal no-regression claim. Score still retains bounded native operation
history for idempotency/corrections; it is not zero-memory execution.

Largest build child high-water RSS was about709MiB; the final Python regression
tree sample peaked about572MiB. Namespace tree sampling and child high-water
metrics are recorded separately and not treated as interchangeable measurements.

## Artifact And Cleanup

The exact local candidate is CPython3.12/manylinux2_34, filename
`quantbt_native-0.4.3-cp312-cp312-manylinux_2_34_x86_64.whl`:

- Wheel SHA256: `c81e87ef55c29f18f04864080a6b44323467e58b40ff04f528beb57de8d3f648`.
- Extension SHA256: `28356b20655c5bb051b8e40742e587012d00fdd1beebdeb89466dd27db1e31c2`.

This is an isolated **source candidate**, not released0.4.4, portable manylinux
release certification or an installed core/sdist consumer proof. Site-packages,
core/native metadata and public defaults remain unchanged. Hypothesis6.168.3
was RECORD-verified from retained test-only libraries; exact locked6.164.0 and
installed distribution qualification remain Q121-16.

Host-visible PID/maps/FD checks examined164 processes, with no active owner of
the eight registered scratch paths. Cleanup preserved **805 hashed files** with
**zero mismatches** and recovered **587,911,168 bytes** of observed filesystem
availability. Post-cleanup available space was16,211,496,960bytes, above the5GiB
reserve; retained lane evidence is about6.8MiB, below64MiB. All exact wheels,
logs, failed/passing receipts, source, offline tooling and private data remain.
[Cleanup receipt](evidence/cleanup.json). Removed imports/caches require fresh
admission/extraction before any rerun; they are not still-installed consumers.

## Limits And Next Decision

All37 assigned requirement **financial slices** have assertion bindings in the
[coverage matrix](acceptance_coverage_matrix.json). This is not37 full-chain
PASSes: lifecycle generation, collateral-sensitive margin/withdrawal, effective
order/hedge commitments, matching, native package guards, return normalization,
public-route lowering and venue-data calibration retain their named later
owners. Withdrawable/available-margin outputs explicitly remain unavailable
without a qualified risk profile. Inverse/quanto/expiry are not approximated by
linear arithmetic. Physical accounts are not hedge-mode or isolated-margin
implementations merely because their IDs are separate.

No known unresolved correctness finding remains in the implemented Q121-04
financial contract. Q121-03 generic/static cost misses remain owner-deferred,
not PASS. No strategy economics, full-WFO durable recovery or exchange fidelity
is claimed. No push, remote workflow, version bump, release or PyPI publication
ran. **Q121-05 requires separate owner approval.**
