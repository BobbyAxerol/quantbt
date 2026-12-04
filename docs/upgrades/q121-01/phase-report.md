# Q121-01 Phase Report

## 1. Status And Scope

PHASE_REVIEW_READY within baseline/inventory/reproduction scope; owner closure
and Q121-02 approval remain separate. All six work packages have deliverables.
No financial-runtime fix, method change, optimizer study, data acquisition,
build/install, remote workflow, push, merge, tag or publication occurred.
The [unified phase](../../../upgrade/implement.md#q121-01) and
[authoritative guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#q121-01)
govern this scope. The original guide and companion bytes remain unchanged.

## 2. Baseline To Candidate

- Approved base: `626805e88da14c92057f2db113c6766a923ea40f`, dev-derived branch
  `feat/v1.2.1-economics-apf`. The existing owner plan hunk is preserved/uncommitted.
- B0: existing non-editable core1.2.0/native0.4.3, CPython3.12.13, Linux x86_64,
  glibc2.35. Canonical imports are in its site-packages, outside the checkout.
- B1: explicit checkout imports, same production Python/Rust and locks. All387
  core-wheel members match the installed distribution and corresponding source;
  two native-wheel members match the installed companion. No mismatch was hidden.
- Public native API0.4/core ABI0.5 capability, descriptor and binary hashes are
  pinned. Local rustc/cargo1.97.1 and lock hashes are recorded; they do not prove
  which compiler built the retained public binary.
- Repo-local `.venv` is stale editable core1.1.1/native0.4.2 and excluded. B1 can
  expose stale source egg-info1.1.1 through importlib metadata; actual imported
  version, source files and pyproject independently establish1.2.0.
- B2 is not built. Native candidate version/API/schema decisions belong to
  Q121-02 before boundary modification; no new0.4.3 capability is claimed.

See [exact baseline](evidence/baseline_manifest.json). This is local retained-
artifact comparison, not a current-index query or a fresh clean-install proof.

## 3. Planned Versus Actual

| WP | Actual disposition and output |
|---|---|
| W01 | Installed/source identities captured twice in fresh processes; exact core/native artifact-member checks and readonly source pins. |
| W02 | All five issues inventoried through seven subcases, each with expected/actual/first divergence and limits; same observations on B0/B1. |
| W03 | 19 source bindings cover target, legacy, static/callback/numeric reactive, intrabar/replay, portfolio, basket/arbitrage, bounded helper, options, WFO/diagnostics/Mode5 and absent APF. |
| W04 | 16 candidate capability groups and eight concrete contract tuples; no silent demotion of a release target; semantic/rollback and later version decisions registered. |
| W05 | 14 matched future workloads, repetitions, outputs, counters, baseline/candidate roles and guide no-regression policy frozen. No speedup inferred. Existing light/dark plot snapshots captured. |
| W06 | Five handoff manifests, all310 original requirement records/96WPs, separate evidence axes, pack ownership, source/guide/companion privacy and cleanup inventory. |

The [tracker](evidence/work_package_tracker.json) retains all90 later-phase WPs
as PLANNED. Requirement count310 is not a passing-test or independent-study N.

## 4. Source, APIs And Authority

[Bindings](evidence/source_binding_map.json) preserve specialized loops:
generic `native_portfolio` uses Numba; option finance uses the Python ledger;
explicit Rust static/target/intrabar/numeric/package executors have their own
declared contracts. Arbitrary strategy callbacks remain Python code.

The exported bounded-package helper is **not** a lowering reached by generic
`QuantBTEndpoint.arbitrage`. Its execution coordinator commits via FullSession;
the domain preview is not a second financial ledger. APF is not an existing
facade; current AlphaDiagnostics/archive/report services are adjacent reuse.

Existing public forms/defaults and Mode1/4/5 sampler/Ridge/selector/data roles
are unchanged. No production source or dependency lock was edited.

## 5. Contracts And Decisions

All seven owner ADJ clarifications and VIS requirements are assigned to the
relevant existing phases. Financial, execution and policy parity remain distinct.
No-fill does not imply zero return; native risk numeraire differs from display;
reward/debt/claims cannot be swept into funding to manufacture neutrality.

Data acquisition stays with Data Layer. Its received companion hash matches;
proposed consumer schemas are not existing APIs or qualified datasets. Stable
InstrumentId remains distinct from definition revision despite the V1 sketch.
No local-provider inventory was performed, so no claim is made that data is
absent. Q121-02 must admit actual immutable manifests and the mini bundle.

## 6. Tests And First Divergences

| Baseline subcase | Observed result | Disposition / later owner |
|---|---|---|
| #68 daily funding | Hourly/daily fixed-position equity `[1000,1000,997,994]`; total funding6quote. | ALREADY_FIXED within constant-position/reference-price control; broader event contract05/12. |
| #68 alias | Correct enabled-leg key receives2quote; wrong key receives0 and is accepted. | PRESENT; strict binding02/05. |
| #69 short spot/debt | Short spot−1/perp+1 accepted without borrowing capacity. Borrow0 and0.365 produce identical equity1000. | PRESENT capability/accepted-contract gap;02/04/05/07. Illustrative simple interest0.0666667 is not a venue rule. |
| #70 triangle | Actual public facade raises schema-only NotImplementedError. | Guard is valid, executable currency graph missing;08/11/12. Ideal97.0299 is arithmetic only. |
| #71A receipt | Valid frozen plan `[+1,−1]`; hypothetical ratio1→1.02 leaves delta+0.02. No receipt/reward ledger executed. | DOC_GAP; fixed units are not themselves a bug. Original private wrapper/source convention not reproduced;05..07/11/12. |
| #71B joint path | Exact opposite legs on identical tape: coherent price PnL0; independent-extrema stress drives equity100→0/liquidation. | PRESENT declared-model limitation;07/09/12 must separate stress from coherent execution. |
| #72 APF | Proposed named APF facade absent; arithmetic equal-return correlation1. | DOC_GAP/new service;13/14. Title-only source, no invented issue body. |

The installed/source observations match exactly, excluding timing fields.
Separately, a public explicit-Rust static-event control matches the Python full
parity certificate: two fills, fees0.2, final equity999.8 and final quantity0.
That is not blanket lifecycle/callback/L2 certification.

Final test counts, overlapping attempts and retained failures are reconciled in
[test results](evidence/test_results.json). The three independent-review gaps
were reproduced before repair, then covered by capture-admission, source-edge
and frozen-scope mutation tests. A wrong `pub fn` locator during the repair caused
the retained unit-004 failure; the actual private Rust method was then bound
without changing Rust. Failed receipts are not relabeled PASS.

## 7. Outcomes And Allowed Interpretation

Q121-01 establishes which baseline is being extended and which problems require
later implementation. It does not demonstrate alpha edge or improve economics.
No original issue is closed. Receipt/triangle references are not claimed as
executed domain finance. No observed book, hidden queue, venue PM or APF study
was certified. The [three-axis matrix](evidence/certification_scope_matrix.json)
keeps conformance/integration/calibration separate.

## 8. Performance And Resources

All14 registered comparison workloads remain NOT_MEASURED. Existing fast-path
policy is median ratio<=1.05, p95<=1.10, working RSS<=1.10 on matched contracts;
three warmups,20 paired alternating repetitions and five fresh cold processes.
Noisy/short cells remain INCONCLUSIVE; new economics needs pilot-based budgets.
The [binding amendment](evidence/benchmark_binding_amendment.json) corrects the
unmeasured plot workload's renderer owner; the original plan is retained by hash.
Future registrations use `reporting_renderer`, not the diagnostics producer.

Tiny probe timings are recorded for reproducibility, **not** a B0/B1 speedup
claim: first capture includes cold JIT while the later capture reuses its own
cache. Observation workers remained below300MiB peak RSS in the measured runs,
within the registered1GiB working budget. No primary environment or shared
cache was replaced. [Cleanup](evidence/cleanup.json) records actual terminal
host-process checks, protected hashes and reclaimed own-scratch bytes.

## 9. Charts And Public Usability

Two existing quick_plot snapshots (light notebook / dark wide) match the retained
funding account return artist and are nonblank. No renderer was changed. They
are baseline examples, not comprehensive layout or privacy certification.
Current legacy themes/reporting-request styles and return behavior differ.
Legacy tearsheet price-only leg attribution is not full multiplier/cost/carry
PnL. Missing canonical domain fields are assigned before renderer closure15/16.

See [visual requirements](evidence/visualization_requirements.json),
[light baseline](evidence/existing-quick-plot-light.png) and
[dark baseline](evidence/existing-quick-plot-dark.png). Reproduction uses the
existing environment and read-only inputs; no new portal or endpoint was added.

## 10. Defects, Debt And Limits

No known unresolved in-scope harness/provenance defect is accepted at this exit.
Baseline financial/capability findings remain explicit later-phase obligations,
not fixes achieved here. Current promotion/architecture docs still contain old
1.1.1/0.4.2 labels; their source-bound refresh is registered for15/16.

Optional CMA-ES execution was not run; cmaes was absent from B0, and the selected
factory test covers rejection/compatibility only. PyO3/source locks are pinned;
the retained wheel's exact compiler is not asserted. Clean install/sdist,
remote OS/Python matrix and public release remain NOT_RUN/NOT_AUTHORIZED.
Git's pre-existing auto-gc lock warning persists; local commits succeed. No
Git lock, ref, user edit or shared repository cache was removed to suppress it.

## 11. Next Evidence

Q121-02 should freeze stable identities, units/rounding/domains, historical
definition/knowledge fields, consumer handshake and version compatibility;
admit a genuine mini data bundle. Financial changes then follow03..12. No need
to rerun successful private-alpha optimizers to begin that work.

## 12. Rollback And Review

Tooling commits are local, with the owner dirty hunk excluded. No live state or
production migration exists to undo. Remove/revert only approved tooling/docs
changes if needed; preserve failed/passing receipts and exact baseline artifacts.
Independent source and evidence reviews and their reconciled dispositions are
listed in [phase JSON](evidence/phase-report.json). Owner phase completion,
next-phase approval and release permission remain separate.

## 13. Artifact Index

The [artifact index](evidence/artifact_index.json) pins public manifests, test
summaries, cleanup, plots and phase JSON. Raw local evidence stays under the
ignored attempt lane with source/command hashes, not in Git/wheels/PyPI.
No private alpha, credentials or market snapshot was added to public evidence.
