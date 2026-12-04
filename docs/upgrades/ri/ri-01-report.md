# RI-01 — Baseline, Reuse And Scope Lock

**Phase status** `PHASE_REVIEW_READY`. The admitted baseline, source binding and
Quick planning work is complete. Owner acceptance and RI-02 approval are pending.
The [RI plan](../../../upgrade/implement.md#ri-01) and
[detailed guide](../../../upgrade/QUANTBT_REGIME_INTELLIGENCE_UPGRADE_GUIDE_V1_2_VI.md#ri-01--baseline-reuse-and-scope-lock)
govern scope. The [machine report](ri-01-report.json) contains exact source
member hashes, test results, RFC dispositions and the cleanup receipt.

## Baseline And Parallel Work

The RI admission commit was `7d7435a` on Q121 checkpoint
`353fa519fdd9aaa49270c758d783a00d9a39d949`. Lane 32 terminal custody, final
validation and publication delta were rechecked. Both retained core consumers
match their wheels, apart from the installer-generated RECORD, and all
**746 production Python modules** match this checkout by bytes. The core wheel
and sdist-derived wheel are byte-identical. The source sdist, native wheel
and loaded native ELF were hash-verified. The executable import checks used
CPython 3.12.13, core 1.2.1, native 0.4.4 ABI 0.4/core protocol 1, and the
existing tooling environment. Project and lock digests are in the machine
report. [Q121 candidate receipt](../q121-16/BAR_CONTROLLER_CONTINUATION_REPORT.md)

The current Q121 checkout has pending durable callback controller changes. RI
changed its companion section in the unified plan. Q121 owns controller
changes and its existing plan sections. The hunks are disjoint, and the
committed Q121 public base was unchanged at the coordination check. Treat
future changes to reporting, account paths, info clocks, outcome retention or
APF as shared contracts even when file paths differ. Review a committed successor
and rerun applicable witnesses before adopting it. The proposed Quick tuple
uses completed accounts and does not rely on durable callback restore.
[Q121 handoff](../q121-16/SESSION_HANDOFF_2026_11_24.md)

## Source Binding And Decisions

| Needed for RI | Verified owner or extension point | Admission decision |
|---|---|---|
| Completed account, execution and closed populations | `QuantBTEndpoint.full_report(reporting=ReportingRequest(...))` and `ReportingContractV1` | Keep account periods, execution, closed trades and closed actions distinct. Closed outcomes require the matching ledger witness and coverage. |
| Canonical path, returns, MTM episodes and archive inputs | `QuantBTDiagnostics.prepare_returns`, `EvidenceBundle`, `InMemoryEvidenceSource` and `DirectoryEvidenceSource` | Bind Quick to the same qualified period rows, `net_pnl`, `unit_nav` and validity. Reporting V1 rejects external-flow adjustment. The flow-aware owner supports it with authoritative boundary valuations. |
| Completed result adaptation | `evidence_from_backtest_result` | Requires a typed `BacktestResult` and timezone-aware index. It treats mark timestamps as availability. Use explicit frames where delivery, opening valuation, revision or reset semantics differ. |
| Information and use rights | `InformationViewV1`, `AccessPolicy` and `AccessWitness` | Reuse actor clocks and role/cutoff checks. Add dependency-closed RI validation at preflight, warm load and reload. |
| Preflight and conditional metrics | `DiagnosticNeeds`, `compile_plan`, existing environment attribution | Reuse the retention contract. The daily attribution helper requires positions and has a masked zero sentinel for invalid returns. Return-only Quick consumes qualified APF observations with field validity. |
| Geometry, completed decisions and WFO | `finite_panel_screen`, `ResearchDecisionReport.from_result` and the meta domain registry | Existing ownership is source-bound. RI trial/state panels and Mode 4/5 context activation are later gates, with reset, continuous and recorded decisions separately identified. |
| APF and report rendering | Existing APF analysis, supplied joint-replay comparisons and completed account plotting | Reuse APF analytics and report data. Regime context, size/resource support, joint execution and headless RI views each require their own evidence. |

The [decision register](ri_decision_contract.json) records the proposed source
bindings and what changes require a compatibility decision. The
[coverage matrix](ri_coverage_matrix.json) links 216 requirement IDs to their
owning tracks. Baseline witnesses support applicability. All RI implementation
conformance rows remain `NOT_RUN`.

## RFC Disposition

| RFC | Disposition on the pinned source |
|---|---|
| 1. 4h/8h availability | Original reproduction open. Existing actor query controls pass. RI still needs exact phase-aware alignment and no false fine-grid valuation. |
| 2. Exposure and risk inferred from equity | Use retained exposure/risk witnesses. Original proxy report remains unverified. |
| 3. Portfolio across timeframes | Existing APF distinguishes archived mixtures from supplied joint replay. RI multi-timeframe composition and exact joint-profile evidence remain open. |
| 4. Duplicate allocation and mid-trade admission | Original request and data are missing. Carry forward Q121 typed sizing and actual entry/reservation gates, including the bounded V4 DCA controls. |
| 5. Fee, funding and slippage | The legacy alias is already normalized on the checked endpoint config. Cross-route one-fill economics, per-instrument funding and venue/profile authority are RI-02 obligations. |
| 6. Timing and invalid brackets | Preserve the resolved V2/V3/V4/V5 contracts. The original invalid bracket request is unavailable. |
| 7. Meta route and observer | The intrabar opt-in route exists. The reported silent observer issue was not reproduced. RI-08 must verify actual observer activation and maturity by route. |
| 8. Dominance, basins and Mode 4/5 | Existing geometry/decision owners can be reused. The contextual panel and forward gates remain planned. |
| 9. Conditional portfolio contribution | Existing APF provides the base path. State, size and resource scopes and controlled replay remain RI-09/10 work. |
| 10. Headless charts | Existing report plotting is an extension point. Headless RI figure ownership, numeric parity and compatibility remain RI-11 work. |

The original 15-alpha/19-branch archives and scripts were unavailable in the
authorized RI inputs. The [pilot registry](ri_pilot_registry.json) records all
six categories. The trend and mean-reversion categories are blocked on
authorized inputs. The other four have identifiable generic or archive
controls for limited preflight. A real-alpha pilot, economic efficacy claim
and RI interaction evidence each remain open.

## Verification And Custody

- **52 distinct existing nodes passed** on source, retained wheel and retained
  sdist-derived wheel. The 156 executions cover Reporting populations/defaults,
  terminal return, flow-aware APF, archive identity, cold decision reads and
  actor cutoff checks. Import origins and native compatibility were verified
  separately for each target.
- The same literal calibration-free control passed on all three targets through
  public completed-result and APF calls. For NAV `100→110→88→96.8`, the canonical
  monetary rows were `+10, −22, +8.8` and max drawdown was 20%. Folder and
  in-memory inputs gave the same panel and snapshot ID. A separate 50 deposit
  at a pre-flow NAV of 100 gave 10% TWR and 65% physical-funds growth at NAV 165.
  The initial local reader failed by indexing an `APFResult` directly. Its
  successor uses `to_dict()` and keeps the independent expectations. Both
  records are retained.
- The largest measured command RSS was 289,372 KiB. This is a resource
  observation for the controls. Matched public workload performance is pending.
- Cleanup rechecked **1,537 protected paths twice** and removed 36 synthetic
  scratch files, six internal links and 48 scratch directories, including
  empty test-cache directories. Scratch is zero. Shared filesystem free
  bytes moved from 6,099,341,312 to 6,099,714,048, an observed gain of 372,736 B.
  Free inodes moved from 5,606,239 to 5,606,330. The run used existing
  consumers and left them available. Source, exact wheels, Q121 receipts and
  the original failed command remain preserved.

This track used zero new financial accounts, strategies, private alpha runs,
builds or remote actions. The tests establish applicability of the current
completed-result owners on the pinned pair. Installed RI output and observed
market or model claims are outside the tested scope.

## Quick Proposal, Debt And Approval

The [Quick admission plan](ri_quick_plan.json) starts with one continuous
completed account, explicit no-flow attestation, one currency and capital
segment, complete UTC valuation intervals and a sealed caller-supplied hard
state axis. Keep unknown state, missing field and terminal validity in the
output. For RI-02, admit evidence/clock/cutoff binding and per-output preflight.
Regime providers, state reducers and the installed dossier are subsequent
milestones. The proposed controls cover clock leakage, independent monetary
reconciliation, terminal loss, warm authorization and missing populations.
They have prospective budgets. Performance benchmarks and pilot execution
remain pending approval and data qualification.

**Remaining work** includes the RI output registry and dependency-closed
rights (RI-02), state tapes, qualified reducers and installed Quick (RI-03/04/11),
exact real-alpha evidence and per-profile coverage (asset owner and RI-12),
and equivalence against any newer Q121 shared-contract checkpoint. There is
also a documentation-tool gap when checking display LaTeX in the guide. Its
existing math-aware validation is recorded in the unified plan. No new
production changes were introduced by RI-01.

**Owner decision requested** Accept RI-01 with these scoped gaps, and approve
**RI-02 bounded Quick evidence/clock/preflight** if the proposed input tuple
and budgets are suitable. Follow-on tracks remain separately gated.
