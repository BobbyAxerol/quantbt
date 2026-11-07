# Q121-16 Bounded Source And Evidence Review

Status: **REVIEW_COMPLETE / FINAL_LOCAL_CANDIDATE_QUALIFICATION_PENDING**.

This handoff creates only this file and
[issue_resolution_register.json](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/issue_resolution_register.json).
No tests, builds, project imports, network calls, private-alpha studies or commits
were performed by this review. JSON inventory, local file reads and read-only
SHA-256 comparisons are not new execution receipts.

## Authority And Candidate

Read [AGENTS.md](/root/bobby/pool_alpha/quantbt/AGENTS.md), the [unified Q121-16 plan](/root/bobby/pool_alpha/quantbt/upgrade/implement.md),
[guide Q121-16.A-I and chapters 37-44](/root/bobby/pool_alpha/quantbt/upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md), its acceptance registers and
35.8/43.4 exit gates, and the [current local registration](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-16/registration.md).
Current owner instructions authorize this bounded docs lane; the parent owns
the separately registered exact local builds and consumers.

- Public target: core **1.2.1** / native **0.4.4**, local candidate only.
  API 0.4 / core ABI 0.5 and independent Q121 capability negotiation are retained.
- Owner accepted Q121-15's scoped disposition. Its **7 PASS / 27 INCONCLUSIVE**
  warm comparisons remain those results, not performance PASS. Old receipts
  retain their original pending/failure/skip wording.
- Native-currency financial-request WFO is owner-approved **NOT_SUPPORTED**.
  No NAV history, Sharpe scorer, window lowering or account continuity is invented.
- Only local CPython 3.12/Linux x86_64 can be qualified by the parent's lane.
  Remote CPython 3.11-3.13 / Ubuntu 22.04-24.04 six-cell qualification is
  **NOT_RUN / NOT_AUTHORIZED**. No support downgrade, publish, CI, push, merge,
  tag, issue closure or production activation is authorized here.

Guide SHA-256: `436752f1b60877f24bfe8453b9e99f9abdf34bade345839b4cb7ab3f633955bc`.
Companion SHA-256: `25dd71769e22a01894c1fe8144bf7b98356994929c06f5d46ed38a97dddf55fa`.
The JSON register pins local source, test, manifest, command/JUnit and report
references individually. The guide's 32 arithmetic checks are reference-only,
not QuantBT acceptance runs.

## Snapshot And Invalidation

Snapshot: **2026-11-07T13:55:50.043Z**; observed HEAD
`3aef56a87e87943537351a266bd52f5eed19c253`, branch `feat/v1.2.1-economics-apf`.
Entry HEAD was `0128b0417b3e790777810edd5834592564c7a8e0`.
The shared checkout changed in the parent lane during review. This is a
non-atomic source snapshot, not a clean final-candidate freeze; per-file hashes
in the register identify reviewed bytes. Concurrent changes were not edited.

