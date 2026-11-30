# Q121 published-profile acceptance checkpoint

30 November 2026 UTC. This checkpoint covers the profiles in the published
execution and reporting matrix and admits native depth definition handling /95.
Q121-16.6 retains its accepted completion. The main arbitrage, orderbook and
FFI upgrade phases remain held.
[Execution and reporting matrix](OHLCV_EXECUTION_MATRIX.md) ·
[Scope reconciliation](COMPLETION_SCOPE_RECONCILIATION.md)

## Profile evidence

| Profile | Execution and outcome authority | Evidence |
|---|---|---|
| Event-driven chronological V4/V5 and chronological intrabar | Explicit backend and OHLC/OLHC path. Audit exports committed executions and applicable costs. The profile and retention determine available episode/action outputs. | [Execution matrix](OHLCV_EXECUTION_MATRIX.md) · [Outcome accounting](OUTCOME_ACCOUNTING_COMPLETION_REPORT.md) · [ICT V13 replacement market data](ICT_V13_MARKET_REPLAY_REPORT.md) |
| Net-position lifecycle and closed-outcome metrics | A closed position or completed action must have the authority required by its contract. Unavailable outcomes and undefined denominators are explicit. | [Outcome contracts and display](EXECUTED_OUTCOMES_REPORTING_REPORT.md) · [Scope and cost accounting](OUTCOME_ACCOUNTING_COMPLETION_REPORT.md) |
| Static Python linear perpetual, isolated and pooled cross | The named controls compare the two margin laws on the same inputs. | [Exact installed margin comparison](STRATEGY_MARGIN_INSTALLED_REPORT.md) |
| Portfolio allocation and conditional portfolio | Ordinary allocation follows the close-target contract. Conditional TP/SL and limit protection use the explicit chronological opt-in and its admitted ownership model. | [Public portfolio boundaries](PORTFOLIO_CONDITIONAL_AUDIT_REPORT.md) · [Execution matrix](OHLCV_EXECUTION_MATRIX.md) |
| Native event/orders with depth | Qualified native depth requires a new reset after tick or price-band activation. The affected routes retain historical cash, positions, fees and fill authority under the documented restore rules. | [Current /95 native and installed controls](DEPTH_DEFINITION_EPOCH_REPORT.md) |
| Nautilus, legacy and historical inputs | Nautilus certificates apply to named opt-in profiles. V2/V3 retains historical reproduction with explicit V4/V5 migration. Ordered candle paths are declared simulations. The old Rust boundary and original ICT V13 study retain their evidence limits. | [Execution matrix](OHLCV_EXECUTION_MATRIX.md) · [Migration](migration.md) · [ICT V13 data scope](ICT_V13_MARKET_REPLAY_REPORT.md#data-and-test-scope) |

The historical P0–P3 reconciliation re-read **8,558 retained files** across
**26 gate groups**, with every saved hash matching. These joins preserve the
scope of the original routes, inputs and artifacts. The /95 source, native,
installed and cold gates qualify the affected matcher and restore boundary on
the current candidate.

## Native depth replenishment

E121-38 now has an actual public control on the existing synthetic depth
profile. A duplicate snapshot and a repeated depth observation replenish
zero lots. The absolute increase releases two. A signed positive delta
adds three, one then fills, and the signed negative delta leaves one lot
available to fill. A broken predecessor blocks matching until a new
epoch reset releases two lots at the new price.

Source, wheel and sdist-derived wheel produced the same five fills,
nine base units, 910 quote units of fill cost, five quote units of fees,
19,085 quote units of closing cash and no reserves. The cold ledger
check independently recalculated cash and position and rejected five
mutated copies of the stored ledger. Host checks found no remaining
test scratch. No engine rebuild was needed.

This successor changes the disposition of one selected profile to
qualified. The effective register now has **182 qualifications, three
accepted limits and 125 open decisions**. The original register and
its saved count remain available below.
[E121-38 readback](depth_replenishment_e121_38_result.json)

## Phase disposition

| Gate | Result and remaining evidence |
|---|---|
| P0–P3 and 16.7 | The 26 saved gate groups and their qualified successors retain their named scopes. The original P3 cost measurements and terminal custody are present. The saved Carry ledger covers 28 origins and 3,584 adopted attempts. The matched Mode 1 warm latency and RSS subgates passed. R05 stays INCONCLUSIVE with its accepted conditional local exception. Historical first-shadow work remains UNKNOWN. The remaining whole-public WFO scoring and leaf-lineage applicability and affected owner reset/cancel/resource evidence keep the phase open. |
| 16.8 | The /95 artifact tuple, affected consumers, checkpoint readback and local cleanup are qualified. The last original register lists **181 selected literal qualifications, 3 accepted limits and 126 open decisions** across 310 records and 734 fields. All 96 work-package identities and the five original manifest identities are preserved. ACC-09, ACC-11 and ACC-12 still require public-route/oracle/mutation applicability and final handoff across remaining in-scope clauses. Inherited custody remains open for the recorded external missing and changed paths. |

The evidence for 16.7 comes from the saved runtime cohorts and their exact
authority and resource dispositions.
[P3 cost](EXECUTION_ROUTE_COST_REPORT.md) ·
[Carry](CARRY_CURRENT_CLOSEOUT_RECONCILIATION_REPORT.md) ·
[Mode 1](MODE1_FINAL_MATCHED_REPORT.md) ·
[Work and ownership](FINAL_WORK_AND_OWNER_RECONCILIATION.md)

Both phases remain **OPEN**. The original register covers requirements beyond
the published execution profiles. The open count represents decisions in that
source register. Each remaining applicable clause needs an explicit disposition
for the current candidate.
[Original register](effective_requirement_register_apf_reporting.json) ·
[Manifest and clause integration](FINAL_ACCEPTANCE_INTEGRATION_REPORT.md) ·
[Inherited custody exceptions](BAR_CONTROLLER_RESTORE_REPORT.md)

General imported outcome, durable restore, multi-owner async, native
partial/liquidation/FX/hedge and new feature combinations retain their separate
open scope. This reconciliation ran zero account studies, optimizer campaigns,
CI or release actions.
[General requirements](GENERAL_COMPLETION_REQUIREMENTS.md) ·
[Structured acceptance readback](published_profile_acceptance_readback.json)
