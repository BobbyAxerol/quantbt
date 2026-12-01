# RI-09 — APF Context And Risk Telemetry Inventory

**Status** `INVENTORY_SCOPE_REVIEW_READY / FULL_TRACK_OPEN`. The owner
accepted the RI-08 inventory and opened this read-only RI-09 slice on
27 November 2026 UTC. It inventories the existing account, sample and risk
owners and identifies the evidence required to add regime-aware APF views.
[Unified plan](../../../upgrade/implement.md#ri-09) ·
[Detailed guide](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#ri-09--apf-contextual-analytics-and-risk-telemetry)

## Canonical APF sources and coverage

| Surface | Existing authority | Binding for a later RI request |
| --- | --- | --- |
| Archive and frames | `DirectoryEvidenceSource` reads committed, byte-pinned JSON members. `EvidenceBundle.from_frames` verifies the semantic table digest. Catalogs pin exact namespace, producer, run and revision, availability and watermark. `ResolverEvidenceSource` also resolves exact keys. | Bind both the snapshot and requested range. Carry the account source revisions and an explicit access grant through the same owner. |
| Capital, flows and returns | `QuantBTDiagnostics.prepare_returns` calls the shared APF normalizer for `net_mtm_twr_v1`. It requires full economic NAV, a funded scope and either attested no external flow or explicit flow events with exact boundary marks. Unit NAV, physical equity, external flows, monetary PnL and simple/log validity stay distinct. FX and dependency revisions have their own clocks. Terminal economic loss and return/log validity have separate dispositions. | Join context to the normalized interval edges under the declared vintage, preserving unknown states, exclusions, currency and segment boundaries. Use log dependence only where log support qualifies and simple net returns for capital and covariance inputs. |
| Common cohorts | `APFResult.sample_coverage()` projects valid and eligible pairwise counts, the dossier eligible intersection, evaluation support and retained training fit separately. `research_inputs.aligned` joins exact interval edges, role, stage, availability, calendar and frequency. Separate prefix training needs its own available snapshot. | Register one common arithmetic cohort, state membership including unknowns, estimator and excluded intervals. Partial or state-dependent missingness limits claims to the observed cohort. Pairwise support does not qualify a common covariance input. |
| Funding and comparable size | The existing APF contribution owner has a same-capital analytical size grid with funding/cash/mandate and opportunity-cost controls for `P0/Pcash/Pnew`. It gates on complete comparable intervals and reports blocked cases. | Attach context and resource evidence to those baseline identities. A funded sleeve screen and actual joint margin, liquidity, borrow or fills require their own capability and evidence. |

The archive catalog's as-of gate establishes which pinned evidence is visible.
RI Quick separately requires the exact manifest, role and each declared source
revision. A current grant and a valid snapshot are both needed for future RI
access. The Quick source gate is already present for its one-account scope.
[APF evidence and normalization](../q121-13/apf_contracts.md) ·
[APF coverage](../../diagnostics/APF_REPORTING_VIEWS.md) ·
[APF contribution source](../../../src/quantbt/diagnostics/apf/contribution.py) ·
[RI Quick rights](../../diagnostics/RI_QUICK_PREFLIGHT.md)

## Risk field, profile and sampling inventory

| Field or scope | Source-qualified interpretation | Remaining coverage |
| --- | --- | --- |
| Declared gross sizing | `APFRiskComparisonV1` can qualify the exact pre-period declared capital and gross-notional rows by physical or reconciled scope, risk numeraire, measure, sizing policy digest, source revision and age. It picks by observation and availability through the earlier of period open and request cutoff. True zero gross is valid with eligible positive capital. Missing, stale, mismatched or invalid inputs remain unavailable. | This opt-in describes as-run gross sizing. Venue margin, liquidity and liquidation need their respective physical risk evidence. |
| Physical native snapshot | Q121 `RiskReportV1` retains as-of, risk currency and actual/projected/adverse views. Each native unit binds a physical account, risk profile ID/revision and method. Its eight numeric slots retain NAV, eligible collateral, gross exposure, initial/maintenance margin, initial/maintenance shortfalls and currency shortfall risk value. The validity mask determines availability. | A terminal or event value supports that observation only. For reporting joins, retain the physical scope, action locus, clocks, mark/FX/source profile and custody of each sampled value. |
| Currency and obligations | Q121 units retain per-currency/horizon available, reserved, locked, due and shortfall counts, plus flags for margin breach, negative NAV, currency shortfall, recall and pending settlement. Native value denomination is explicit. Positive NAV can coexist with currency shortfall. | The guide's `available_margin`, free-margin percentage and adjusted-equity ratios need a declared native equivalent or formula and denominator bound to the exact profile. Use explicit unsupported status when the residual fields or evidence are absent. |
| Risk profiles and order integration | The pinned Q121 profile matrix distinguishes bounded gross proxy, supplied joint scenario frames, venue-exact unavailable and an unsupported isolated/same-instrument hedge-inventory shape in this schema. `OrderRiskObservationPlan` V1 covers committed mark/FX prices for bounded gross ordinary modeled orders and an explicit native capability. | Live gross V2, composition with modeled depth/package/algorithms and protection behavior are separate parallel Q121 work. Venue behavior and other profile families retain separate qualification. |
| Observed sampling and shocks | The trace schema has distinct actual, completed/projected, subset and componentwise adverse views. Stale/future/missing profile and valuation issues remain explicit. A supplied joint frame supports that modeled scenario. | No admitted native time series establishes exact hourly extrema, full-duration utilization, or venue liquidation distance. A later sampled grid needs qualifying windows, unknown intervals and event-vs-grid extrema. Shock distance needs a registered compatible path and finite tested range or explicit unsupported result. |

The earlier Q121 native risk-price candidate explicitly retains
`FAIL_RETAINED` for its broad compatibility gate. The source field map and
historical bounded PASS evidence remain applicable only within their stated
scope. No historical candidate was promoted by this inventory.
[APF risk-sizing contract](../../contracts/apf_risk_comparability.md) ·
[Native risk contract](../q121-07/risk_contracts.md) ·
[Risk profile matrix](../q121-07/risk_profile_matrix.json) ·
[Committed prices V1](../q121-16-3/order_risk_observations_contract.md) ·
[Historical candidate disposition](../q121-16-4/u04_risk_price_native_result.json)

## Vintage and discrepancy boundary

The APF catalog accepts a correction as a new pinned revision of the same
logical run. The original catalog remains stable at its earlier cutoff.
The Q121 information view applies actor availability, receipt and staleness
on its own typed keys. A late fee, FX or mark may update a restatement when
authorized and reconciled. It cannot amend the information an actor could
use at the original decision. A retrospective archive's event time alone
does not establish actor receipt.

For RI, the proposed `AS_KNOWN` binding requires decision-time context and
actor/sequence evidence. `RESTATED_DIAGNOSTIC` requires a separate source
revision and proof of affected dependencies, with the original account and
vintage still addressable. The existing execution bridge compares retained
events by stable event ID after cutoff and checks source reconciliation,
identity and units. It retains a first visible discrepancy and separates
recorded-fill accounting, observed-intent and policy questions. The
source coverage of earlier transitions limits a first-divergence claim.
Same-date and scope/initial-state compatibility need explicit proof before
a paired cross-stage claim. Non-overlap remains descriptive.
[Information vintages](../../contracts/information_vintages.md) ·
[Execution bridge](../../../src/quantbt/diagnostics/apf/bridge.py) ·
[Q121 bridge receipt](../q121-14/apf_causality_execution_bridge.json)

## Evidence and verification

The probe verified ten prior custody hashes for the RI-11 sealed synthetic
example. The same four marks and three eligible intervals were recovered
from the directory and Pandas frames under one semantic snapshot. Current
Quick preflight agreed across sources and refused an early cutoff, an
ungranted account and missing exact source dependencies. The canonically
retained APF output had one account, zero pairs and no training fit. Its
only archived table is `economic_path` with attested no external flow.
The proposed multi-account, native telemetry and stage comparisons need
other evidence. The new literal correction was used only to probe the
revision gate. Existing Q121 archive risk-sizing and coverage reports are
eligible as scoped historical receipts for their original controls.
[RI-11 evidence](ri-11-quick-report.md) ·
[Q121 declared sizing qualification](../q121-16/APF_RISK_QUALIFICATION_REPORT.md) ·
[Q121 sample reporting qualification](../q121-16/APF_REPORTING_QUALIFICATION_REPORT.md)

The risk probe checked the eight native value columns against the Rust
unit fields, the four recorded method dispositions, and the existing
actual/projected control. A literal APF risk-row fixture checked a valid
zero and later availability, with six schema, revision, clock, scope,
duplicate and budget refusals. No new returns, covariance, risk assessments,
allocation, financial replay or package installation were run.
[Machine report and cleanup receipt](ri-09-inventory-report.json)

| Gate | Result |
| --- | --- |
| Prior archive and current source probe | **PASS**. Ten custody hashes, four retained marks, three common eligible intervals within the one account, exact frame/folder parity and cutoff refusals. |
| Existing source cases | **278 passed**. Immutable archive admission and format controls, execution-bridge lineage, risk policy schema and information-vintage rights. |
| Canonical source layout | **PASS**. Original source and contract pins verified at the RI admission head. |

## Parallel ownership

RI began at `da7836d` on Q121 `353fa51`. Primary Q121 `ed410fe` owns
risk observation and transport changes, native live-risk V2, protective
execution and durable callback restore. Detached `f2636b3` owns WFO capture
and account lineage. RI reads the pinned previous risk/transport versions
and owns its inventory and companion plan hunks. Adopt the accepted Q121
base first and rerun affected APF, risk field/capability, scope and lineage
gates. [Q121 handoff](../q121-16/SESSION_HANDOFF_2026_11_24.md)

One worker used the existing tooling environment with 128 MiB disk headroom
for this attempt and a separate 5 GiB reserve. The exact reviewed scratch
was removed and the prior archive, source, package artifacts and command
logs were hash-verified. [Cleanup and resource receipt](ri-09-inventory-report.json)

## Debt, gaps and next decision

| Owner | Open item | Disposition |
| --- | --- | --- |
| RI-09 and APF | Typed context in APF, common-cohort decomposition, signed contributions and separate state/global/own-tail estimates | Register memberships, common support, units and missingness before implementing metrics. Prove complete and observed-subset cases separately. |
| RI-09 and Q121 risk | Causally dated native series, resource measures and shock-path support | Qualify physical-account profiles, validity and actual event/grid coverage first. No hourly or liquidation claims from the admitted inputs. |
| RI-09/10 and Q121 replay | State-by-size resource displacement and first divergence across stages | Bind same-capital alternatives and separate replay kinds to observed feedback, paired support and source lineage. Require explicit authority for execution. |
| Q121 and RI-12 | Integrated-base and installed qualification | Keep original hashes and failure receipts. Requalify only admitted tuples on the accepted base and exact later artifact. |

**Owner review requested.** Accept the scoped RI-09 inventory and separately
approve an initial read-only RI-10 inventory of allocation-plan and
slot-aware replay prerequisites. The full RI-09 track stays open.
[Next owner approval](../../../upgrade/implement.md#ri-next-approval)
