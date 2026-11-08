# Q121-16.2 Local Financial Transport Closure

Status: **LOCAL_SCOPE_COMPLETE / HOST_CLEANUP_PASS / OWNER_REVIEW_READY**. Owner-approved local scope only;
Q121-16.3..16.8, financial WFO, CI, push and publication remain unapproved.
The pair remains core1.2.1/native0.4.4, API0.4/coreABI0.5. This is not a blanket
310-record, observed-venue, performance or final-package certificate.

## Authority And Implementation

Follow [the phase](../../../upgrade/implement.md#q121-16-2) and its linked
guide02/03/04/08/13/40. The
[approved contract](transport_contract.md) was committed before expected traces.
The earlier [NAV component receipt](nav_component_receipt.json) remains unchanged;
this continuation qualifies the complete approved16.2scope on its own source.

| Work package | Implemented and qualified scope |
|---|---|
| A:transport | Frozen `FinancialExecutionRequestV1` or strict three-field top-level mapping; typed components only; actual compiled descriptor negotiates schema/API/ABI/capabilities. Unknown/mutable/unsupported inputs reject before session construction. Legacy component calls retain their path. |
| B:recorded facts | Typed `OrderExecutionRecordedReport` lowers to native `ObservedReport`. Existing normalizer/journal owns dedup, cumulative deltas, source/revision correction and reservation remainder. No Python financial state machine or fabricated execution. |
| C:observations | Existing native snapshots at explicit opening/event/grid/closing and pre/post capital boundaries; typed NAV, balances, positions, debt/claim/flow and price-clock witnesses. Invalid/stale/missing remain explicit, negative NAV retained. |
| D:retention | Required observations and financial/order state survive score/compact/audit; optional posting/report detail may be omitted. No terminal-NAV Sharpe/TWR or audit replay. |
| E:ownership | Fresh mutable native owner/run; sealed observation copy/pickle; prefix mutation and source-stale guards. Financial feedback rejects legacy rewind/reset/checkpoint. Existing native in-process checkpoint scope is not durable recovery. |

Focused modules separate the envelope, report input and native cold reader.
Both public financial adapters use the same execution authority and reporting
adapter. Callbacks retain deliberate received-fact decision/command boundaries;
static execution is one native call, not one call per event.

## Literal Financial And Clock Oracles

All examples are public synthetic controls, not private alpha or venue calibration.
Currency quantum0.01, one order lot1base unit, base reporting price10.

| Control | Independent expected result |
|---|---|
| Cumulative1/2/3, exact retry, repeated total3 | Only3original fills/3base units; BASE300counts, QUOTE97000counts from100000; NAV1000. |
| TOTAL10->8 after3filled | Requested10, accepted8, filled3, leaves5; QUOTE available92000/reserved5000counts, NAV1000. |
| Three actual10-count fees plus retry | Only30fee counts; QUOTE96970, BASE300, NAV999.70; a second run is identical and independent. |
| Quantity increase without financial fact | Failure with no phantom fill/base; existing order reserve3000and available97000remain. |
| Quantity mismatch/conflicting logical retry | Stop with only already committed facts retained; no duplicate cash/inventory. |
| Cancel acknowledgment before fill details | At client27, BASE remains unknown-as-zero in the received projection; actual earlier fill is not leaked before receipt30. |
| Terminal correction3@10->2@9, received42 | BASE200and QUOTE98200counts; changing correction price to8changes only the later outcome, not decisions through30. |
| Callback replaces original mapping | Executed horizon50and requested observations stay attached to the result, even when caller dict is replaced by horizon999/no-history. |
| Quote-budget callback on recorded run | Reject place/amend before reserving funds or changing order state; initial100000cash and zero fills remain. |

Legacy/envelope/mapping, static/callback and score/compact/audit are tested at
their real public routes. Product/carry/risk/depth/algorithm/package compositions
have equivalent state, postings and clocks behind the envelope; these checks do
not assert that unlike financial models or matching fidelities are equivalent.

## Final Source And Evidence

Production commit `952c0dd05feb0a1a69db15c7b2231021a74aa7a0` is bound by the
[777-member current source contract](transport_source_contract_v2.json).
The18-path NAV successor,12-path transport successor and3-path ownership fix
remain distinct immutable contracts. Historical767/773-member receipts remain
historical; the old version-only guard still rejects this financial successor.
No old claim of unchanged financial source is reissued.

Final native wheel SHA256:
`ff47e76cd9bf4987ee25133b29f87822df181eff4c7f0aae1631d3136684fe96`.
Loaded extension SHA256:
`b76eb0c869fbacea8a16b17e641b592430e3e86201db9447482b150d54fd5c45`.
The real imported binary is staged from that exact CPython3.12wheel outside
site-packages. This is not a fresh core-wheel/sdist or remote-platform proof.

| Final proof under `.maturin/q121-16-2/attempt-001/` | Result |
|---|---|
| `transport-final-regression` | **3531PASS,0failed/errors/skipped**,130.78s pytest; contracts, accounting, carry/products/risk/orders/depth/algorithms/packages/families/APF and source/consumer guards. |
| `native-transport-owner-build` | Offline optimized build PASS,141.23s, exact source/native binding. |
| `transport-artifact-probe` | Actual import/member hashes, descriptor and matched component/envelope/retention results PASS. |
| `transport-architecture` | Architecture gate PASS without raising thresholds. |
| `transport-source-final` | Exact777production members,8historical inputs PASS; not artifact or financial-invariance certification by itself. |

Earlier123report/structural,21composition,64owner-oracle and210historical-source
successor cases overlap the final3531; they are not added to its count.
The133native engine witnesses from the NAV component are reused only after
exact engine/dependency source comparison, not counted as reexecuted tests.

## Findings And Failed Evidence Retained

- Two compile failures exposed an import path and uint32report-revision mismatch;
  both are corrected. Their build receipts remain FAIL_RETAINED.
- Initial broad regression:3523PASS plus four historical-source assumptions
  rejected the successor correctly. The current guard and read-only sealed16.1
  projection are now separated. One intermediate JSON-list/tuple test mismatch
  is also retained; final3531has no exception or skip.
- Independent review found mutable-dict reporting identity and callback quote
  demand preflight gaps. Both were fixed, tested and rebuilt into the final
  candidate. No estimator, accounting law, default or alpha logic was changed.

## Cost And Resource Disclosure

One numeric thread and one build/test owner throughout. Maximum measured owned
sum-RSS1,018,437,632bytes and scratch160,034,816bytes stay below2GiB/4GiB.
No new environment, dependency, data download, service stop or optimizer run.

Matched tiny public control:5warmups,40measured repetitions/arm/retention,
alternating order. These are cold-adaptation measurements on a synthetic tiny
workload, not a general speed certificate or Q121-15 gate replacement.

| Retention | Component p50/p95(ms) | Envelope p50/p95(ms) |
|---|---:|---:|
| Score |2.317/15.334 |5.277/20.958 |
| Compact |2.040/2.506 |4.874/5.773 |
| Audit |1.706/3.352 |4.241/7.437 |

Strict validation costs about2.5--3.0ms extra at p50here; no claim of zero
transport overhead or blanket speedup. Headers/capabilities and source facts
are checked on the cold path; the nested immutable component walk occurs once
per envelope at native ingress. No account execution is replayed. Large-envelope
scaling/performance optimization remains a separately approved performance task.
All three retentions keep18requested observations/5822owned numeric bytes and
the same NAV1000/3fills; only audit retains optional report rows.

## Limits And Handoff

This first recorded adapter is lots-based and supports explicit terminal
incremental corrections. Recorded quote budgets, cumulative/working-order
corrections, fee-volume/definition revisions and mixing recorded/synthetic
matching inputs remain explicitly unsupported. Caller-authorized facts are not
venue-authenticated data. Known older wheels cannot acquire these capabilities
from a version label or fallback.

No known unresolved correctness defect remains in the tested approved16.2scope.
Financial WFO/scorer/continuity, durable whole-program recovery, new observed
calibration, remote/platform and final package/publication gates are **not**
claimed. All27Q121-15performance INCONCLUSIVE outcomes remain unchanged.

Usage: [transport/reports](TRANSPORT_USAGE.md) and [NAV](NAV_USAGE.md).
Cleanup: [registered inventory and host readback](../../maintenance/Q121_16_2_TRANSPORT_CLEANUP.md).
Final [machine receipt](local_phase_receipt.json) is emitted after host cleanup.
The159-PID readback preserves4298files with zero mismatch and recovers
153452544bytes(146.34MiB). Retained lane16,244,736bytes(15.49MiB) stays below64MiB;
14,832,955,392available bytes remain above the5GiBreserve. Current native staging
and compiler/test scratch are absent; exact wheels and all receipts remain.
Only authorized closing documentation/receipt writes follow this cleanup;
production source, tests and harness are unchanged after their final proofs.
Next approval boundary is Q121-16.3, not automatic activation.
