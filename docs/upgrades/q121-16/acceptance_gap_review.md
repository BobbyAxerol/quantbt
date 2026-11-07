# Q121 Follow-Up Acceptance Gap Review

## Authority And Meaning

Status: **READ_ONLY_EVIDENCE_REVIEW / FOLLOWUP_PLAN_ONLY / EXECUTION_NOT_APPROVED**.
Review baseline: `180c23aec9070b66de47b922dbcef90cc6afc866`, feature branch
`feat/v1.2.1-economics-apf`, candidate core 1.2.1 / native 0.4.4.
The unrelated owner edit in `upgrade/implement.md` remains protected.

The owner requested a phase-by-phase test assessment and smaller follow-up
acceptance phases, including public synthetic strategies on real market data.
This document is not a test receipt, approval to acquire data, a new performance
result or permission to implement/activate the proposed extensions. The accepted
[local disposition](owner_disposition.json) remains unchanged. The detailed
[V1.4 guide](../../../upgrade/QUANTBT_V1_2_1_UPGRADE_GUIDE_V1_4_16_PHASES_APF_ACCEPTANCE_VI.md#chapter-33)
and [data companion](../../../upgrade/QUANTBT_HISTORICAL_DATA_REQUIREMENTS_ARB_EXECUTION_V1_VI.md)
remain immutable. The follow-up is in the [unified plan](../../../upgrade/implement.md#q121-followup-acceptance).

## Evidence Ladder

1. **Contract oracle:** literal/Fraction/Decimal event expectations independent
   of the production execution law; units, order, quantities, postings and state.
2. **Public execution:** actual endpoint, actual native binary, actual fills and
   account updates; facade-versus-generic comparison is adapter parity only.
3. **Market integration:** a public synthetic strategy on observed input, with
   exact manifests and causal availability. Hypothetical executions remain modeled.
4. **Calibration:** train/holdout comparison with a valid observable target.
   Public L2 does not reveal hypothetical passive queue rank or own fill truth.
5. **Artifact/platform:** exact installed pair, outside checkout, source/import
   provenance and the specific runtime matrix. Neither source nor a wheel tag
   alone certifies a different runtime/platform.

A positive or negative strategy return is an economic observation, not a
correctness verdict. Software acceptance must not require finding a profitable
seed or lowering a gate after viewing outcomes. Synthetic alpha means publicly
specified decision logic, not synthetic fills, hidden future data or a mock engine.

## Existing Final Candidate Evidence

The [final test index](full_test_and_mutation_index.json) and
[handoff](release_candidate_report.md) retain overlapping groups. Do not sum them
as unique tests, independent studies or guide requirements.

| Group | Current scoped result | Important non-PASS or limit |
|---|---:|---|
| Financial/contracts | 2,037 PASS | Finite contract fixtures, not every profile |
| Native/event/family/package | 1,196 functional PASS plus one exact docs successor PASS | Two historical SKIP; original broad docs-link failure remains FAIL_RETAINED |
| Reporting/APF/diagnostics | 1,393 PASS | 47 historical byte/AST locks are reconciled non-PASS |
| Public WFO | 314 PASS | Existing route contracts, not native-currency financial WFO |
| Mature meta union | 379 PASS / 27 SKIP | 406 distinct identities; scalar references inapplicable on skipped contracts |
| Views/harness | 336 PASS | Representative images inspected, not every possible layout |
| Legacy lifecycle/account | 173 PASS plus ten exact successor PASS | Original ten setup errors retained; not every optional external adapter |
| Rust library/recorded orders | 380 PASS | Recorded core contract is not public arbitrary-report injection |
| Archive/resource/owner | 19 PASS | Local operational scope |

The 27 mature-test SKIP cases are unrelated to the 27 Q121-15 benchmark
INCONCLUSIVE comparisons. The final wheel and sdist-built wheel each execute
ten bounded financial-family/policy controls. Their Mode 5 donor example has
12 proposals and certifies installed wiring, not a sufficient economic study.

## Phase-By-Phase Test Assessment

Historical counts are identified as historical; later candidate regression is
the current artifact-level successor, not a retroactive clean rerun of each old
command. Missing direct mapping does not establish that implementation is absent.

| Phase | Tests already available | Missing acceptance or necessary extension | Follow-up owner |
|---|---|---|---|
| 01 | Baseline/source/wheel identities; minimal issue reproductions; five manifests and source bindings | Current per-requirement assertion/receipt join and explicit applicability; no test-count closure | 16.1, 16.8 |
| 02 | Shared 125-case finite Python/Rust corpus; identity/alias/multiplier/grid/overflow; mini-bundle/knowledge/staleness guards; 385 new Python and 381 affected cases at that checkpoint | More observed multi-product opening-state/metadata revisions; canonical envelope still guard-only, not an execution reader | 16.1, 16.2, 16.4 |
| 03 | Causal clocks, callback immutability/copy/pickle, staging, poison/cancel, reset, in-process checkpoint and suffix mutations | Model/account/debt/order state through financial WFO boundaries; persisted whole-program recovery is outside this claim; remeasure current cost, not old misses as PASS | 16.3, 16.7 |
| 04 | Four independent Decimal packs, 12 cases/50 events; generated prefixes; per-currency exact counts, corrections, reservations and full/cache equality | Longer composite paths and event/grid NAV observations, including failure after commit; real-data attribution and artifact binding | 16.2, 16.4, 16.8 |
| 05 | Funding actual entitlement, 120-day sparse borrowing, capitalization/repay/recall, receipts, redemption/transfer; late entitlement later closed by 12 | Real funding-clock changes/gaps, payable delays and composite matching/carry; missing historical capacity must remain modeled, not zero | 16.3, 16.4 |
| 06 | Linear/inverse variation, official fixing, European cash conventions, FX/Greeks finite differences and residual hedge | Observed actual dated contracts, multiple expiry/roll cycles and full mixed-account campaign; inverse matching is not established by inverse valuation | 16.4 |
| 07 | 202 risk cases at phase checkpoint; independent scenarios/IM/MM/collateral/obligation previews; later financed/recall/joint-risk integration | Longer account-partition/partial-liquidation-action campaigns and full state explanations; venue-exact PM requires its own historical rule evidence | 16.4, 16.5 |
| 08 | State/TIF/cancel/amend/partial/cumulative/fee-reserve tests; actual-feedback residual trace; latest IOC/STP/net-fee compound proofs | Executable named mappings for all mandatory state/profile combinations; supported public recorded-report path needs a narrow explicit contract if added | 16.1, 16.2, 16.5 |
| 09 | 447 new liquidity cases at checkpoint; independent seeded D/C/A streams; five size scenarios on one observed 14.11-second ETHUSDT slice | Multi-window observed integration; held-out size/cost checks; no unsupported queue/latency/impact calibration claim | 16.5 |
| 10 | Six generic algorithms, partial/working/cancel budgets, 36 matched cost cells, reused BBO/slicing observed slice | Full public alpha tasks for six policies, cancellation/protection gaps and late fees; venue-native profiles cannot inherit generic PASS | 16.4, 16.5 |
| 11 | Eleven retained package packets at checkpoint; actual-fill hedges, net fees, precommit fault rollback and postcommit preservation, RFQ ratios | Named ATM/LEG binding; wider sequential/concurrent/partial recovery campaigns; observed spread/RFQ requires firm-quote evidence | 16.1, 16.4, 16.5 |
| 12 | Ten economic families, 16 public packets after late-entitlement repair, prior-packet exact parity and current installed controls | Researcher-like public strategy campaigns on real observed inputs, not only tiny arithmetic packets; per-family data completeness | 16.4 |
| 13 | Folder/frame/CLI parity, safe immutable archives, exact TWR/FX/flow/bankruptcy, revision/cache mutations; later quotient-underflow repair | Real generated archives/revisions/opening states through current installed path; no fabricated NAV history or attribution | 16.2, 16.6 |
| 14 | Dependence, marginal-capital and null controls, train-only fitting, shared-account replay and future mutations | Real strategy archive screen-to-replay audit; distinguish conditional-on-fit CI from procedure uncertainty and disclose tail-draw resolution | 16.6 |
| 15 | Existing five-mode/routing/sampler/RNG/retention corpus, mature fit/rank, plots; 17 workloads/34 warm comparisons | Financial-request WFO implementation; meaningful full-study timing rather than 16-attempt global-only proxy; 27 performance comparisons not PASS | 16.3, 16.7 |
| 16 | Exact core/native producers, two installed consumers, 467 canonical members, 354 module origins/consumer, family/visual/privacy/cleanup proof | Rebind only affected final source/artifacts after follow-up; locked six-cell portability and public proof still unrun | 16.8 |

Sources: phase reports under `docs/upgrades/q121-01` through `q121-16`,
[historical late-entitlement continuation](../q121-12/late_entitlement_report.md),
[WFO contract index](../q121-15/wfo_causal_no_regression.json),
[performance scope](../q121-15/performance_report.md) and the final candidate index.

## Requirement Granularity And Stale Descriptions

The [final coverage overlay](final_coverage_overlay.json) contains 310 distinct
records: 157 directly named current-witness rows and 153 phase/suite-bound rows.
The following is an index-granularity count, NOT a completion or test-pass rate:

| Family | Direct / total |
|---|---:|
| T / I72 / API | 34/80; 22/22; 12/40 |
| E121 / R121 / A121 | 13/48; 14/16; 16/24 |
| HDA / LEG / ATM | 10/16; 3/12; 0/12 |
| CAU / ECO / ACC | 14/16; 10/12; 9/12 |

ATM tests do exist. First resolve their actual assertion and receipt bindings;
do not invent 12 new runs merely because the index has zero direct ATM rows.
Similarly, some `remaining_profile` prose predates compound IOC/STP/TOTAL/net-fee
proofs. Use `compound_scope_clarifications`, installed successors and owner
dispositions to derive the current view, without editing the original snapshot.

## Debt Classification

| ID | Actual debt/gap | Required closure |
|---|---|---|
| F01 | 153 suite-bound records; uneven direct binding, stale remaining-profile projection | Current requirement/assertion/contract/oracle/receipt join; actual uncovered branches get targeted tests |
| F02 | 47 historical source/AST locks; current source successor not fully migrated into CI | Keep history, add current positive/negative source guards and wire future CI without accepting arbitrary source changes |
| F03 | Two reproduced optional Nautilus baseline failures | Resolve supported adapter/fixture expectations explicitly; mocked payload acceptance never becomes external-engine parity |
| F04 | Native envelope is guard-only; public arbitrary recorded-report ingestion not certified | Narrow versioned request/report normalization and rejection/idempotency contracts if individually approved |
| F05 | Financial native-currency WFO lacks NAV history/scorer/lowering/continuity | Implement through shared runtime and WFO SPI after contract approval; no terminal-NAV Sharpe or stitched independent equities |
| F06 | Most family pilots are short synthetic controls, observed book proof is one tiny slice | Public synthetic alphas on qualified observed market inputs, sufficient lifecycle/activity and per-axis claims |
| F07 | No eligible broad calibration target/evidence | Calibrate only observable components on train/holdout; unavailable queue/own-fill targets cannot be manufactured |
| F08 | 27 benchmark comparisons INCONCLUSIVE; some point estimates slower | Matched new work-counter controls and full public studies; preserve historical missing counters and distributions |
| F09 | Exact source-final remote/public artifact proof missing | Final local consumers, separately approved remote matrix and publication/public proof sequence |

No new runtime correctness defect was established by this read-only review.
That statement does not certify the unvisited branches. Missing mandatory
release coverage is not made optional merely by calling it a limitation.

## Public Alpha And Data Acceptance Proposal

The following recipes are proposals to freeze before execution, not selected
from new outcomes. Use public parameter names and deterministic logic only;
do not import, print, package or rerun the owner's private alphas.

| Public recipe | Actual route/economics to exercise | Required market/input facts |
|---|---|---|
| Lagged channel/trend with bracket | pct-equity/target, intrabar intent/session, generic callback, command tape and numeric overlap; same entry clock/size/protection before claiming parity | Qualified OHLC/volume; explicit modeled path for intrabar, no observed queue claim |
| Forecast funding and basis carry | Actual spot/perp fills, debt/capacity, funding, interest and repay; shared account | Observed spot/perp marks/prices/funding; forecast availability separate from settled rates; borrow assumptions labeled |
| Calendar roll and European option hedge | Actual dated IDs/fixing/expiry, pending claims and surviving hedge | Near/far or option metadata and actual fixing publication; no synthetic continuous contract fills |
| Three-currency conversion cycle | Quote budget, output fee, net downstream resources, dust/partial recovery | Synchronized executable-side quotes and depth; no independent OHLC highs as simultaneous arbitrage |
| Prefunded cross-venue spread | Separate spendability, partial/non-atomic legs, delayed transfers | Per-venue account/frontier/quotes; modeled transfer delay distinguished from observed credit |
| Receipt/debt/hedge | Distribution/rebase/share exposures, liabilities, pending redemption, actual hedge resizing | Observed receipt facts when available; otherwise declare hybrid market/model and do not certify issuer history |
| Lagged stat-pair and small basket | Causal ratio/vol preparation, shared capital/risk, activity and factor residuals | Synchronized known prefix data; no full-period ratio fit or fabricated opening inventory |

**Proposed support, to approve before outcomes:** two complete calendar years
for long-horizon public market campaigns where historical coverage permits;
at least 30 actual fills and 20 closed campaigns when that ledger applies.
Carry must cross at least 20 genuine funding/accrual boundaries; dated pilots
must cover at least three registered roll/expiry cycles. Counts do not replace
time support, and these are minima, not a gate forcing positive returns.
Unavailable data/support blocks the affected claim; propose an amendment rather
than searching seeds/ranges or silently shortening the study.

For existing bar WFO, reuse the established monthly/730D/57-fold ETHUSDT 1h
window only if its snapshot is present and qualified. A new public research
study uses at least 128 attempted proposals/fold; Mode 5 formal calibration uses
256 attempts/study. Full studies are limited to representative public strategies,
not every family x mode x sampler. Cross-route coverage uses fixed certified
candidates/recorded witnesses where economically equivalent. Mature meta needs
at least 12 prior matured origins and a separately declared evaluation horizon.

Observed execution expansion proposes six disjoint windows across at least
three dates, registered without outcome selection, with at least 100 admitted
tasks and 30 actual fills per claimed algorithm across its qualified windows.
Record attempted/rejected/unfilled/partial/completed tasks, not just fills.
If a naturally inactive cell is insufficient, retain that outcome and request a
prospective extension; do not tune thresholds to manufacture activity.

Public L2 can qualify reconstruction, accessible depth and deterministic modeled
cost. It cannot identify counterfactual own fills or exact hidden queue. Any
latency/impact fit requires an appropriate observed target and a separately
approved train/holdout protocol; a provider archive delay is not exchange latency.

## Execution Order And Non-Goals

Proposed acceptance subphases **Q121-16.1..16.8** retain the original 16-phase,
96-WP and 310-record guide inventory. They are approval checkpoints attached to
existing owners, not eight already-authorized implementation phases.
16.1 resolves mappings first; 16.2/16.3 are explicit capability extensions;
16.4/16.5/16.6 close economic, observed and researcher workflows; 16.7 measures
the final behavior; 16.8 requalifies exact artifacts/platforms and hands off.

No arbitrary Python compilation, isolated/hedge-inventory venue simulator,
inverse matcher, AMM/physical/quanto engine or universal exchange calibration
is smuggled into this closure. If a required guide tuple depends on one, keep it
BLOCKED and seek explicit scope/implementation approval, not blanket PASS.
No methodology/Ridge/sampler default or profitable-alpha requirement changes.

## Resources And Reuse

Proposed local defaults remain one numeric thread, one heavy build/test owner,
RSS <=2 GiB, scratch <=4 GiB and free disk >= forecast peak plus 5 GiB. A lane
retains <=64 MiB, with a proposed shared new-retained cap of 256 MiB across
follow-ups, deduplicated by content. These proposed allocations are not granted
by the old phase receipt. Register time, data size, inode and output ceilings
before each admission; ask before a change, never increase after a failed guard.

Reuse existing valid evidence and immutable normalized slices by exact identity.
Do not rerun the completed private-alpha optimizers. Store compact typed paths,
selection/financial summaries and exceptional traces, not repeated per-bar JSON.
Freeze necessary raw/normalized provenance before cleanup; provider acquisition
uses a bounded external-data job, never the QuantBT hot path. Preserve all
historical scientific/failed evidence and referenced artifacts.
The [cleanup runbook](../../BUILD_TEST_CLEANUP.md) applies after every tranche,
including failures. This planning review creates no build/data/consumer scratch.

## Requested Performance And Actual-Strategy Amendment

Status: **PROPOSED_FOR_RENEWED_APPROVAL**, not a measured optimization result.
The [unified optimization contract](../../../upgrade/implement.md#q121-followup-optimization-contract)
now makes performance/resource work part of every subphase, not only 16.7:

| Subphase | Concrete optimization and proof |
|---|---|
| 16.1 | Hash/node/receipt index once, reuse existing evidence; avoid repeated whole-log scans and duplicate test selection. |
| 16.2 | Typed SoA ingress/observations, minimal FFI and bounded online reduction; preserve independent ledger/history/retention parity. |
| 16.3 | Shared prepared market/calendar/rates, exact dependency-aware indicator cache, candidate batches and certified full-IS/shard reuse; preserve asks/tells/RNG and permitted prefixes. |
| 16.4 | Appropriate target/intrabar/native-family endpoint per public recipe, sparse economic events and selected audit; no feedback removal to gain speed. |
| 16.5 | Shared immutable market facts, scenario-local queue/depletion, measured active-order/changed-level indexing and incremental staging; preserve fill/cancel/fault behavior. |
| 16.6 | Rights-checked cache reuse, shared panels/reducers, pruned columns, lazy plots/streamed exports and separate report costs. |
| 16.7 | Final public full-study ablations, isolated latency and separate guarded parallel throughput; no smaller trials/data or shifted gates. |
| 16.8 | One exact artifact build/source freeze, shared immutable offline dependency cache, sequential isolated consumers and dependency-scoped requalification. |

Each subphase profiles fixed saved candidates before optimizer work. Record
preparation, indicator, packing/FFI, native matching/account/carry/risk, score and
report/export separately, along with actual work, copies/allocations, p50/p95,
process-tree RSS, bounded cache/soak behavior and cleanup. No guaranteed speedup
is proposed; comparable p50 +5% / p95 +10% / RSS +10% limits remain prospective
gates, with the old 27 INCONCLUSIVE results preserved.

The proposed coordinator starts with one financial worker and admits at most
two independent alpha/scenario workers after a pilot, under the same total
2 GiB owned RSS and >=512 MiB host RAM available. Each study has one numeric
thread and unchanged observation order; builds and controlled latency runs are
exclusive. Throughput under parallel load is not single-run latency. Reset
account/orders/debt/claims/liquidity/model/reducer/RNG state completely before
any session/scratch reuse; never share mutable simulation state across workers.

Actual strategy implementations are mandatory in the approved execution
subphases, not supplied by a mocked result or a hand-authored order count. The
agent first writes public deterministic **P-TA** channel/ATR, **P-CARRY** known-
prefix funding/basis, **P-PAIR/BASKET**, **P-EXEC** task policies and bounded
**P-LIFECYCLE** roll/option/receipt examples through existing APIs. Details and
endpoint selection are in the [strategy acceptance contract](../../../upgrade/implement.md#q121-followup-public-strategies).
The protected/unprotected TA variants are not treated as equivalent backtests;
future settled funding is never a pre-boundary signal. A tiny oracle/control
and fixed-candidate admission pilot precede the existing registered long-study
supports, not replace them. No strategy code or financial study is run by this
amendment. If public examples cannot express a required stateful behavior,
request a minimal sanitized or privately supplied owner example explicitly;
do not import, log or distribute the existing private alpha pool by assumption.

Planning-only checks PASS: scoped links/anchors, whitespace, eight ordered
subphases with 15 fields each, preserved original 16/96/310 inventory and unchanged
historical guide/receipt hashes. No runtime/economic test or new data qualification
was executed by this review; no code, test or workflow source changed.
