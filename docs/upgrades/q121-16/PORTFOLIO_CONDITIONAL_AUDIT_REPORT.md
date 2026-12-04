# Conditional execution and portfolio audit

25 November 2026 UTC, local unreleased core1.2.1/native0.4.4 candidate.
[Admission](PORTFOLIO_CONDITIONAL_AUDIT_ADMISSION.md),
[structured result](portfolio_conditional_audit_result.json),
[user guide](../../conditional_execution.md),
[current matrix](OHLCV_EXECUTION_MATRIX.md).

The current candidate rejects several silently ignored execution inputs before
accounts and exposes distinct matching, protection and portfolio assumptions.
Named V4/intrabar and portfolio account controls pass their declared contracts.
Legacy V2/V3/DCA matching is not repaired by correct accounting or by a warning.
Static DCA complete-cycle protection remains unsupported even under V4.

## Findings and disposition

| Finding | Evidence and resulting behavior |
|---|---|
| Portfolio and other common facades ignored unrelated orders/intents/callbacks | Per-route consumed-field validation rejects unused non-None inputs, including empty collections, before financial dispatch. No target matrix becomes a TP/limit matcher. |
| Legacy `OrderIntent` V1 accepted an ignored V3/V4 clock | Direct backend preflight now refuses that clock. Use lifecycle commands on the event facade. V1 market-at-close/limit are retained; unsupported stop types reject before the kernel. |
| Intrabar `intent_cols` ignored unknown roles | Explicit whitelist rejects `limit_price`, `entry_limit`, `stop_loss`, `take_profit`, `trailing_stop` and other unknown roles. Canonical protection roles remain supported. Explicit intent cannot shadow a second signal/column source. |
| Target/portfolio/legacy-ladder accepted ignored `execution_contract` | Constructor now refuses it. An event clock cannot change a close-target or legacy-ladder model. |
| Other financial tapes/schedules could be ignored | Fill/funding replay, explicit intrabar funding schedules, basket and hedge-ratio inputs now have route ownership checks. Supported inputs still reach their original owner. DCA sizing aliases emit the same pre-account warning as the ladder factory. |
| `native_vectorized` portfolio ignored allocation transforms | Public and direct facades refuse non-longshort modes; choose a backend implementing the transform. |
| Portfolio backends have different admission policies | Native/legacy portfolio rebalance admission and vectorized sequential symbol-order admission are distinct. With capital1000,leverage1,prices100,targets(8,8), vectorized accepts(8,0), while the audited portfolio rebalance owner rejects both. Shared capital is not duplicated. A pre-account warning and report field now disclose the vectorized policy. Frozen numerics are retained. |
| Conditional feature columns and missing portfolio ranges were misleading | Portfolio now warns before execution; native-vectorized single-target warnings also precede accounts. Callers can promote warnings to errors. Feature columns do not create protective orders. |
| Legacy DCA reuses pre-entry extrema | Long/short controls reproduce same-bar TP from an extreme preceding close entry. Separate entry-risk controls reproduce zero-equity liquidation from pre-entry ranges even with same-bar TP disabled. Warning/report identify this unsafe legacy model; it is not a chronology PASS. |
| Static native DCA can reopen after TP/SL | Pending safety orders are not cancelled when an exit finishes. OHLC base100,TP1@103,safety99 ends long1 with no active protective exits; OLHC base100,safety99,TP2@103 ends flat. Both sequences follow V4 correctly. New `ConditionalProtectionWarning` and `conditional_protection_assumptions_v1` expose unsupported complete-cycle protection. |
| Portfolio joint extremes are a model assumption | Carried-position risk combines simultaneous adverse symbol extrema and settles a modeled breach to zero. Those extrema need not coexist in market history. Five backend entry-range controls confirm earlier entry-bar extrema are not applied to new close inventory. |