All **31** members of [Q121-15's narrow production scope](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-15/source_authority_changes_v4.json)
match their retained hashes. Comparing 1,427 source/test/build inputs in the old
`public-final-source-v5/source-pins.json` finds nine changed pins:
`pyproject.toml`, `rust/Cargo.lock`,
`rust/crates/quantbt-domain/src/generated_product_contracts.rs`,
`rust/native_event/Cargo.toml`, `rust/native_event/pyproject.toml`,
`src/quantbt/__init__.py`, `src/quantbt/core/generated_product_contracts.py`,
`tests/corpus/generated/product_contract_cases.json` and
`tests/q12115/test_closeout_evidence.py`.

The owner identifies the version/generated-registry update as having no
economic behavior change. These differences require affected compatibility,
artifact and final-consumer evidence, **not an allegation of financial
regression, automatic invalidation of unchanged economics, or optimizer reruns**.
The old selected private native wheel is hash
`8dedbb1051c03a45d963a888eddf4f0a4f449e41a137fca05db4e3f6199b4f6c`;
its 0.4.3 filename does not certify public 0.4.4.

## Parent Execution Addendum

Follow-up snapshot: **2026-11-07T14:03:23.627Z**. These are retained parent receipts,
not tests/builds run by this reviewer.

- Native 0.4.4 offline local producer: **PASS**, at
  [native-build-v1/receipt.json](/root/bobby/pool_alpha/quantbt/.maturin/q121-16/attempt-001/native-build-v1/receipt.json).
- Corrected core v3 wheel/sdist/sdist-wheel producer: **PASS**, with 467 source
  files, no private members and source/package metadata comparison, at
  [core-artifacts-v3.json](/root/bobby/pool_alpha/quantbt/.maturin/q121-16/attempt-001/core-artifacts-v3.json).
  Exact artifact digests are pinned in the JSON register.
- Independent/source/harness controls: **42 PASS, 0 failure, 0 skip**, at
  [independent-challenge-green/receipt.json](/root/bobby/pool_alpha/quantbt/.maturin/q121-16/attempt-001/independent-challenge-green/receipt.json).
  The red witness remains **36 cases / 3 failures / FAIL_RETAINED**.
- A genuine later reporting defect was reproduced: positive finite unit NAV
  1e200 to 1e-200 has a quotient that underflows to zero. The narrow
  `flow_units.exact_interval` correction uses the log difference for that
  branch, retaining ordinary results and negative-equity policy. This later
  numerical correction is separate from the earlier version-only update;
  native/accounting/objective/WFO methodology is not changed.
- Earlier core artifacts are not final-source proof. Source42 and corev3
  production are **not installed-pair qualification**. The last inspected
  `install-wheel-v3` invocation is `FAIL_RETAINED`; subsequent successful
  installation/consumer evidence is not certified here. Parent broad native
  regression is in progress, not silently PASS.

## Three Evidence Axes

| Axis | Retained coverage | Boundary |
|---|---|---|
| Contract conformance | Scoped modeled family/accounting and read-only APF source witnesses | Not final-pair installation or every contract tuple |
| Observed integration | Q121-09 has one bounded ETHUSDT displayed-spot taker slice | Not carry/receipt/options/APF archive coverage or hypothetical live-fill truth |
| Empirical calibration | No eligible issue-specific venue/model calibration certificate | Synthetic controls and implementation parity do not calibrate queue, latency or impact |

For #68-#72, the register reports **PASS_WITHIN_SCOPE on named retained contract
fixtures**, **NOT_RUN for issue-specific observed integration and calibration**,
and final-pair qualification pending. This does not mean every source requirement
passes. APF archive protocol alone has no matcher-calibration obligation;
research estimators still do not gain empirical market calibration from eight
synthetic null seeds. #30/#41 contract coverage is only the historical selected
subset described below, not whole-issue current qualification.

Financial parity compares actual postings/state under a common contract;
execution parity additionally needs matched market/latency/matching assumptions;
policy parity needs the same actor-known feedback, code/state and RNG.
Terminal NAV, a rendered chart or a guard PASS cannot substitute for these.

## Issue Reconciliation

Exact test nodes, public routes, retained first divergences, expected/actual
values and hashed evidence are in the JSON. No issue was newly reproduced here.

| Issue | Existing route and retained witness | Disposition |
|---|---|---|
| #68 | Existing arbitrage/portfolio funding routes; native-currency spot-perp and recorded-fill replay. Strict missing/unknown-key tests; late-after-exit actual entitlement gives NAV 991.8 to 992.0 on four actual fills. | Scoped fix evidence. Daily fixed-lot behavior was already fixed at baseline; wrong alias silently zeroing was a separate defect. Late-entitlement blocker is superseded, not still open. |
| #69 | Explicit native-currency family through existing arbitrage/portfolio facades; borrowing, interest, capacity, surviving debt and repay. Financed pilot NAV 988.0 on four fills. | Old linear spot/debt proxy now explicitly rejects with `ARBITRAGE_NATIVE_CURRENCY_REQUIRED`. Guard success is not legacy auto-translation or venue credit certification. |
| #70 | Actual triangular facade: 100 A to 97.0299 A after output fees; partial last leg retains 49.5 A plus 288.06 C, marked NAV 97.51. Four-currency and fee-boundary controls use the generic portfolio facade. | Executable modeled currency flow, not venue/cross-venue atomicity. Do not relabel every generic control as triangular-facade/LEG-12 parity. |
| #71A | Generic distribution/rebase/share receipt-debt-hedge family and boundary oracles; five actual fills, NAV 1045.846, terminal hedge -292 lots. | Full debt/claim exposure and actual hedge resizing, not a reward-to-funding workaround. Package complete is not account flat. No private reporter/BETH issuer or observed receipt certification. |
| #71B | Declared native joint-scenario portfolio/options risk; common-path loss 0, independent basis shock loss 20; actual hedge close increases scenario requirement. | Scoped scenario conformance. Historical independent-extrema OHLC stress is not realized simultaneous liquidation; no universal venue-PM or legacy-route replacement claim. |
| #72 | Actual `QuantBTDiagnostics`/APF alias, folder/frame/resolver sources and CLI; return/dependence/contribution/bridge controls and explicit shared-account replay. Shared 10,000-capital run fills once/NAV 9,900 versus two independent sleeves/NAV 9,800. | Implemented read-only synthetic source scope, not live execution/alpha superiority. Original issue is title-only. Earlier CPython 3.12 core-only install is metadata-version 1.2.0, not final 1.2.1/0.4.4. |
| #30 | Root `test_phase30b/c_*` owners exist. Q121-01 selected public lifecycle receipt has four passing cases. Its Nautilus payload case is mocked adapter acceptance. | Preserve closed export state. Modern Q121-15 native directory is not the entire legacy root lifecycle suite or external Nautilus parity. Current complete legacy receipt not located in this reviewed chain. |
| #41 | Root portfolio review and phase41 institutional tests cover fees, reversal turnover, post-cost admission, causal risk-parity and masks. Q121-01 selected receipt has four passing cases/44 deselections. | Preserve closed export state. Current test definitions and mature portfolio meta-selection do not prove every root accounting regression executed. Comment body was not supplied/reviewed. |

Primary retained successors:
[Q121-12 late-entitlement qualification](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-12/late_entitlement_qualification.json),
[current family coverage](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-12/acceptance_coverage_matrix-current.json),
[Q121-13 qualification](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-13/local_qualification.json),
[Q121-14 qualification](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-14/local_qualification.json) and
[Q121-15 reconciliation overlay](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-15/acceptance_coverage.json).
`reporting-regression-current` remains a failed parent command even where named
APF cases passed. Historical source locks, skips and deselections are preserved.

## Requirement Inventory

[The frozen register](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-01/evidence/acceptance_coverage_matrix.json) contains **310 unique records**,
not 310 tests passed: **230 inherited + 80 supplemental**, with **96 work
packages**. All 310 baseline rows and their three axes retain historical
`NOT_RUN`; that is a planning snapshot, not a statement that later tests did
not execute.

| Family | Range | Records |
|---|---|---:|
| T | T01-T80 | 80 |
| I72 | I72-01-I72-22 | 22 |
| API | API-01-API-40 | 40 |
| E121 | E121-01-E121-48 | 48 |
| R121 | R121-01-R121-16 | 16 |
| A121 | A121-01-A121-24 | 24 |
| HDA | HDA-01-HDA-16 | 16 |
| LEG | LEG-01-LEG-12 | 12 |
| ATM | ATM-01-ATM-12 | 12 |
| CAU | CAU-01-CAU-16 | 16 |
| ECO | ECO-01-ECO-12 | 12 |
| ACC | ACC-01-ACC-12 | 12 |

Successor maps are heterogeneous: Q121-02 has 12 subset rows; Q121-12 six
work-package rows; Q121-13 52 rows; Q121-14 51 rows; Q121-15 40 named
requirements plus H01-H08 reconciliation. They overlap and cannot be summed
into closure. All applicable records need an evidence join, not 310 independent
reruns; explicit profile exclusions require rationale/owner disposition.

## Five Manifests

The five baseline files live in
[Q121-01 evidence](/root/bobby/pool_alpha/quantbt/docs/upgrades/q121-01/evidence).
They are retained planning/source artifacts, with successor references below
and exact hashes in the JSON; no old manifest is rewritten.

| Manifest | Actual inventory and successor | Remaining obligation |
|---|---|---|
| `acceptance_data_manifest.json` | Eight registered pack IDs; Q121-12 actual synthetic family packets, Q121-13 APF inputs, separate Q121-09 observed slice | Final source/profile/data/opening-state pins and allowed claims |
| `acceptance_coverage_matrix.json` | 310 unique baseline rows plus phase02/12/13/14/15 subsets | Join all applicable requirements to actual routes, independent oracles, expected/actual, commands/results and mutations |
| `real_strategy_pilot_registry.json` | Seven baseline controls; 10 generic family categories/16 current packets; APF artifact pilot; private alpha runs 0 | Actual behavior coverage; mandatory real-use/observed evidence or explicit scoped owner disposition |
| `test_execution_plan.json` | Historical plans plus current local Q121-16 registration and budgets | Actual final-candidate command/resource/cleanup receipts; planned commands are not proof |
| `certification_scope_matrix.json` | 16 baseline capabilities plus phase-scoped three-axis successors | Final candidate capability/profile matrix with separate unsupported, observed and calibration statuses |

## Mandatory Parent Gaps

These are **qualification/evidence gaps**, not eight newly established runtime
defects. Remaining portions are open; the addendum records actual producer/source progress. Parent work may
close them only through new scoped receipts.

| ID | Concrete gap and required next evidence |
|---|---|
| M01 | Final source/build/dependency/registry freeze and affected successor pins, including the later APF log-underflow correction. Bind source42/corev3 to final consumers; reuse unchanged native economics explicitly. |
| M02 | Native0.4.4 and corrected corev3 producers PASS. Final-pair outside-checkout wheel/sdist public consumers, canonical/native origins and handshake mismatch receipts still need review. A producer or failed install command is not installed PASS. |
| M03 | Joined all-applicable 310-record/five-manifest evidence and three-axis capability closure. Reconcile actual source/routes/oracles/results; neither plan counts nor stale NOT_RUN rows decide final status. |
| M04 | Source42 independent/source/harness controls PASS with red failures retained. Finish the final oracle/differential/mutation and supported postcommit/causal index and artifact binding; pin common-contract external reference or disposition. Neither42 count nor mocked Nautilus acceptance is external/installed parity. |
| M05 | Map existing affected-current-source #30/#41 receipts or execute the approved focused legacy public lifecycle/portfolio accounting regressions. Include reversal/post-cost/warmup/masks and reduce-only/parent-OCO, not just modern-directory counts. |
| M06 | Required real-use/observed family pilots need exact receipts or explicit capability-scoped owner disposition. Generic policies are valid model evidence, not private alpha; missing inputs block only promised profile claims. No universal calibration/profit gate. |
| M07 | Exact-pair installed public examples, APF folder/frame/CLI/notebook-service and shared-renderer/export numeric/artist/image proof. Keep physical funds versus unit NAV, DD >100%, null domains, missing facts, themes/layouts and supported formats. |
| M08 | Final local capability/release matrix, rollback/compatibility boundary, evidence/resource/cleanup index, independent review and final owner decision bound to final hashes. This source review is not that terminal approval. |

Prior apparent gaps that are **not** reopened: Q121-12 late funding entitlement;
Q121-15 H01 liquidation-reset composition, H02 fresh policy under reused
preparation, H03 synchronous sink prefix, H05/H08 current-source handshake/data.
H06/H07 are explicit public scope limits/unsupported APIs. H04's 27
INCONCLUSIVE performance comparisons have owner-accepted scoped disposition,
not unprovided approval or performance PASS.

## Explicitly Scoped Limits

- Native-currency WFO rejection is approved supported guard behavior, not a
  hidden mandatory feature implementation.
- Inverse recorded valuation/settlement does not certify inverse order matching.
  Generic spread/RFQ models do not certify observed firm access, native venue
  package rules, exact queue or historical portfolio margin.
- Unqualified AMM/bridge/finality/quanto and product tuples stay profile-gated
  or explicitly rejected. A promised profile cannot be silently downgraded.
- Supported in-process checkpoint/sampler continuation and synchronous sinks do
  not imply arbitrary full-WFO/Python-state restore, fsync or OS-crash survival.
- Missing issue-specific observed packs/calibration are explicit, not global
  failures of synthetic accounting. The one Q121-09 taker slice cannot be
  borrowed to certify receipt/funding/options/APF archives.
- Remote/platform qualification remains outside this approval. It blocks broader
  certification claims, not an honestly scoped local CPython 3.12 handoff.

## Custody And Exit

Issue facts are from the pinned guide's embedded user export, not live GitHub.
Standalone export SHA reported by the guide:
`f10e878c9db2a66bec945f66686fcaac920bb21a83e13c045fb5057686eccc3b`;
original standalone bytes were not verified. Embedded-block retained SHA:
`1a1dab8cd1d29bc34b9344c634df3d14310b71b990ae8f0772e6ec7af43fb5b9`.
#72 remains body-null; #30/#41 remain closed in that export only.

Local `.maturin` paths are retained evidence, not wheel resources or a reason
to distribute private payloads. No prior receipt, README, CHANGELOG, plan or
source file was modified by this review. The two new files are a bounded
handoff to the parent; final local candidate acceptance and any later remote
qualification/publication remain separate decisions.
