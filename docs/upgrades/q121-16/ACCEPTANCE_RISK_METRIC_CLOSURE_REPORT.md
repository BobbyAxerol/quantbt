# Capital-Risk And Metric-Status Closure

23 November2026UTC. **SOURCE_PUBLIC_CONTROLS_PASS / AFFECTED_ARTIFACT_OPEN.**
[Admission](ACCEPTANCE_RISK_METRIC_CLOSURE_ADMISSION.md), machine index
`acceptance_risk_metric_result.json`, and the existing
[scope reconciliation](ACCEPTANCE_WITNESS_RECONCILIATION_REPORT.md) apply.
This closes specific source/report omissions in I72-01/API-08/I72-15. It does
not close Q121-16.7/16.8, reissue the whole310requirements, reopen16.6 or permit
CI/release. No optimizer, financial engine account, native import/build or
market-data request occurred.

## What Changed

The fitted APF research allocator now exposes
`analysis.allocator.capital_risk` in the full JSON and Markdown. The original
dimensionless `risk`, covariance, weights, return/dependence fields and
selection procedure are unchanged. The existing risk calculation is reused
once; the new view only scales its totals and signed components.

For fixed declared opening model capital C, variance/components scale by C
squared and volatility/Euler components by C. Currency, interval, component
order, nonannualized units and fixed-capital/model-only basis accompany the
numbers. This is not current-NAV risk, realized PnL attribution, VaR/ES,
collateral, executable allocation or a confidence interval. C comes from the
capital mandate interpreted in the matching declared analysis risk/return
currency; it is not inferred from account cash or a chart's final equity.

Missing mandate/interval or a risk-versus-return currency mismatch returns an
explicit unavailable reason. No default capital, stablecoin peg or implicit FX.
Zero variance leaves volatility contributions undefined. Overflow/underflow
returns its own status and null monetary-risk cells, not Inf/NaN or fabricated
zero risk; the original return-risk data remains retained.

## Actual Numeric Witnesses

The public scale control uses synthetic daily data,128training and128evaluation
observations and a zero-size contribution control. It is a mathematical/API
fixture, not a new alpha/economics study or a claim of future forecasting edge.

| Fixed model capital USD | Model variance USD squared | Model volatility USD / daily interval |
|---:|---:|---:|
|20,000 |2,179.36444398 |46.68366357 |
|200,000 |217,936.44439829 |466.83663566 |

The tenfold scale preserves return dependence and the fitted allocation
procedure; variance scales100fold and volatility10fold. A separate literal
signed-hedge oracle has variance130,000USD squared, components+140,000/-10,000
and volatility sqrt(130,000). Negative hedge contribution is not clipped.
Cold readback also checks three full public series/771marks: simple/log return
differences stay below4.45e-16, while3,081native-equity/physical-equity/net-PnL/
unit comparisons scale10fold without an absolute currency epsilon. These are
fixture observations, not771independent market experiments.

Independent public controls exercise return/risk currency USD/EUR mismatch,
zero model covariance with nonzero model weights, and C=1e200/1e-200 numeric
boundaries. Full outputs are saved before assertions. These are actual public
service calls; the earlier helper-only coverage limit is not presented as
endpoint proof. Missing-capital and future-outcome mutation also use the public
service; the mutation changes evaluation but not fit, return risk or capital risk.

## Exact Reporting Populations

Fifteen new MET reporting tests freeze the existing Python reducer contract:

- Constant-return Sharpe: null, `undefined`, count2 and the exact existing
  population reason; one return with ddof1 remains `undefined`, count1.
- Positive-period/trade/action PF with no losses: null, `no_loss` and the
  zero-loss denominator reason. No-gain/no-loss remains `undefined`.
- Empty observed period population: `insufficient`; a missing return witness:
  `unavailable`. These are not interchangeable statuses or invented score0.
- Metric ID, unit, value, status, count, reason and finite JSON are all checked.

No estimator/reason text, WFO Sharpe objective, financial scorer, Ridge or
closed-action completion policy changed. This MET contract is not relabeled
as every other Sharpe/ledger contract in the package.

## Tests, Parity And Review