The earlier [TP/limit report](TP_LIMIT_MATCHER_AUDIT_REPORT.md) remains applicable:
V2/V3 whole-bar entry/TP can reuse pre-parent extremes, including parent/OCO.
V4 fixes ordering only for its explicit, supported opening-clock/path contract;
it does not recover observed ticks, fix a caller hardcoding V3, or supply a
missing adaptive safety-cancellation policy. No default migration is made.

## Actual tests and accounting checks

| Gate | Actual retained result |
|---|---|
| Current source reporting/input/outcome regressions | 899 nodes PASS, including351 input/assumption regression nodes; native imports denied |
| Intrabar named open/protection conformance | 80 pure reference/interpreted-Numba nodes PASS; eight original account tests deliberately excluded from this zero-account gate |
| Architecture | PASS |
| Source public roster | 105 named requests across event, structured bracket/grid, joint symbols/permutations, V1, intrabar and five portfolio owners;107 physical API calls including the original invalidated allocation account and GTD preparation error |
| First ef42 wheel and sdist-derived wheel | 14 fresh financial requests and233 pure regression nodes PASS on each isolated target; both SDK origins/versions, all RECORD members and actual native ELF checked |
| Current 8a2f wheel and sdist-derived wheel | 351 pure nodes and14 exact original request constructions/validations PASS per isolated target, zero new financial calls; both SDK origins/versions, all members and actual ELF checked. Exact preflight-only AST restoration and662 identical other package members bind the original financial cohorts |
| Whole physical work | 135 API calls,132 complete original financial returns,206 retained fills,528 complete equity/position mark rows; three pre-kernel refusals retained |
| New cold readback | Every original complete return checked against literal fills/fees, per-symbol fill order, positions and cash/equity. Available closed/open episodes, net PnL, costs and win denominator checked independently; actual cancel/expiry/amend/trigger/final working-order state checked |
| Prior current applicability | 120 genuine prior returns,188 retained fills and480 marks read on current reducers; original NativeEvent matching/accounting methods restored exactly after removing the new V1 clock refusal |
| Earlier P0–P3 witnesses | All26 named gate packets and8,558 unchanged retained references/167,295,917B re-read; their historical scopes stay historical |
| Native units | 899 engine/340 bridge units are unchanged-source scoped reuse, zero new native unit executions or native builds |

The tiny financial controls cover long/short, OHLC/OLHC, dual-touch priority,
gap protection, limit-entry/parent activation/OCO, two-symbol permutations,
cancel-before-touch, GTD expiry, amended limit price, gap stop and never-crossed
stop, reversal, explicit unit scaling, fee/slippage, capital rejection, carried
risk and new-entry ranges. Funding/product/carry/correction/async contracts keep
their separately qualified populations and remaining boundaries; this roster
does not pretend to exercise every composition again.

Closed episodes are reconstructed from the predeclared literal fill stream with
independent weighted basis and actual fees. A static DCA flat-then-reopen has one
closed episode and one open episode, not a completed protected campaign. Target,
legacy DCA and V1 results lacking typed authority remain unavailable. Equity
statistics never substitute for a missing closed-outcome source.

Actual Numba nopython signatures are captured on both installed targets for
portfolio, vectorized units and intrabar owners. The original source vectorized
signature list was not captured because its reader inspected the wrong module;
all four source results were retained and read cold. No account was replayed to
manufacture that receipt. Ten compiled bracket API calls have20 known inner
passes; other native constructor counts are NOT_INSTRUMENTED_NOT_ZERO.

## Exact artifacts and scope

| Artifact | SHA-256 |
|---|---|
| Current core wheel and sdist-derived wheel | `8a2f0507cd5692b1e171ed2eb0501b4339f1d493c6a0c9379765588b26bc4fcc` |
| Current core sdist | `fe9587c79b9174433f975b6a803f64bb6db5fc42ab2d2db37c39803ec0a541fb` |
| Retained first exercised core wheel and sdist-derived wheel | `ef42c224a6b985fee08bf4d4b9944783b3330e44a3badce5e46395d29dcbf4aa` |
| Unchanged native wheel | `496e22f3589a4e3d0fc9c940a10443b303b4885ee3f8d6da156295d4e9261fa9` |
| Actual native ELF | `86ed2710ac65ccd7384db199e7c14809b839c4776d0a00c15f796c635a136a0f` |

