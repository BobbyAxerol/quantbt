# Q121-05 - Carry Lifecycle And Public Funding Qualification

## 1. Status And Scope

Status: **PHASE_REVIEW_READY for the explicit local financial lifecycle slice**.
This is not APPROVED_COMPLETE, all-route promotion, merge-ready or release-ready.
The owner approved05 only. Q121-06..16, remote workflows and publication have
not run. The approved future pair remains core1.2.1/native0.4.4; package metadata
and the installed core1.2.0/native0.4.3 environment are unchanged.

Native carry is executable through the existing typed financial replay binding.
Legacy public target, portfolio, event and package funding bindings are tested.
**W06 is partial:** arbitrary mixed debt/yield/redemption during target/callback/
intrabar/package matching is not certified. Its product, risk and matching
integration remains06/07/08/11/12/15, not an implicit consequence of these tests.

## 2. Baseline And Custody

Entry: `6d428fa`, branch `feat/v1.2.1-economics-apf`. Financial fixes are separate
local commits; the final source manifest and native artifact are in the
[machine report](phase-report.json). Guide, companion, rules, lockfiles, private
alphas/data, prior evidence and unrelated owner changes remain untouched.
Exact candidate wheels and failed/passing logs are retained locally; no binary
is added to Git or installed into the primary environment.

## 3. Planned Versus Actual

| Work Package | Actual Result | Boundary |
|---|---|---|
| W01 funding | Strict enabled-symbol binding; explicit settled-event input; actual entitlement, predicted/final split, append-only correction | Legacy interval/close-proxy pricing is not universal settlement-price fidelity |
| W02 borrowing | Sparse accrual, rate/principal changes, grace/free quota, minimum, capacity, capitalization, repayment priority and recall | Bounded exogenous credit only; no venue/collateral-sensitive borrowing claim |
| W03 yield | Distribution claim/payment, quantity rebase, one-level share-rate valuation; eligible locked/reserved units explicit | Late derived entitlement without historical vintage refuses; no observed issuer calibration |
| W04 redemption/transfer | Lock, partial conversion/payment, cancel, pending transfer/return, fees and quote/capacity guards | No blockchain finality, RFQ or venue-native atomicity inferred |
| W05 liquidity | Available/reserved/locked/receivable/debt ladder, recall currency shortfall and terminal obligations | No synthetic FX, forced repayment or universal buying power |
| W06 integration | Actual public financial replay plus legacy public funding controls, including Python/Numba/Rust paths | Mixed carry/matching and full WFO/APF integration remain explicitly pending |

## 4. Authority And API

`FinancialAccountV1` remains the sole financial mutation authority. Focused Rust
carry modules own only lifecycle metadata, event cursors and valuation bindings.
They reuse Q121-03 `CausalClock`, Q121-02 native quantum arithmetic and Q121-04
transaction journaling. Python lowers one typed request; Rust executes the batch.
No second cash book, Python financial replay loop or per-bar bridge is introduced.

Public opt-in: `QuantBTEndpoint.fill_replay(accounting_backend="native_currency_v1",
report_level="audit").simulate(financial_request=request)`. The existing native
function receives the immutable `CarryBundle`; schema1 is checked before dispatch.
Old or incompatible wheels fail explicitly. Factory account overrides and mixed
bar/strategy inputs are refused, not silently ignored. Existing factories/defaults
and root exports remain unchanged. See [contracts and buffer fields](carry_contracts.md).

## 5. Mathematics And Timing

See [rate/units contract](rate_unit_binding.json). Rates are decimal fractions.
Accrual rounds per registered event, not after aggregating a future interval.
Principal changes close the old accrual interval atomically with the supplied
fact. Paying/capitalizing already-recognized interest is not another expense.
Funding uses actual eligible lots, not requested targets. Entitlement/payment/
availability and correction revisions are distinct. A receivable is owned value,
not spendable cash. Truncation never invents repayment, settlement or a close.

## 6. Tests And First Divergence

| Final Invocation | Result | Evidence |
|---|---|---|
| Native carry, ledger and public funding | 170 PASS,0 skip | [receipt](evidence/native-qualified.json) |
| Seven affected Rust crates | 237 PASS | [receipt](evidence/rust-qualified.json) |
| Account/portfolio/package/reactive/clock and WFO regression | 952 PASS,0 skip,1 explicitly deselected historical source-certificate test | [receipt](evidence/regression-qualified.json) |

These are invocation counts, not independent market studies. The native set
includes the58 prior ledger tests. Rust includes existing crate tests. Repeated
failed or earlier passing executions are not added to final totals.

The first locked-rebase test exposed stranded custody after cancellation. Review
then reproduced five failures: combined receivable double-spend, direct debt
mutation accrual, late yield inventory, cross-node causation and account-only
reset. Additional tests close direct unlock/conversion of redemption custody and
postcommit panic poisoning. Original red receipts are retained; later PASS does
not rewrite them. In-process checkpoint equivalence does not certify full-WFO,
Python-strategy or crash-durable recovery.