| Evidence | Scope |
|---|---|
|Expected RED |One public test fails specifically on missing `capital_risk`; its two complete prepatch responses and original pytest failure remain. |
|36targeted PASS |21capital-risk/helper/public cases plus15population-status cases. |
|30regression PASS |Selected existing APF math, prefix/role, cache, cost and boundary cases. Two export/plot nodes were explicitly deselected, not counted PASS. |
|4public boundary PASS |Currency mismatch, zero variance, overflow and underflow through the public service. |
|Canonical legacy parity |Both matched pre/post public dossiers are identical in all legacy values and JSON types after removing only the new attachment. Not byte identity across the schema addition. |
|Full captures |11dossiers: two prepatch and nine current. Lossless gzip/readback; largest raw JSON1,404,860B, below2MiB. Other regression analysis calls are charged, not claimed absent. |
|Independent static review |No source correctness findings. Its helper/public coverage limitation was followed by the four actual public controls; its original receipt stays intact. |
|Architecture |PASS; unchanged plot/table function bodies verified from genuine source preimages. |

All70selected current named tests PASS, with zero native-import attempts.
Sixty-six were retained without rerun after the final successor added only
four tests and changed the not-yet-executed cleanup-stage selector. Their exact
production, test and test-runner dependencies remain unchanged. This is not
70newfinancial runs, all regression tests or whole-guide acceptance.

The expected RED remains a real pytest exit1, not rewritten PASS. One cold
source-reconstruction assertion failure is also retained: the initial prefix
included a later-added math import. Its narrow successor removed that added
line only in the evidence copy and matched the sealed old source SHA exactly.
That copy is labeled reconstructed bytes, not an original preimage or preserved
stat metadata. Genuine production/document preimages were captured before edits.
A separate fixture-provenance reader initially assumed a root
`tests/__init__.py`; this repository uses a namespace there. Its FAIL remains;
the successor verifies the initializer's absence and the four actual fixture/
package/conftest hashes against the pre-lane custody. No test or account rerun.

## Source, Artifacts And Remaining Work

Exactly two existing package files changed (`research.py`, `research_views.py`)
and one was added (`capital_risk.py`). Native/account/optimizer/metric-estimator
source is unchanged. Four plot/table function ASTs in the view module are
unchanged; old visual receipts keep their bounded source/data scope, not a
new944-export claim.

The old3d7fce69core artifact does not contain this new APF view. A final core
producer and affected installed APF consumer proof are still required after
the remaining source scope is frozen. Keep old artifacts/receipts and unaffected
execution witnesses at their exact scope; do not reissue a blanket current
source certificate. No native rebuild is justified by this APF-only change.
The reduced `public=True` disclosure schema is unchanged; the full research
attachment is not silently added to that redacted summary. Its installed privacy
check remains part of the affected consumer handoff.

The source feasibility sidecar identifies two bounded existing-contract follow-ups:
duplicate cumulative reports during actual-feedback hedge/cancel, and explicit
deadline/cancel evidence for the existing shortage policy. It ran no account.
Atomic matched-partial parent cancel/replace is not exposed by the inspected
schema1; canceling a child, revoking a quote or adding a second package is not
an equivalent witness. That software capability/scope decision remains open,
separate from accepted observed/calibration limits. HTF composition and final
manifest/route/disposition work also remain; no scope reduction is invented.

## Resources And Custody

One source test worker/thread; current measured peak279,056,384B before final
custody. Source tests/analysis, including fixture train fits, are charged in the
ledger; no claim of zero statistical fit work or a performance speedup.
Retained cap16MiB, scratch64MiB, disk reserve5GiB+forecast. Required host custody
verifies inherited protected bytes twice and the exact authorized source/doc
transitions. No caches, environments, data, old evidence or alpha files are
deleted; terminal observed bytes/inodes and scratch status are in the index.

The first custody attempt stopped before hashing/deletion because the existing
APF documentation file had never been pinned by the inherited chain. Its genuine
preimage matches the pinned a2c2751Git content exactly. The narrow successor
adds that one verified first pin, keeps strict old-hash checks on every existing
protected file, and tests five positive/negative provenance cases. The original
FAIL, helper bytes and report/index snapshots remain; no product or test source
changed and no70-node/account rerun occurred. The failed custody is conservatively
charged its full600second allowance, not claimed as measured runtime. Full delta
replay and both protected hash passes are still mandatory before final acceptance.