Two offline core producers and two sdist-wheel rebuilds, with the finite tail
admitted before its second build after discovering replay/funding input gaps.
Both generations are retained. All664 package Python
members in the current pair match current source. Seven existing members changed, one input-contract
module added,656 existing members unchanged. Native and matching/accounting
kernels are unchanged. Installed tests use targets outside the checkout, with
no source fallback. Source and artifact qualification is local Linux x86_64 /
CPython3.12 only. Remote platforms, public-index installation and release are
NOT_RUN. Artifact identities bind the named profiles, not blanket historical
installed runs or a performance promotion.

The final two source-member changes relative to exercisedef42 add only six
preflight arguments, consumed-field declarations and DCA-warning selection.
Removing those additions restores the entire exercised endpoint AST; all helper
function bodies and662 other Python members are identical. Current installed
constructors produce exactly the original14 request/config values per target,
with native imports and zero accounts. The current financial claim therefore
joins the retainedef42 original cohorts; it does not claim new financial calls
on8a2f. Current source totals979 distinct nodes including the80 pure open cases.

## Original failures and limitations

All18 guarded FAILs and every complete original result remain. Eight red
regression commands established the missing refusals/notices. Operational
failures include a string GTD fixture, missing fill-symbol reader, omitted
legacy default slippage, an unscaled unit fixture, the distinct vectorized
admission oracle, its signature reader, a missing warning import and cold
expectation of newly added notice metadata in older packets. Successors do not
rewrite those failures as PASS.

The late109-failure red roster included two incorrect hedge-ratio owner
expectations; basket does not consume that standalone argument, while arbitrage
and WFO forward it. A subsequent zero-account fixture failure exposed this and
the corrected351-node route roster passes. All original red/fixture receipts
remain;109 failed assertions are not109 independent engine defects.

The oversized unit fixture actually requested(1000,-1000), correctly rejected
for POST_COST_MARGIN. Its original account is invalidated as a unit1 control;
a distinct explicitly scaled request is charged separately. Original legacy
DCA long/False uses default slippage0.0001: equity10000,9999.99,9999.98,9999.98.
It remains a default-cost diagnostic; unstarted zero-cost cases explicitly set
legacy slippage0. Four early source DCA packets predate the protection notice;
their raw metadata is not reissued. Fresh installed grid packets retain it.

Two supervisory exceptions are retained: the Numba bracket cohort had launched
before inspection of the preceding reader failure, and the extra portfolio
cohort launched before inspection of the vectorized admission failure. All
work is charged; neither is described as clean stop-on-first-failure execution.
There is no completed-account financial replay, optimizer or model fit.

Legacy V2/V3/DCA remain unsuitable for new chronological claims. Static DCA
automatic cycle cancellation/protection remains unsupported. Portfolio targets
have no conditional matcher or automatic action/episode authority. Optional
Nautilus runtime is absent and not qualified. No observed liquidity, queue,
capacity, arbitrary strategy causality, generic imported/funded continuation or
durable restore claim is made. The supplied strategy's original market snapshot
is still absent; its342 cases/18 historical runs are not independently certified.

Public README/CHANGELOG, endpoint/portfolio contracts, conditional/intrabar
guides, matrix, migration, current status, burndown and phase16.8 journal are
updated locally. Final host-owned two-read protected custody and exact inactive
scratch cleanup are required by `portfolio-conditional-audit-01/closure` before
local commit. Private evidence, original FAILs, exact artifacts, source/data,
active environment and offline dependencies are preserved. Original181selected/
3accepted limits/126OPEN,310records/734fields/96work packages/five manifests stay.
16.6is not reopened; R05 stays numerical INCONCLUSIVE; whole16.7/16.8 remains
OPEN. No CI/push/merge/tag/release/network or unrelated arb/book/FFI work.