The initial broader regression had940pass/13fail. Twelve failures loaded the old
saved QMS06 binary, not this candidate; rerunning against the exact current wheel
closed them. The remaining historical source verifier rejects current Q121
inventory bytes. That inventory is byte-identical to phase05 entry (SHA256
`351c81358bef13788cda5d7619acacd4cfc3cd3fe109386287dd38168daea32b`).
This test is explicitly deselected in the final functional invocation, **not
waived or called PASS**. Current release/source qualification remains a later
gate16; old certificates are not modified to admit financial changes.

## 7. Numerical Outcomes

| Witness | Actual Expected-Value Result |
|---|---|
| Requested short10, actual short3, reference100, rate0.001 | Receive0.30, not1.00; a later fill cannot rewrite the snapshot |
| Debt100, simple0.001/day,120 daily events | Principal100, accrued interest12, cash150, NAV38 |
| Same120 days, daily capitalization at1e-8 quantum | Principal112.74292487, interest0, cash150, NAV37.25707513 |
| Rate changes and partial repayments | Total recognized expense16.20, final NAV33.80; payment not expensed twice |
| Distribution, rebase and share-rate equivalent inputs | NAV218 and underlying delta0.03; next share ratio gives NAV228/delta0.13 under the declared fixed-state model |
| Transfer30 from100, fee2, credit15, return10 | Aggregate NAV98; source78 cash+5 claim, destination15 cash; no double spend |
| Receipt redemption at explicit1.02 ratio | Partial claim/payment/cancel preserve NAV1510 in the recorded witness; pending output208counts is not cash |

The hand-authored512-digit oracle is separate from Rust. One symbolic compounded
case uses quantum1e-360 and is **analytical-only**, outside native scale<=18;
native capitalization has a separate independent1e-8 per-event count oracle.
Do not claim native support for the symbolic scale. No alpha economics, venue
calibration or profitability was measured in this phase.

## 8. Performance And Resources

The [sparse result](sparse_lifecycle_results.json) records120 simulated days,
121 economic nodes,240 financial operations and360 postings;3 warmups and20
measured repetitions. Score/audit and checkpoint continuation preserve the same
financial state. Score retains0 audit rows; audit retains360 posting and121
carry rows. Timings exclude fixture construction, FFI and report rendering.
Measured p50/p95: score0.682644/0.852358ms,
audit0.721089/0.936361ms, checkpoint0.765323/1.015044ms.
They are not a speedup against the old runtime or a WFO/callback benchmark.
Q121-03 generic/static NOT_MET receipts remain owner-deferred, never relabelled.

One test/build owner and one numeric thread were used, offline, with no new
environment or private alpha run. The [cleanup receipt](evidence/cleanup.json)
records actual reclaimed bytes, host owner checks and preserved hashes. Exact
artifacts/failed receipts remain; cleaned imports require re-extraction to rerun.
Host cleanup checked172PIDs, preserved844hashes and reclaimed728,535,040bytes
(694.79MiB). Available bytes afterward:16,140,746,752, above5GiB reserve.

## 9. Public Usability And Compatibility

Legacy funding: explicit zero differs from missing enabled binding. A bare Series
remains observations under the disclosed interval/close-proxy model.
`FundingEventRates` is settled events on exact aligned legacy UTC00/08/16 times;
unsupported/off-bar schedules refuse rather than forward-fill payments. The
native event replay supports its own explicit schedule, including8h-to1h changes
and intervals with no bars.

The new financial replay returns typed balances/postings/claims, carry trace,
liquidity and lifecycle status. `full_report()` summarizes those actual fields.
Performance-return metrics/plots are explicitly unavailable without a canonical
account-return panel; a bar equity curve is not fabricated.

## 10. Defects, Limitations And Remaining Gates

No known unresolved defect remains in the tested local financial slice. This
does not mean all guide rows are full-chain PASS. The
[coverage matrix](acceptance_coverage_matrix.json) keeps partial/pending rows for
four-leg execution, collateral-sensitive credit, dated/options settlement,
arbitrary callbacks, whole-WFO recovery, canonical reporting and observed venue
data. The historical source-certificate failure remains open for gate16.
Test-only retained Hypothesis6.168.3 is within the project range but not exact
lock6.164.0; exact locked installed-release qualification is also gate16.

## 11. Next Evidence

Review this slice and its W06 boundary explicitly. Next separately approvable
phase is Q121-06 product lifecycle/variation settlement/options conventions.
Later matching/risk/family integration must consume this same native authority
and prove actual public-route timing, not add another finance calculator.

## 12. Rollback And Review

Local commits separate registration, funding repair, lifecycle implementation,
review corrections and certification. Retain original events/artifacts and use
explicit schema/profile opt-in. Historical studies are not restated silently.
No push, remote workflow, merge, tag, version bump or publication occurred.

## 13. Artifact Index

- [Strict machine report](phase-report.json), [coverage](acceptance_coverage_matrix.json)
- [Data/handoff manifest](acceptance_data_manifest.json), [certification axes](certification_scope_matrix.json)
- [Issue68/69/71A disposition](issue68_69_71a_repro_results.json)
- [Public route parity](public_carry_parity.json), [liquidity](liquidity_ladder_report.json)
- [Actual financing/claim traces](financing_claim_traces/manifest.json)
- [Sparse cost and lifecycle](sparse_lifecycle_results.json)
- [Registered execution/cleanup budget](test_execution_plan.json)
