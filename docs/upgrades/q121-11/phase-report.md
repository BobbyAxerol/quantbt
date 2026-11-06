# Q121-11 Local Phase Report

Status: **LOCAL_SCOPED_PASS / OWNER_REVIEW_READY / NO_RELEASE_PROMOTION**.
This report qualifies the approved generic modeled package contract. It does not
certify venue RFQ/spread history, all arbitrage families, installed consumers,
renderer layouts or a published wheel. No downstream phase was started.

## Source And Authority

Baseline: `d7b5145d7b1b7f09d8829e8d6f1b5e06ab29d3bc`.
Branch: `feat/v1.2.1-economics-apf`. Native implementation: `c84abd7`;
typed public contracts/tests/tools: `03e69d4`; earlier graph/runtime commits:
`ff40535` and `509988e`.

The [unified phase](../../../upgrade/implement.md#q121-11),
[approved detailed guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-11)
and [contract freeze](contract-freeze.md) govern W01-W06. Guide SHA-256:
`436752f1b60877f24bfe8453b9e99f9abdf34bade345839b4cb7ab3f633955bc`.
Companion data guide SHA-256:
`25dd71769e22a01894c1fe8144bf7b98356994929c06f5d46ed38a97dddf55fa`.

Final Rust manifest:
`57315ac8d836befcb53a0fccfbd2e4e6018b77c93ef0d8a3991d7cd437ef9a1a`.
Final Rust/Python/test/tool manifest:
`448e4e68fbf41a3adbb9ff442e2729a072ea449613669d3e29f55aa35d578f76`.
Exact candidate005 wheel SHA-256:
`82922d8f084e93b95b270f0fb6b6f8a258b5ffddef98bac6222d10e906626e7f`;
loaded extension:
`fb7c1f7f20d1f2f304e41a8925682ea04cc31316b7ff2456dc1e6a3779749a0e`.

`CarrySessionV1` coordinates existing order/carry actions;
`FinancialAccountV1` remains the only financial authority. There is no per-leg
wallet, Python matching/account state machine or reconstructed equity path.
Core/native source labels remain1.2.0/0.4.3 for this private local candidate;
the approved future1.2.1/0.4.4 pair has NOT been activated or published.

## Actual Delivery

| Work | Delivered And Verified |
|---|---|
| W01 | Strict immutable typed/versioned package DAG, bounded steps/retries and disjoint namespaces; actual net available-resource allocations; trade, borrowing/repayment, transfer and redemption nodes. |
| W02 | Sequential, concurrent/best-effort and actual-fill hedge orchestration; one-account/snapshot atomic workspace with existing reservation/fill/fee/liquidity admission. |
| W03 | Explicit factor/numeraire/target/tolerance; actual versus received/projected risk, exact lot floor, cancel-pending commitments, stale/unknown duration and audit completion envelope. |
| W04 | Declared retry/hedge/unwind/abandon, actual recovery fills/costs, precommit fault rollback, postcommit poison and independent native checkpoints. |
| W05 | Generic modeled firm RFQ/spread quote eligibility, signed ratios/net limits/fees, consumed-capacity deduplication, matched-parent remainder and actual quote/commit provenance. |
| W06 | Actual collateral-sensitive borrow admission, rate/recall/funding/FX between fills, real risk-reducing orders, final joint-risk acceptance/rejection and settlement availability. |

The public route is unchanged:
`QuantBTEndpoint.event_driven(input_mode="orders", backend="rust", accounting_backend="native_currency_v1").simulate(financial_request=request)`.
Opt-in `FinancialReplayRequest.order_bundle.package_bundle` uses the new records
from `quantbt.core.package_execution` and `quantbt.core.package_events`.
An old/missing native capability fails explicitly; it does not replay per-leg
execution in Python. Readonly typed SoA and `result.summary()["packages"]` expose
the [canonical view-data contract](package_view_data_contract.md).

## Numerical Oracles: Expected Equals Actual

| Case | Actual Public Result / Interpretation |
|---|---|
| Triangle, no fees |100A ->100A; three real fills and one canonical account. |
| Triangle,1% received-currency fees |198B ->588.06C ->97.0299A. Each next leg consumes actual net output, not theoretical gross proceeds. |
| Triangle, partial final allocation |49.5A +288.06C. FX-valued total97.51A is not97.51 spendable A; sweep/lifecycle remain incomplete. |
| Partial hedge/cancel race |Primary fills3 of10; hedge fills2, then0.5 during cancel, then0.5 after cancel effectiveness. Actual residual integral27BASE*seconds on the seconds-scaled tape; original primary completion stays30%. |
| Pending completion at23/25 |Audit full-fill residual bounds[0,7.5] across4 feasible paths, then[0.5,7.5] across2. Pending primary risk is not hidden by working hedge projection. |
| Stale factor |First unsupported instant51ns through100ns contributes49ns unknown duration; no zero-risk extrapolation. Sparse100day scaling retains the same fills and scaled exposure-time amounts. |
| Modeled firm quote |Ratios+2/-3, parent target5, matched2 -> actual+4/-6, parent40%, remainder3. Actual quoteID77/commit source retained; indicative quotes have no commit. |
| Joint risk accepted/rejected |Two linear legs+1/-1, cash5 and parallel90/90,110/110 scenarios: joint loss0 accepts both, despite isolated-leg shortfall5. Added90/110 scenario loses20 and rejects without phantom positions or depletion. |
| Financed five-leg account |Initial cash10+collateral100; funding+2, interest7, repay100 principal: cash5, flat trading positions, debt0. Collateral FX0.5 leaves NAV55. |
| Recall before repayment |NAV59 but cash12 versus due103: actual due-currency shortfall91. Solvent value is not free repayment capacity. |
| Transfer/redemption |Dependent trade waits for completed return/payment and client receipt: return physical20/receipt25 -> dependent25/fill30; redemption cash30/receipt35 -> dependent35/fill40. Unpaid claims remain incomplete. |
| Recovery |Declared unwind fills pay real fees: cash100 ->99.4. Independent committed fills survive another leg's failure; risk recovery reduces the actual position, not just a report flag. |
| Shared ownership/prefix |Two packages share the same cash/liquidity; one available lot does not fill both. Unreceived mandate mutation leaves earlier decisions unchanged. Received revision preserves original primary demand and real filled quantity. |

Net fees, native counts, marks, debt, claims, reservations and completion are
asserted against literal hand oracles, not a second simulator. Eleven actual
public packets with complete buffer/trace manifests remain in the ignored evidence
lane; [trace indexes](package_first_divergence_traces/index.json) bind exact hashes.

## Tests And Corrective Findings

| Final Gate | Actual Result |
|---|---|
| Rust engine library, single thread |370 passed,0failed,0ignored |
| Q121-11 public Python suite |649 passed,0failed,0skipped |
| Affected foundation/options regression |2,380passed,0failed,0skipped; exactly two optional baseline cases explicitly deselected |
| Architecture / documentation anchors |PASS, no threshold/exception inflation |
| Final native build / extraction |Offline PASS, exact candidate005, no installed site-package replacement |
| Host cleanup |PASS,1,267 protected files unchanged,157host PIDs reviewed, no busy scratch owner |

The expanded optional regression originally failed two legacy Nautilus-options
tests; both failed identically on baseline source. They remain
[open out-of-scope findings](out_of_scope_findings.md), NOT passing tests or a
certificate that the entire repo is green. Baseline diagnostic-wrapper success
means reproduction matched, not test success.

All failed/intermediate receipts are retained. In-scope review fixed received
valuation/reservation-token misuse, recovery canceling its own reducing order,
hidden full-frame market delivery, stale-risk validity and commit provenance.
The final added mandate tests caught a genuine actor-clock error: a native event
incorrectly observed residuals at future client receipt, causing a retrograde
event failure. Candidate005 now uses the canonical action actor's `known_at` for
observation and native wakes; all649public cases pass after that correction.
No test amount, tolerance, risk margin or clock contract was relaxed.

Precommit fault stages1..7 run for both shared-book and modeled-firm-quote lanes.
They restore the full relevant workspace except explicit rejection metadata.
Stage8 preserves committed fills/liquidity/watermarks, marks output incomplete
and poisons unqualified continuation. Checkpoints do not share mutable state.
See [atomic boundaries](atomic_transaction_boundaries.md) and
[revision/information rights](source_revision_dependencies.md).

## Measured Cost And Resource Use

Protocol: three warmups plus15fresh-account measured repetitions per tiny public
workload, one numeric thread, zero Python strategy callbacks. The execution
column includes the public adapter; the cold summary is measured separately.

| Workload | Execution p50 | Execution p95 | Cold Summary p50 |
|---|---:|---:|---:|
| Sequential triangle |1.400ms|1.559ms|0.263ms|
| Partial hedge/cancel |2.471ms|2.793ms|0.264ms|
| Modeled atomic quote |0.539ms|0.597ms|0.217ms|

Process high-water RSS in the measured lane:215,207,936bytes. Samples are small
descriptive cost measurements, NOT a tail-latency guarantee or matched-baseline
speedup. No claim of universal high-churn/family/WFO performance closure follows.
Final Rust-test owned-tree peak1,159,245,824bytes and scratch386,990,080bytes stay
inside the approved2GiB/4GiB caps. No new environment, dependency or data download.

[Cleanup receipt](../../maintenance/Q121_11_CLEANUP.md) removed only inactive
registered scratch, recovering254,136,320available bytes. Final available space
15,662,723,072bytes exceeds the5GiB reserve. Evidence/artifacts/logs remain about
17MiB, below64MiB. Exact wheels, failures, source, private inputs and primary/offline
tooling are retained. Cleaned native import scratch must be re-extracted before
any rerun; this is not a fresh installed consumer proof.

## Limits And Next Decision

No known unresolved correctness defect remains on the qualified generic modeled
contracts. This is not a declaration that every possible input or market is
certified. Observed/venue-native RFQ and spread execution need qualified private
quote access/profile data; independent books/public prints are not substitutes.
No cross-account/cross-venue atomicity, universal liquidation optimizer, inferred
beta/hedge ratio or automatic dependent historical restatement is advertised.

Audit adverse completion is a bounded frozen-price full-fill subset envelope;
ambiguous/path-dependent cases return unavailable, not zero. Product/financial
foundation oracles are rechecked in the affected suite, not promoted into claims
that every family has a new real-strategy pilot. The guide's310planned records
and96work packages are not test counts.

Q121-12 owns family/public-route pilots and issue#70/#71 disposition. Q121-13/14
own APF/archive/replay; Q121-15/16 own broader WFO/performance, chart rendering,
installed/remote and release gates. None was started or waived here. No push,
merge, CI dispatch, tag, version activation, publication or live trading occurred.

The [machine-readable qualification](local_qualification.json),
[coverage](acceptance_coverage_matrix.json), [policy matrix](package_policy_matrix.json)
and [risk report](joint_risk_integration_report.json) provide the exact handoff.
